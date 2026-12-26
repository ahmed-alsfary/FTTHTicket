import base64
import hashlib
import json
import logging
import os
import re
import fcntl
import ssl
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from Crypto.Cipher import AES

import db

log = logging.getLogger(__name__)
SAS_KEY = b"abcdefghijuklmno0123456789012345"
DEFAULT_CMS_LINK = "https://cms.jt.iq/api/"
DEFAULT_SAS_LINK = "https://ftth.jt.iq/admin/api/index.php/api/"
PAGE_SIZE_SAS = 100
AUTO_INTERVAL_MINUTES = max(int(os.environ.get("FTTH_SYNC_INTERVAL_MINUTES", "60") or 60), 5)
_sync_lock = threading.RLock()
_sync_thread = None
_auto_thread = None
_sync_lock_file = None
SYNC_LOCK_PATH = db.DB_PATH.parent / "clients_sync.lock"


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def decode_secret(value):
    if not value:
        return ""
    try:
        return base64.b64decode(value).decode()
    except Exception:
        return str(value)


def encode_secret(value):
    if not value:
        return ""
    return base64.b64encode(str(value).encode()).decode()


def meta_value(con, key):
    row = con.execute("SELECT value FROM layout_meta WHERE key = ?", (key,)).fetchone()
    return row["value"] if row else None


def set_meta(con, key, value):
    con.execute(
        "INSERT OR REPLACE INTO layout_meta (key, value) VALUES (?, ?)",
        (key, str(value)),
    )


def evp_bytes_to_key(passphrase, salt):
    salted = b""
    digest = b""
    while len(salted) < 48:
        digest = hashlib.md5(digest + passphrase + salt).digest()
        salted += digest
    return salted[:32], salted[32:48]


def sas_encrypt(payload):
    salt = os.urandom(8)
    key, iv = evp_bytes_to_key(SAS_KEY, salt)
    pad = 16 - (len(payload) % 16)
    cipher = AES.new(key, AES.MODE_CBC, iv)
    encrypted = cipher.encrypt(payload + bytes([pad]) * pad)
    return base64.b64encode(b"Salted__" + salt + encrypted).decode()


def http_request(method, url, headers=None, body=None, form=False, timeout=40):
    data = None
    req_headers = {"Accept": "application/json", **(headers or {})}
    if body is not None:
        if form:
            data = urllib.parse.urlencode(body).encode()
            req_headers["Content-Type"] = "application/x-www-form-urlencoded"
        else:
            data = json.dumps(body).encode()
            req_headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    context = ssl.create_default_context()
    try:
        with urllib.request.urlopen(request, timeout=timeout, context=context) as response:
            raw = response.read().decode() or "null"
            try:
                return response.status, json.loads(raw)
            except json.JSONDecodeError:
                return response.status, {"message": raw[:300]}
    except urllib.error.HTTPError as error:
        raw = error.read().decode() or "null"
        try:
            parsed = json.loads(raw)
        except json.JSONDecodeError:
            parsed = {"message": raw[:300]}
        return error.code, parsed
    except Exception as error:
        log.warning("HTTP %s %s failed: %s", method, url, error)
        return 0, {"message": str(error)}


def join_url(base, path):
    return base.rstrip("/") + "/" + path.lstrip("/")


def compact_name(value):
    text = (value or "").strip().lower()
    text = text.replace("كابينة", "fdt").replace("عمود", "fat")
    return re.sub(r"[\s_\-./]+", "", text)


def split_infra_name(value):
    compact = compact_name(value)
    match = re.match(r"^(fdt|fat|port)?0*(\d+)(.*)$", compact)
    if not match:
        return compact, None, ""
    kind, number, rest = match.groups()
    return kind or "", int(number), rest or ""


def names_match(left, right):
    if not left or not right:
        return False
    if compact_name(left) == compact_name(right):
        return True
    left_kind, left_num, left_rest = split_infra_name(left)
    right_kind, right_num, right_rest = split_infra_name(right)
    if left_num is None or right_num is None or left_num != right_num:
        return False
    if left_kind and right_kind and left_kind != right_kind:
        return False
    if left_rest != right_rest:
        return False
    return True


def parse_username_network(username):
    text = (username or "").strip().split("@", 1)[0]
    if not text:
        return {}
    dashed = re.match(
        r"^(\d+)\-(\d+)\-(\d+)(?:@.+)?$",
        text,
    )
    if dashed:
        return {
            "fdt_value": f"FDT {int(dashed.group(1))}",
            "fat": f"FAT {int(dashed.group(2))}",
            "port": f"Port {int(dashed.group(3))}",
        }
    parts = [part for part in re.split(r"[_\-]+", text) if part]
    numbers = [part for part in parts if part.isdigit()]
    if len(numbers) >= 4:
        return {
            "fdt_value": f"FDT {int(numbers[1])}",
            "fat": f"FAT {int(numbers[2])}",
            "port": f"Port {int(numbers[3])}",
        }
    if len(numbers) >= 3:
        return {
            "fdt_value": f"FDT {int(numbers[0])}",
            "fat": f"FAT {int(numbers[1])}",
            "port": f"Port {int(numbers[2])}",
        }
    return {}


def sas_status(user):
    enabled = user.get("enabled")
    suspended = 1 if str(enabled) in {"0", "false", "False"} else 0
    status_info = user.get("status") if isinstance(user.get("status"), dict) else {}
    status = None
    if not suspended:
        if status_info.get("status") and status_info.get("expiration"):
            status = "Active"
        elif status_info and not status_info.get("status") and not status_info.get("expiration"):
            status = "Expired"
        elif user.get("expiration"):
            try:
                expires = datetime.strptime(str(user["expiration"])[:19], "%Y-%m-%d %H:%M:%S")
                status = "Active" if expires >= datetime.now() else "Expired"
            except ValueError:
                status = None
    online = 1 if str(user.get("online_status")) in {"1", "true", "True"} else 0
    return status, suspended, online


class SasClient:
    def __init__(self, account):
        self.account = account
        self.link = account["link"] or DEFAULT_SAS_LINK
        self.token = None

    def login(self):
        payload = sas_encrypt(
            json.dumps(
                {
                    "username": self.account["username"],
                    "password": decode_secret(self.account["password"]),
                }
            ).encode()
        )
        status, body = http_request(
            "POST", join_url(self.link, "login"), body={"payload": payload}, form=True
        )
        token = body.get("token") if isinstance(body, dict) else None
        if status != 200 or not token:
            return False
        self.token = token
        return True

    def users_page(self, page, count=PAGE_SIZE_SAS):
        payload = sas_encrypt(
            json.dumps(
                {
                    "count": count,
                    "page": page,
                    "sortBy": "id",
                    "direction": "asc",
                    "sub_users": 1,
                    "search": None,
                }
            ).encode()
        )
        status, body = http_request(
            "POST",
            join_url(self.link, "index/user"),
            headers={"Authorization": f"Bearer {self.token}"},
            body={"payload": payload},
            form=True,
        )
        if status != 200 or not isinstance(body, dict):
            return None
        return body


class CmsClient:
    def __init__(self, account):
        self.account = account
        self.link = account["link"] or DEFAULT_CMS_LINK
        self.token = None

    def login(self):
        status, body = http_request(
            "POST",
            join_url(self.link, "ftth/v2/client/auth/login"),
            body={
                "username": self.account["username"],
                "password": decode_secret(self.account["password"]),
            },
        )
        token = body.get("auth") if isinstance(body, dict) else None
        if status != 200 or not token:
            return False
        self.token = token
        return True

    def get(self, path, params=None):
        url = join_url(self.link, path)
        if params:
            url += "?" + urllib.parse.urlencode(params)
        status, body = http_request(
            "GET", url, headers={"Authorization": f"Bearer {self.token}"}
        )
        if status != 200:
            return None
        return body


def ensure_sync_schema(con):
    con.executescript(
        """
        CREATE TABLE IF NOT EXISTS office_accounts (
            id INTEGER PRIMARY KEY,
            office_id INTEGER,
            label TEXT,
            connection_sas INTEGER NOT NULL DEFAULT 1,
            type_sas TEXT NOT NULL,
            link TEXT,
            username TEXT,
            password TEXT,
            page_agent INTEGER DEFAULT 1,
            is_cloudflare_protection INTEGER NOT NULL DEFAULT 0,
            last_sync_at TEXT,
            last_sync_note TEXT
        );
        CREATE TABLE IF NOT EXISTS remote_fdts (
            source TEXT NOT NULL,
            remote_id TEXT NOT NULL,
            local_id INTEGER,
            name TEXT,
            account_id INTEGER,
            PRIMARY KEY (source, remote_id)
        );
        CREATE TABLE IF NOT EXISTS remote_fats (
            source TEXT NOT NULL,
            remote_id TEXT NOT NULL,
            local_id INTEGER,
            fdt_remote_id TEXT,
            name TEXT,
            account_id INTEGER,
            PRIMARY KEY (source, remote_id)
        );
        """
    )


def import_legacy_once(con):
    """Copy office accounts from the old database only until the local copy exists."""
    ensure_sync_schema(con)
    if meta_value(con, "legacy_imported"):
        return 0
    account_count = con.execute("SELECT COUNT(*) AS n FROM office_accounts").fetchone()["n"]
    if account_count:
        set_meta(con, "legacy_imported", "1")
        return 0
    imported = import_office_accounts(con)
    if imported:
        set_meta(con, "legacy_imported", "1")
    return imported


def import_office_accounts(con):
    ensure_sync_schema(con)
    mysql = db.mysql_connect()
    if mysql is None:
        return 0
    imported = 0
    try:
        cursor = mysql.cursor(dictionary=True)
        cursor.execute(
            """SELECT id, office_id, label, connection_sas, type_sas, link, username,
                      password, page_agent, is_cloudflare_protection
               FROM office_accounts
               WHERE connection_sas = 1
                 AND username IS NOT NULL AND username != ''
                 AND password IS NOT NULL AND password != ''"""
        )
        for row in cursor.fetchall():
            existing = con.execute(
                "SELECT office_id FROM office_accounts WHERE id = ?", (row["id"],)
            ).fetchone()
            office_id = existing["office_id"] if existing and existing["office_id"] else row["office_id"]
            con.execute(
                """INSERT OR IGNORE INTO office_accounts (
                       id, office_id, label, connection_sas, type_sas, link, username,
                       password, page_agent, is_cloudflare_protection
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    row["id"],
                    office_id,
                    row["label"],
                    1 if row["connection_sas"] else 0,
                    row["type_sas"],
                    row["link"] or (
                        DEFAULT_CMS_LINK if row["type_sas"] == "CMS_JAZIRA" else DEFAULT_SAS_LINK
                    ),
                    row["username"],
                    row["password"],
                    row["page_agent"] or 1,
                    1 if row["is_cloudflare_protection"] else 0,
                ),
            )
            imported += 1
        cursor.execute("SELECT id, name FROM offices WHERE deleted_at IS NULL")
        for office in cursor.fetchall():
            con.execute(
                "INSERT OR IGNORE INTO client_offices (id, name) VALUES (?, ?)",
                (office["id"], office["name"]),
            )
    finally:
        mysql.close()
    match_account_offices(con)
    return imported


def match_account_offices(con):
    offices = con.execute("SELECT id, name FROM client_offices").fetchall()
    accounts = con.execute(
        "SELECT id, office_id, label, username FROM office_accounts"
    ).fetchall()
    for account in accounts:
        if account["office_id"]:
            continue
        matched = find_office(offices, account["label"], account["username"])
        if matched:
            con.execute(
                "UPDATE office_accounts SET office_id = ? WHERE id = ?",
                (matched, account["id"]),
            )


def find_office(offices, *candidates):
    tokens = []
    for candidate in candidates:
        text = (candidate or "").strip()
        if not text:
            continue
        tokens.append(text)
        if "@" in text:
            tokens.append(text.split("@", 1)[1])
        tokens.append(re.sub(r"([_\-]?cms)$", "", text, flags=re.I))
        tokens.extend(part for part in re.split(r"[\s@_\-]+", text) if len(part) >= 4)
    for office in offices:
        office_compact = compact_name(office["name"])
        for token in tokens:
            token_compact = compact_name(token)
            if len(token_compact) < 4:
                continue
            if names_match(office["name"], token) or token_compact in office_compact:
                return office["id"]
    return None


def find_local_fdt(con, name=None, remote_id=None):
    if remote_id:
        mapped = con.execute(
            "SELECT local_id FROM remote_fdts WHERE source = 'cms' AND remote_id = ?",
            (str(remote_id),),
        ).fetchone()
        if mapped and mapped["local_id"]:
            row = con.execute("SELECT * FROM fdts WHERE id = ?", (mapped["local_id"],)).fetchone()
            if row:
                return row
    if not name:
        return None
    rows = con.execute("SELECT * FROM fdts").fetchall()
    exact = [row for row in rows if compact_name(row["name"]) == compact_name(name) or compact_name(row["code"]) == compact_name(name)]
    if exact:
        return exact[0]
    numbered = [row for row in rows if names_match(row["name"], name) or names_match(row["code"], name)]
    if not numbered:
        return None
    layout = [row for row in numbered if row["source"] == "layout"]
    return (layout or numbered)[0]


def find_local_fat(con, name=None, remote_id=None, fdt_id=None):
    if remote_id:
        mapped = con.execute(
            "SELECT local_id FROM remote_fats WHERE source = 'cms' AND remote_id = ?",
            (str(remote_id),),
        ).fetchone()
        if mapped and mapped["local_id"]:
            row = con.execute("SELECT * FROM fats WHERE id = ?", (mapped["local_id"],)).fetchone()
            if row and (fdt_id is None or row["fdt_id"] == fdt_id):
                return row
    if not name:
        return None
    sql = "SELECT * FROM fats"
    args = []
    if fdt_id:
        sql += " WHERE fdt_id = ?"
        args.append(fdt_id)
    rows = con.execute(sql, args).fetchall()
    exact = [row for row in rows if compact_name(row["name"]) == compact_name(name) or compact_name(row["code"]) == compact_name(name)]
    if exact:
        return exact[0]
    numbered = [row for row in rows if names_match(row["name"], name) or names_match(row["code"], name)]
    return numbered[0] if numbered else None


def unique_code(con, table, base):
    code = base
    index = 2
    while con.execute(f"SELECT id FROM {table} WHERE code = ?", (code,)).fetchone():
        code = f"{base} {index}"
        index += 1
    return code


def ensure_fdt(con, name, remote_id=None, account_id=None):
    row = find_local_fdt(con, name=name, remote_id=remote_id)
    if row is None and name:
        _, number, rest = split_infra_name(name)
        if number is not None:
            code = f"FDT {number:02d}" if not rest else compact_name(name).upper()
        else:
            code = (name or "FDT").strip().upper()
        code = unique_code(con, "fdts", code)
        con.execute(
            "INSERT INTO fdts (code, name, source) VALUES (?, ?, 'sync')",
            (code, name),
        )
        row = con.execute("SELECT * FROM fdts WHERE code = ?", (code,)).fetchone()
        db.ensure_ports(con, row["id"])
    if row and remote_id:
        con.execute(
            """INSERT INTO remote_fdts (source, remote_id, local_id, name, account_id)
               VALUES ('cms', ?, ?, ?, ?)
               ON CONFLICT(source, remote_id) DO UPDATE SET
                   local_id = excluded.local_id,
                   name = excluded.name,
                   account_id = excluded.account_id""",
            (str(remote_id), row["id"], name or row["name"], account_id),
        )
    return row


def ensure_fat(con, name, fdt_row, remote_id=None, account_id=None):
    if fdt_row is None:
        return None
    row = find_local_fat(con, name=name, remote_id=remote_id, fdt_id=fdt_row["id"])
    if row is None and name:
        code = unique_code(con, "fats", f"{fdt_row['code']} / {name}")
        con.execute(
            "INSERT INTO fats (code, name, fdt_id) VALUES (?, ?, ?)",
            (code, name, fdt_row["id"]),
        )
        row = con.execute("SELECT * FROM fats WHERE code = ?", (code,)).fetchone()
    if row and remote_id:
        con.execute(
            """INSERT INTO remote_fats (source, remote_id, local_id, fdt_remote_id, name, account_id)
               VALUES ('cms', ?, ?, ?, ?, ?)
               ON CONFLICT(source, remote_id) DO UPDATE SET
                   local_id = excluded.local_id,
                   name = excluded.name,
                   account_id = excluded.account_id""",
            (str(remote_id), row["id"], None, name or row["name"], account_id),
        )
    return row


def propagate_offices(con):
    accounts = con.execute(
        "SELECT id, username, office_id FROM office_accounts WHERE office_id IS NOT NULL"
    ).fetchall()
    for account in accounts:
        con.execute(
            """UPDATE clients SET office_id = ?
               WHERE deleted_at IS NULL AND office_id IS NULL
                 AND (parent_name = ? OR office_account_id = ?)""",
            (account["office_id"], account["username"], account["id"]),
        )
    con.commit()


def office_for_parent(con, parent_name):
    if not parent_name:
        return None
    account = con.execute(
        """SELECT office_id FROM office_accounts
           WHERE username = ? OR label = ? OR username = ?""",
        (parent_name, parent_name, parent_name.replace("_CMS", "").replace("-CMS", "")),
    ).fetchone()
    if account and account["office_id"]:
        return account["office_id"]
    offices = con.execute("SELECT id, name FROM client_offices").fetchall()
    return find_office(offices, parent_name)


def find_client(con, sas_id=None, username=None):
    if sas_id:
        row = con.execute(
            "SELECT * FROM clients WHERE sas_id = ? AND deleted_at IS NULL",
            (str(sas_id),),
        ).fetchone()
        if row:
            return row
    if username:
        return con.execute(
            "SELECT * FROM clients WHERE username = ? AND deleted_at IS NULL",
            (username,),
        ).fetchone()
    return None


def upsert_client(con, values):
    existing = find_client(con, sas_id=values.get("sas_id"), username=values.get("username"))
    stamp = now_text()
    values = {key: value for key, value in values.items() if value is not None}
    if existing:
        if existing["is_ftth"]:
            values.pop("is_ftth", None)
        assignments = []
        args = []
        for key, value in values.items():
            assignments.append(f"{key} = ?")
            args.append(value)
        assignments.append("updated_at = ?")
        args.append(stamp)
        args.append(existing["id"])
        con.execute(
            f"UPDATE clients SET {', '.join(assignments)} WHERE id = ?",
            args,
        )
        return existing["id"], False
    columns = list(values)
    columns.append("created_at")
    columns.append("updated_at")
    args = [values[key] for key in values]
    args.extend([stamp, stamp])
    placeholders = ", ".join("?" * len(columns))
    con.execute(
        f"INSERT INTO clients ({', '.join(columns)}) VALUES ({placeholders})",
        args,
    )
    client_id = con.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
    return client_id, True


def local_fdt_exists(con, fdt_id):
    if fdt_id in (None, ""):
        return False
    try:
        fdt_id = int(fdt_id)
    except (TypeError, ValueError):
        return False
    return con.execute("SELECT id FROM fdts WHERE id = ?", (fdt_id,)).fetchone() is not None


def local_fat_exists(con, fat_id, fdt_id=None):
    if fat_id in (None, ""):
        return False
    try:
        fat_id = int(fat_id)
    except (TypeError, ValueError):
        return False
    row = con.execute("SELECT id, fdt_id FROM fats WHERE id = ?", (fat_id,)).fetchone()
    if not row:
        return False
    return fdt_id is None or row["fdt_id"] == fdt_id


def apply_network(con, values, account_id=None, create_missing=True):
    fdt_name = values.get("fdt_value")
    fat_name = values.get("fat")
    fdt_remote_id = values.get("fdt_remote_id")
    fat_remote_id = values.get("fat_remote_id")
    fdt_row = None
    fat_row = None
    if fdt_name or fdt_remote_id:
        if create_missing:
            fdt_row = ensure_fdt(con, fdt_name, remote_id=fdt_remote_id, account_id=account_id)
        else:
            fdt_row = find_local_fdt(con, name=fdt_name, remote_id=fdt_remote_id)
        if fdt_row:
            values["fdt_id"] = fdt_row["id"]
            values["fdt_value"] = fdt_row["name"]
    if (fat_name or fat_remote_id) and fdt_row:
        if create_missing:
            fat_row = ensure_fat(con, fat_name, fdt_row, remote_id=fat_remote_id, account_id=account_id)
        else:
            fat_row = find_local_fat(con, name=fat_name, remote_id=fat_remote_id, fdt_id=fdt_row["id"])
        if fat_row:
            values["fat_id"] = str(fat_row["id"])
            values["fat"] = fat_row["name"]
    values.pop("fdt_remote_id", None)
    values.pop("fat_remote_id", None)
    return values


def remap_client_network(con):
    rows = con.execute(
        """SELECT id, username, fdt_id, fdt_value, fat_id, fat
           FROM clients WHERE deleted_at IS NULL"""
    ).fetchall()
    updated = 0
    for row in rows:
        parsed = parse_username_network(row["username"])
        fdt_name = row["fdt_value"] or parsed.get("fdt_value")
        fat_name = row["fat"] or parsed.get("fat")
        fdt_row = None
        if local_fdt_exists(con, row["fdt_id"]):
            stored = con.execute("SELECT * FROM fdts WHERE id = ?", (int(row["fdt_id"]),)).fetchone()
            if stored and (
                not fdt_name
                or names_match(stored["name"], fdt_name)
                or names_match(stored["code"], fdt_name)
            ):
                fdt_row = stored
        if fdt_row is None and fdt_name:
            # Imported fdt_id values are old MySQL ids and can collide with CMS remote ids.
            fdt_row = ensure_fdt(con, fdt_name)
        fat_row = None
        if fdt_row and local_fat_exists(con, row["fat_id"], fdt_row["id"]):
            stored_fat = con.execute("SELECT * FROM fats WHERE id = ?", (int(row["fat_id"]),)).fetchone()
            if stored_fat and (
                not fat_name
                or names_match(stored_fat["name"], fat_name)
                or names_match(stored_fat["code"], fat_name)
            ):
                fat_row = stored_fat
        if fat_row is None and fdt_row and fat_name:
            fat_row = ensure_fat(con, fat_name, fdt_row)
        new_fdt_id = fdt_row["id"] if fdt_row else row["fdt_id"]
        new_fdt_value = fdt_row["name"] if fdt_row else row["fdt_value"]
        new_fat_id = str(fat_row["id"]) if fat_row else row["fat_id"]
        new_fat = fat_row["name"] if fat_row else row["fat"]
        if (
            new_fdt_id != row["fdt_id"]
            or new_fdt_value != row["fdt_value"]
            or str(new_fat_id or "") != str(row["fat_id"] or "")
            or new_fat != row["fat"]
        ):
            con.execute(
                "UPDATE clients SET fdt_id = ?, fdt_value = ?, fat_id = ?, fat = ? WHERE id = ?",
                (new_fdt_id, new_fdt_value, new_fat_id, new_fat, row["id"]),
            )
            updated += 1
    if updated:
        con.commit()
    return updated


def sync_sas_account(con, account, max_pages=None):
    client = SasClient(account)
    if not client.login():
        return {"ok": False, "note": "فشل دخول الريسيلر", "added": 0, "updated": 0}
    page = 1
    added = updated = 0
    last_page = 1
    while True:
        body = client.users_page(page)
        if not body:
            return {"ok": False, "note": f"توقف جلب صفحة {page}", "added": added, "updated": updated}
        last_page = int(body.get("last_page") or 1)
        for user in body.get("data") or []:
            status, suspended, online = sas_status(user)
            network = parse_username_network(user.get("username"))
            values = {
                "sas_id": str(user.get("id")) if user.get("id") is not None else None,
                "name": " ".join(part for part in [user.get("firstname"), user.get("lastname")] if part).strip() or user.get("username"),
                "national_id_card": user.get("national_id"),
                "phone": user.get("phone") or None,
                "username": user.get("username"),
                "notes": user.get("notes") or None,
                "status": status,
                "ip_address": user.get("static_ip"),
                "is_suspended": suspended,
                "is_online": online,
                "is_ftth": 0,
                "is_trial": 0,
                "is_pending": 0,
                "address": user.get("address") or None,
                "neighborhood": user.get("city") or None,
                "street": user.get("street") or None,
                "latitude": user.get("gps_lat"),
                "longitude": user.get("gps_lng"),
                "profile_name": (user.get("profile_details") or {}).get("name"),
                "parent_name": user.get("parent_username"),
                "expiration": user.get("expiration"),
                "office_account_id": account["id"],
                "office_id": account["office_id"] or office_for_parent(con, user.get("parent_username")),
                **network,
            }
            apply_network(con, values, account_id=account["id"], create_missing=False)
            _, created = upsert_client(con, values)
            if created:
                added += 1
            else:
                updated += 1
        con.commit()
        if max_pages and page >= max_pages:
            break
        if page >= last_page:
            break
        page += 1
    note = f"ريسيلر: أضيف {added} وحدّث {updated}"
    con.execute(
        "UPDATE office_accounts SET last_sync_at = ?, last_sync_note = ? WHERE id = ?",
        (now_text(), note, account["id"]),
    )
    con.commit()
    return {"ok": True, "note": note, "added": added, "updated": updated}


def sync_cms_entities(con, client, account):
    projects = client.get("ftth/v2/client/requests/entities")
    created_fdt = created_fat = 0
    for project in (projects or {}).get("data") or []:
        if not account["office_id"]:
            offices = con.execute("SELECT id, name FROM client_offices").fetchall()
            office_id = find_office(offices, project.get("title"), account["username"], account["label"])
            if office_id:
                con.execute(
                    "UPDATE office_accounts SET office_id = ? WHERE id = ?",
                    (office_id, account["id"]),
                )
                account = dict(account)
                account["office_id"] = office_id
        fdts = client.get(
            "ftth/v2/client/requests/entities",
            {"project_id": project["id"], "update": 1},
        )
        for fdt in (fdts or {}).get("data") or []:
            before = find_local_fdt(con, name=fdt.get("title"), remote_id=fdt.get("id"))
            fdt_row = ensure_fdt(con, fdt.get("title"), remote_id=fdt.get("id"), account_id=account["id"])
            if fdt_row is None:
                continue
            if before is None and fdt_row:
                created_fdt += 1
            fats = client.get(
                "ftth/v2/client/requests/entities",
                {"f_d_t_id": fdt["id"], "update": 1},
            )
            for fat in (fats or {}).get("data") or []:
                before_fat = find_local_fat(
                    con, name=fat.get("title"), remote_id=fat.get("id"), fdt_id=fdt_row["id"] if fdt_row else None
                )
                fat_row = ensure_fat(
                    con,
                    fat.get("title"),
                    fdt_row,
                    remote_id=fat.get("id"),
                    account_id=account["id"],
                )
                if before_fat is None and fat_row:
                    created_fat += 1
    con.commit()
    return created_fdt, created_fat, account


def sync_cms_account(con, account, max_pages=None):
    client = CmsClient(account)
    if not client.login():
        return {"ok": False, "note": "فشل دخول حساب المكتب", "added": 0, "updated": 0}
    created_fdt, created_fat, account = sync_cms_entities(con, client, account)
    page = 1
    added = updated = 0
    last_page = 1
    while True:
        body = client.get(
            "ftth/v2/client/requests/index",
            {"type": "enduser_provision", "page": page},
        )
        inner = (body or {}).get("data") or {}
        rows = inner.get("data") or []
        last_page = int(inner.get("last_page") or 1)
        for item in rows:
            provision = item.get("provision") or {}
            tech = provision.get("tech_details") or {}
            username = tech.get("username")
            if not username:
                continue
            person = provision.get("pers_details") or {}
            address = provision.get("address_details") or {}
            name = " ".join(
                part for part in [person.get("first_name"), person.get("mid_name"), person.get("last_name")] if part
            ).strip()
            values = {
                "username": username,
                "name": name or username,
                "mother_name": person.get("mother_name") or None,
                "phone": person.get("phone") or None,
                "password": tech.get("password") or None,
                "ont": tech.get("ont_serial") or None,
                "profile_name": (tech.get("profile") or {}).get("name"),
                "profile_id": str((tech.get("profile") or {}).get("id")) if (tech.get("profile") or {}).get("id") is not None else None,
                "port": tech.get("port") or None,
                "port_id": str(tech.get("port_id")) if tech.get("port_id") is not None else None,
                "fdt_value": tech.get("fdt") or None,
                "fat": tech.get("fat") or None,
                "fdt_remote_id": tech.get("fdt_id") or tech.get("f_d_t_id"),
                "fat_remote_id": tech.get("fat_id") or tech.get("f_a_t_id"),
                "neighborhood": address.get("hai") or None,
                "mahala": address.get("mahala") or None,
                "nearest_point": address.get("nearest_point") or None,
                "is_ftth": 0,
                "parent_name": account["username"],
                "office_id": account["office_id"] or office_for_parent(con, account["username"]),
            }
            if address.get("zukak") and str(address.get("zukak")).isdigit():
                values["street"] = int(address["zukak"])
            if address.get("dar") and str(address.get("dar")).isdigit():
                values["house"] = int(address["dar"])
            apply_network(con, values, account_id=account["id"], create_missing=True)
            existing = find_client(con, username=username)
            if existing:
                if not values.get("name") or values["name"] == username:
                    values.pop("name", None)
                upsert_client(con, values)
                updated += 1
            else:
                values.setdefault("status", None)
                values.setdefault("is_online", 0)
                values.setdefault("is_suspended", 0)
                values.setdefault("is_trial", 0)
                values.setdefault("is_pending", 0)
                upsert_client(con, values)
                added += 1
        con.commit()
        if max_pages and page >= max_pages:
            break
        if page >= last_page or not rows:
            break
        page += 1
    note = f"مكتب: أضيف {added} وحدّث {updated} · FDT جديد {created_fdt} · FAT جديد {created_fat}"
    con.execute(
        "UPDATE office_accounts SET last_sync_at = ?, last_sync_note = ? WHERE id = ?",
        (now_text(), note, account["id"]),
    )
    con.commit()
    return {"ok": True, "note": note, "added": added, "updated": updated}


def set_sync_state(con, **fields):
    current = {}
    row = con.execute("SELECT value FROM layout_meta WHERE key = 'clients_sync'").fetchone()
    if row and row["value"]:
        try:
            current = json.loads(row["value"])
        except json.JSONDecodeError:
            current = {}
    current.update(fields)
    con.execute(
        "INSERT OR REPLACE INTO layout_meta (key, value) VALUES ('clients_sync', ?)",
        (json.dumps(current, ensure_ascii=False),),
    )
    con.commit()
    return current


def sync_state(con):
    row = con.execute("SELECT value FROM layout_meta WHERE key = 'clients_sync'").fetchone()
    if not row or not row["value"]:
        return {"running": False}
    try:
        return json.loads(row["value"])
    except json.JSONDecodeError:
        return {"running": False}


def run_sync(account_id=None, max_pages=None):
    con = db.connect()
    try:
        ensure_sync_schema(con)
        con.commit()
        set_sync_state(
            con,
            running=True,
            owner_pid=os.getpid(),
            started_at=now_text(),
            finished_at=None,
            message="بدأت المزامنة",
            added=0,
            updated=0,
        )
        query = "SELECT * FROM office_accounts WHERE connection_sas = 1"
        args = []
        if account_id:
            query += " AND id = ?"
            args.append(account_id)
        accounts = [dict(row) for row in con.execute(query + " ORDER BY type_sas DESC, id", args)]
        added = updated = 0
        notes = []
        sas_accounts = [row for row in accounts if row["type_sas"] == "SAS"]
        cms_accounts = [row for row in accounts if row["type_sas"] == "CMS_JAZIRA"]
        propagate_offices(con)
        remap_client_network(con)
        for account in sas_accounts + cms_accounts:
            set_sync_state(con, message=f"مزامنة الحساب {account['username']}")
            if account["type_sas"] == "SAS":
                result = sync_sas_account(con, account, max_pages=max_pages)
            elif account["type_sas"] == "CMS_JAZIRA":
                result = sync_cms_account(con, account, max_pages=max_pages)
            else:
                continue
            added += result.get("added") or 0
            updated += result.get("updated") or 0
            notes.append(f"{account['username']}: {result.get('note')}")
        propagate_offices(con)
        remap_client_network(con)
        set_sync_state(
            con,
            running=False,
            finished_at=now_text(),
            owner_pid=None,
            message="اكتملت المزامنة",
            added=added,
            updated=updated,
            notes=notes[-20:],
        )
        return {"added": added, "updated": updated, "notes": notes}
    except Exception as error:
        log.exception("client sync failed")
        set_sync_state(
            con,
            running=False,
            finished_at=now_text(),
            owner_pid=None,
            message=f"فشلت المزامنة: {error}",
        )
        raise
    finally:
        con.close()
        unlock_sync()


def try_lock_sync():
    global _sync_lock_file
    if _sync_lock_file:
        return True
    SYNC_LOCK_PATH.parent.mkdir(parents=True, exist_ok=True)
    handle = open(SYNC_LOCK_PATH, "a+")
    try:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        handle.close()
        return False
    _sync_lock_file = handle
    return True


def unlock_sync():
    global _sync_lock_file
    if not _sync_lock_file:
        return
    fcntl.flock(_sync_lock_file.fileno(), fcntl.LOCK_UN)
    _sync_lock_file.close()
    _sync_lock_file = None


def sync_thread_alive():
    return bool(_sync_thread and _sync_thread.is_alive())


def pid_alive(pid):
    try:
        pid = int(pid)
    except (TypeError, ValueError):
        return False
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


def sync_owner_alive(state):
    owner = state.get("owner_pid")
    if owner:
        if not pid_alive(owner):
            return False
        if int(owner) == os.getpid():
            return sync_thread_alive()
        return True
    return sync_thread_alive()


def clear_stale_sync(con):
    with _sync_lock:
        state = sync_state(con)
        if state.get("running") and not sync_owner_alive(state):
            return set_sync_state(
                con,
                running=False,
                owner_pid=None,
                finished_at=now_text(),
                message="توقفت المزامنة السابقة",
            )
        return state


def start_sync(account_id=None, max_pages=None):
    global _sync_thread
    with _sync_lock:
        if sync_thread_alive():
            return False
        if not try_lock_sync():
            return False
        con = db.connect()
        try:
            state = clear_stale_sync(con)
            if state.get("running") and sync_owner_alive(state):
                unlock_sync()
                return False
            set_sync_state(
                con,
                running=True,
                owner_pid=os.getpid(),
                started_at=now_text(),
                finished_at=None,
                message="بدأت المزامنة",
                added=0,
                updated=0,
            )
            _sync_thread = threading.Thread(
                target=run_sync,
                kwargs={"account_id": account_id, "max_pages": max_pages},
                daemon=True,
            )
            _sync_thread.start()
        except Exception:
            unlock_sync()
            raise
        finally:
            con.close()
        return True


def auto_sync_enabled():
    return os.environ.get("FTTH_SYNC_AUTO", "1") not in {"0", "false", "False", "no"}


def seconds_until_next_sync(con):
    interval = AUTO_INTERVAL_MINUTES * 60
    finished = sync_state(con).get("finished_at")
    if not finished:
        return 30
    try:
        last = datetime.strptime(str(finished)[:19], "%Y-%m-%d %H:%M:%S")
    except ValueError:
        return 30
    remain = interval - (datetime.now() - last).total_seconds()
    return max(30, remain)


def auto_sync_loop():
    while True:
        con = db.connect()
        try:
            wait_for = seconds_until_next_sync(con)
        finally:
            con.close()
        time.sleep(wait_for)
        try:
            start_sync()
        except Exception:
            log.exception("automatic client sync failed")
        time.sleep(30)


def start_auto_sync():
    global _auto_thread
    if not auto_sync_enabled():
        return False
    with _sync_lock:
        if _auto_thread and _auto_thread.is_alive():
            return False
        _auto_thread = threading.Thread(
            target=auto_sync_loop,
            name="clients-auto-sync",
            daemon=True,
        )
        _auto_thread.start()
        return True


def save_office_account(con, values, account_id=None):
    account_type = values.get("type_sas")
    if account_type not in {"SAS", "CMS_JAZIRA"}:
        raise ValueError("نوع الحساب غير صالح")
    username = (values.get("username") or "").strip()
    if not username:
        raise ValueError("اسم المستخدم مطلوب")
    link = (values.get("link") or "").strip() or (
        DEFAULT_SAS_LINK if account_type == "SAS" else DEFAULT_CMS_LINK
    )
    office_id = values.get("office_id")
    label = (values.get("label") or "").strip() or username
    password = values.get("password") or ""
    if account_id:
        row = con.execute("SELECT * FROM office_accounts WHERE id = ?", (account_id,)).fetchone()
        if not row:
            raise ValueError("الحساب غير موجود")
        stored_password = encode_secret(password) if password else row["password"]
        con.execute(
            """UPDATE office_accounts
               SET office_id = ?, label = ?, type_sas = ?, link = ?, username = ?, password = ?
               WHERE id = ?""",
            (office_id, label, account_type, link, username, stored_password, account_id),
        )
        return account_id
    if not password:
        raise ValueError("كلمة المرور مطلوبة")
    con.execute(
        """INSERT INTO office_accounts (
               office_id, label, connection_sas, type_sas, link, username, password, page_agent
           ) VALUES (?, ?, 1, ?, ?, ?, ?, 1)""",
        (office_id, label, account_type, link, username, encode_secret(password)),
    )
    return con.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]


def run_cli(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    account_id = int(argv[0]) if argv else None
    con = db.connect()
    try:
        ensure_sync_schema(con)
        import_legacy_once(con)
        con.commit()
        state = clear_stale_sync(con)
        if state.get("running") and sync_owner_alive(state):
            print("المزامنة تعمل الآن")
            return 0
    finally:
        con.close()
    if not try_lock_sync():
        print("المزامنة تعمل الآن")
        return 0
    result = run_sync(account_id=account_id)
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_cli())
