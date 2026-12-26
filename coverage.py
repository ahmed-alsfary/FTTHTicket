"""Import ring, cabinet, and agent coverage from the Enkas FDT/FAT sheet."""

import json
import re
from pathlib import Path

COVERAGE_DIR = Path(__file__).resolve().parent / "data" / "coverage"
COVERAGE_JSON = COVERAGE_DIR / "cabinets.json"
COVERAGE_XLSX = COVERAGE_DIR / "fdt-fat-enekas.xlsx"

RING_COLORS = {
    "ring 1": "أصفر",
    "ring 2": "بنفسجي",
    "ring 3": "أحمر",
}
YELLOW_FDTS = {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15, 25, 26, 27, 28, 29, 30, 31, 43}
PURPLE_FDTS = {16, 17, 18, 19, 20, 21, 22, 23, 24}
RED_RING_FDTS = {32, 33, 34, 35, 36, 37, 38, 39, 40, 41, 42}
RED_EXTRA_FDTS = {44, 45, 46, 87, 88, 89, 90}

FEEDER_HEX = {
    "أصفر": "#eab308",
    "بنفسجي": "#7c3aed",
    "أحمر": "#dc2626",
    "بنوك": "#2563eb",
}


def cabinet_code(number, area):
    if area == "Bnook":
        return f"FDT {int(number):02d} Bnook"
    if int(number) == 43:
        return "FDT43"
    return f"FDT {int(number):02d}"


def ring_for(number, area):
    if area == "Bnook":
        return ""
    number = int(number)
    if number in YELLOW_FDTS:
        return "ring 1"
    if number in PURPLE_FDTS:
        return "ring 2"
    if number in RED_RING_FDTS:
        return "ring 3"
    return ""


def color_for(number, area):
    if area == "Bnook":
        return "بنوك"
    number = int(number)
    if number in YELLOW_FDTS:
        return "أصفر"
    if number in PURPLE_FDTS:
        return "بنفسجي"
    if number in RED_RING_FDTS or number in RED_EXTRA_FDTS:
        return "أحمر"
    return ""


def normalize_text(value):
    text = "" if value is None else str(value)
    text = text.replace("GDT", "FDT").replace("gdt", "FDT")
    text = text.replace("–", "-").replace("—", "-")
    text = re.sub(r"(\d)\s*TO\s*(\d)", r"\1 TO \2", text, flags=re.I)
    text = re.sub(r"(\d)TO\s*(\d)", r"\1 TO \2", text, flags=re.I)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def parse_fdt_column(value):
    if value is None or str(value).strip() == "":
        return []
    return [int(item) for item in re.findall(r"\d+", str(value))]


def expand_fat_numbers(text, default_all=False):
    raw = normalize_text(text)
    raw = re.sub(r"(\d+)\s*-\s*TO\s*(\d+)", r"\1 TO \2", raw, flags=re.I)
    raw = re.sub(r"(\d+)\s*TO\s*(\d+)\s*TO\s*(\d+)", r"\1 TO \3", raw, flags=re.I)
    if not raw:
        return list(range(1, 49)) if default_all else []
    if re.search(r"ALL\s*FATS?", raw, re.I):
        return list(range(1, 49))
    numbers = set()
    consumed = raw
    for start, end in re.findall(r"(\d+)\s*TO\s*(\d+)", raw, flags=re.I):
        left, right = int(start), int(end)
        if left > right:
            left, right = right, left
        if right - left <= 80:
            numbers.update(range(left, right + 1))
        consumed = re.sub(rf"{start}\s*TO\s*{end}", " ", consumed, count=1, flags=re.I)
    compact_ranges = re.findall(r"\b(\d+)-(\d+)\b", consumed)
    if compact_ranges:
        for start, end in compact_ranges:
            left, right = int(start), int(end)
            if left > right:
                left, right = right, left
            if right - left <= 80:
                numbers.update(range(left, right + 1))
            consumed = consumed.replace(f"{start}-{end}", " ", 1)
    for start, end in re.findall(r"(\d+)\s+-(\d+)", consumed):
        left, right = int(start), int(end)
        if left < right and 1 < right - left <= 80:
            numbers.update(range(left, right + 1))
            consumed = re.sub(rf"{start}\s+-{end}", " ", consumed, count=1)
    spaced = re.findall(r"\d+", consumed)
    if not numbers and len(spaced) == 2 and re.search(r"\d+\s*-\s*\d+", raw):
        left, right = int(spaced[0]), int(spaced[1])
        if left > right:
            left, right = right, left
        if right - left <= 80:
            return list(range(left, right + 1))
    for item in spaced:
        value = int(item)
        if 1 <= value <= 96:
            numbers.add(value)
    return sorted(numbers)


def split_agent_blocks(fat_text, default_fdts):
    text = normalize_text(fat_text)
    defaults = list(default_fdts)
    if not text:
        return [(defaults, list(range(1, 49)), "ALL FATS 48")]

    group_re = re.compile(
        r"(?:FDT\s*FAT|FDT\s*(\d+)((?:\s*[&,]\s*(?:FDT\s*)?\d+)*)|FAT\s*(\d+)\s*FAT|(?<![A-Z0-9])(\d+)\s*\()",
        re.I,
    )
    matches = list(group_re.finditer(text))
    if not matches:
        fats = expand_fat_numbers(text, default_all=bool(defaults))
        return [(defaults, fats, text)]

    parsed = []
    prefix = text[: matches[0].start()].strip(" &,-")
    if prefix and defaults:
        prefix_fats = expand_fat_numbers(prefix, default_all=False)
        if prefix_fats:
            parsed.append((defaults, prefix_fats, prefix, False))

    for index, match in enumerate(matches):
        unnumbered = match.group(0).upper().startswith("FDT FAT")
        if unnumbered:
            numbers = []
        elif match.group(1):
            numbers = [int(match.group(1))]
            extra = match.group(2) or ""
            numbers.extend(int(item) for item in re.findall(r"\d+", extra))
        elif match.group(3):
            numbers = [int(match.group(3))]
        else:
            numbers = [int(match.group(4))]
        end = matches[index + 1].start() if index + 1 < len(matches) else len(text)
        spec = text[match.end() : end].strip(" &,-")
        fats = expand_fat_numbers(spec, default_all=True)
        parsed.append((sorted(set(numbers)), fats, spec or "ALL FATS 48", unnumbered))

    assigned = set()
    blocks = []
    pending = []
    for numbers, fats, spec, unnumbered in parsed:
        if unnumbered:
            pending.append((fats, spec))
            continue
        assigned.update(numbers)
        blocks.append((numbers, fats, spec))
    for fats, spec in pending:
        numbers = [number for number in defaults if number not in assigned]
        if not numbers:
            continue
        assigned.update(numbers)
        blocks.append((sorted(set(numbers)), fats, spec))

    leftover = [number for number in defaults if number not in assigned]
    if leftover:
        blocks.append((leftover, [], "مذكور في عمود FDT بدون تفصيل أعمدة"))
    return blocks


def load_excel_rows(path=COVERAGE_XLSX):
    import openpyxl

    workbook = openpyxl.load_workbook(path, data_only=True)
    try:
        sheet = workbook[workbook.sheetnames[0]]
        rows = []
        previous = None
        for index, row in enumerate(sheet.iter_rows(values_only=True), 1):
            if index == 1:
                continue
            name, sas, area, account_type, fdt, fat, feeder = (list(row) + [None] * 7)[:7]
            if all(item is None or str(item).strip() == "" for item in (name, sas, area, account_type, fdt, fat, feeder)):
                continue
            if name is None and previous is not None:
                name = previous["name"]
                sas = previous["sas"]
                area = previous["area"]
                account_type = previous["type"]
                if fdt is None:
                    fdt = previous["fdt_raw"]
            record = {
                "name": str(name).strip() if name else "",
                "sas": str(sas).strip() if sas else "",
                "area": str(area).strip() if area else "",
                "type": str(account_type).strip() if account_type else "",
                "fdt_raw": fdt,
                "fat_raw": "" if fat is None else str(fat).strip(),
                "feeder": str(feeder).strip() if feeder else "",
            }
            area_key = record["area"].lower()
            feeder_key = record["feeder"].lower()
            if area_key == "bnook" or (not area_key and feeder_key == "bnook"):
                record["area"] = "Bnook"
            else:
                record["area"] = "Sha3b"
            previous = record
            rows.append(record)
        return rows
    finally:
        workbook.close()


def build_coverage(path=COVERAGE_XLSX):
    cabinets = {}
    for record in load_excel_rows(path):
        default_fdts = parse_fdt_column(record["fdt_raw"])
        blocks = split_agent_blocks(record["fat_raw"], default_fdts)
        mentioned = set(default_fdts)
        for fdts, _fats, _spec in blocks:
            mentioned.update(fdts)
        if not mentioned:
            continue
        for fdts, fats, spec in blocks:
            targets = fdts or default_fdts
            for number in targets:
                area = record["area"]
                key = (area, int(number))
                cabinet = cabinets.setdefault(
                    key,
                    {
                        "area": area,
                        "number": int(number),
                        "code": cabinet_code(number, area),
                        "ring": ring_for(number, area),
                        "color": color_for(number, area),
                        "agents": [],
                    },
                )
                cabinet["agents"].append(
                    {
                        "name": record["name"],
                        "sas": record["sas"],
                        "type": record["type"],
                        "fats": fats,
                        "fat_spec": spec,
                    }
                )
    for cabinet in cabinets.values():
        detailed = {
            (agent["name"], agent["sas"])
            for agent in cabinet["agents"]
            if agent["fats"]
        }
        cabinet["agents"] = [
            agent
            for agent in cabinet["agents"]
            if agent["fats"] or (agent["name"], agent["sas"]) not in detailed
        ]
    ordered = [cabinets[key] for key in sorted(cabinets, key=lambda item: (item[0] != "Sha3b", item[1]))]
    return {
        "source": "data/coverage/fdt-fat-enekas.xlsx",
        "rings": [
            {"code": "ring 1", "color": "أصفر", "cabinets": sorted(YELLOW_FDTS)},
            {"code": "ring 2", "color": "بنفسجي", "cabinets": sorted(PURPLE_FDTS)},
            {"code": "ring 3", "color": "أحمر", "cabinets": sorted(RED_RING_FDTS)},
        ],
        "extra_red": sorted(RED_EXTRA_FDTS),
        "cabinets": ordered,
    }


def write_coverage_json(path=COVERAGE_XLSX, dest=COVERAGE_JSON):
    payload = build_coverage(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def load_coverage():
    xlsx_newer = COVERAGE_XLSX.exists() and (
        not COVERAGE_JSON.exists()
        or COVERAGE_XLSX.stat().st_mtime > COVERAGE_JSON.stat().st_mtime
    )
    if xlsx_newer:
        try:
            return write_coverage_json()
        except ImportError:
            pass
    if COVERAGE_JSON.exists():
        try:
            return json.loads(COVERAGE_JSON.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            if COVERAGE_XLSX.exists():
                try:
                    return write_coverage_json()
                except ImportError:
                    pass
            return {"rings": [], "cabinets": [], "extra_red": []}
    if COVERAGE_XLSX.exists():
        return write_coverage_json()
    return {"rings": [], "cabinets": [], "extra_red": []}


def normalize_office_name(value):
    text = "" if value is None else str(value)
    text = text.split("/")[0]
    text = text.translate(str.maketrans({
        "أ": "ا",
        "إ": "ا",
        "آ": "ا",
        "ة": "ه",
        "ى": "ي",
        "ؤ": "و",
        "ئ": "ي",
    }))
    return re.sub(r"[\s_ـ]+", "", text)


def match_office_id(con, agent_name, sas_user):
    usernames = [part.strip() for part in re.split(r"[/,]", sas_user or "") if part.strip()]
    for username in usernames:
        row = con.execute(
            "SELECT office_id FROM office_accounts WHERE LOWER(username) = LOWER(?) AND office_id IS NOT NULL",
            (username,),
        ).fetchone()
        if row:
            return row["office_id"]
        row = con.execute(
            "SELECT office_id FROM clients WHERE LOWER(username) = LOWER(?) AND office_id IS NOT NULL AND deleted_at IS NULL",
            (username,),
        ).fetchone()
        if row:
            return row["office_id"]
    compact = normalize_office_name(agent_name)
    if not compact:
        return None
    offices = list(con.execute("SELECT id, name FROM client_offices"))
    exact = [office for office in offices if normalize_office_name(office["name"]) == compact]
    if len(exact) == 1:
        return exact[0]["id"]
    longer = [
        office
        for office in offices
        if len(compact) >= 4
        and normalize_office_name(office["name"]).startswith(compact)
        and normalize_office_name(office["name"]) != compact
    ]
    if len(longer) == 1:
        return longer[0]["id"]
    return None


def find_cabinet(con, code, number, area):
    row = con.execute("SELECT * FROM fdts WHERE code = ?", (code,)).fetchone()
    if row:
        return row
    if area == "Bnook":
        rows = con.execute("SELECT * FROM fdts").fetchall()
        for item in rows:
            blob = f"{item['code']} {item['name']}".lower()
            if "bnook" in blob and re.search(rf"(^|[^0-9])0*{int(number)}([^0-9]|$)", blob):
                return item
        return None
    padded = f"FDT {int(number):02d}"
    plain = f"FDT {int(number)}"
    compact = f"FDT{int(number)}"
    for candidate in (code, padded, plain, compact, f"FDT{int(number):02d}"):
        row = con.execute("SELECT * FROM fdts WHERE code = ? OR name = ?", (candidate, candidate)).fetchone()
        if row:
            return row
    return None


def ensure_cabinet(con, cabinet):
    import db

    row = find_cabinet(con, cabinet["code"], cabinet["number"], cabinet["area"])
    if row is None:
        con.execute(
            """INSERT INTO fdts (code, name, area, source, ring_code, feeder_color)
               VALUES (?, ?, ?, 'coverage', ?, ?)""",
            (
                cabinet["code"],
                cabinet["code"],
                "البنوك" if cabinet["area"] == "Bnook" else "الشعب",
                cabinet["ring"],
                cabinet["color"],
            ),
        )
        row = con.execute("SELECT * FROM fdts WHERE code = ?", (cabinet["code"],)).fetchone()
        db.ensure_ports(con, row["id"])
    else:
        area = row["area"] or ("البنوك" if cabinet["area"] == "Bnook" else "الشعب")
        ring_code = row["ring_code"] or cabinet["ring"]
        con.execute(
            "UPDATE fdts SET area = ?, ring_code = ?, feeder_color = ? WHERE id = ?",
            (area, ring_code, cabinet["color"], row["id"]),
        )
        row = con.execute("SELECT * FROM fdts WHERE id = ?", (row["id"],)).fetchone()
    return row


def fat_index(name, code=""):
    for text in (name, code):
        match = re.search(r"FAT[\s\-_]*(\d+)", str(text or ""), re.I)
        if match:
            return int(match.group(1))
    return None


def ensure_fat(con, cabinet_row, fat_no):
    fat_no = int(fat_no)
    for existing in con.execute("SELECT * FROM fats WHERE fdt_id = ?", (cabinet_row["id"],)):
        if fat_index(existing["name"], existing["code"]) == fat_no:
            return existing
    name = f"FAT {fat_no}"
    code = f"{cabinet_row['code']} / {name}"
    if con.execute("SELECT id FROM fats WHERE code = ?", (code,)).fetchone():
        code = f"{code} #{cabinet_row['id']}"
    con.execute(
        "INSERT INTO fats (code, name, area, fdt_id) VALUES (?, ?, ?, ?)",
        (code, name, cabinet_row["area"] or "", cabinet_row["id"]),
    )
    return con.execute("SELECT * FROM fats WHERE code = ?", (code,)).fetchone()


def drop_duplicate_fats(con):
    rows = con.execute("SELECT id, fdt_id, code, name FROM fats ORDER BY id").fetchall()
    seen = {}
    for row in rows:
        number = fat_index(row["name"], row["code"])
        if number is None:
            continue
        key = (row["fdt_id"], number)
        keep_id = seen.get(key)
        if keep_id is None:
            seen[key] = row["id"]
            continue
        linked = con.execute(
            "SELECT id FROM fdt_ports WHERE fat_id = ? LIMIT 1", (row["id"],)
        ).fetchone()
        if linked:
            continue
        con.execute("DELETE FROM fats WHERE id = ?", (row["id"],))


def import_coverage(con):
    payload = load_coverage()
    if not payload.get("cabinets"):
        return
    con.execute(
        """CREATE TABLE IF NOT EXISTS cabinet_agents (
            id INTEGER PRIMARY KEY,
            fdt_id INTEGER NOT NULL,
            office_id INTEGER,
            agent_name TEXT NOT NULL,
            sas_user TEXT DEFAULT '',
            account_type TEXT DEFAULT '',
            fat_spec TEXT DEFAULT '',
            fat_numbers TEXT DEFAULT '',
            source TEXT NOT NULL DEFAULT 'excel',
            FOREIGN KEY (fdt_id) REFERENCES fdts(id),
            FOREIGN KEY (office_id) REFERENCES client_offices(id)
        )"""
    )
    for ring_code, color in RING_COLORS.items():
        con.execute("UPDATE rings SET feeder_color = ? WHERE code = ?", (color, ring_code))

    con.execute(
        "CREATE INDEX IF NOT EXISTS idx_cabinet_agents_fdt ON cabinet_agents(fdt_id)"
    )
    con.execute("DELETE FROM cabinet_agents WHERE source = 'excel'")
    drop_duplicate_fats(con)
    for cabinet in payload["cabinets"]:
        row = ensure_cabinet(con, cabinet)
        seen = set()
        for agent in cabinet["agents"]:
            key = (agent["name"], agent["sas"], tuple(agent.get("fats") or []))
            if key in seen:
                continue
            seen.add(key)
            office_id = match_office_id(con, agent["name"], agent["sas"])
            fats = agent.get("fats") or []
            for fat_no in fats:
                ensure_fat(con, row, fat_no)
            con.execute(
                """INSERT INTO cabinet_agents
                   (fdt_id, office_id, agent_name, sas_user, account_type, fat_spec, fat_numbers, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'excel')""",
                (
                    row["id"],
                    office_id,
                    agent["name"],
                    agent["sas"],
                    agent["type"],
                    agent.get("fat_spec") or "",
                    ",".join(str(item) for item in fats),
                ),
            )


def format_fat_ranges(values):
    numbers = sorted({int(item) for item in values if str(item).strip()})
    if not numbers:
        return "—"
    ranges = []
    start = prev = numbers[0]
    for number in numbers[1:]:
        if number == prev + 1:
            prev = number
            continue
        ranges.append(f"{start}" if start == prev else f"{start}–{prev}")
        start = prev = number
    ranges.append(f"{start}" if start == prev else f"{start}–{prev}")
    return "، ".join(ranges)


def parse_fat_numbers(text):
    if not text:
        return []
    return [int(item) for item in str(text).split(",") if item.strip().isdigit()]


def agents_for_fdt(con, fdt_id):
    return con.execute(
        """SELECT cabinet_agents.*, client_offices.name AS office_name
           FROM cabinet_agents
           LEFT JOIN client_offices ON client_offices.id = cabinet_agents.office_id
           WHERE cabinet_agents.fdt_id = ?
           ORDER BY cabinet_agents.agent_name, cabinet_agents.sas_user""",
        (fdt_id,),
    ).fetchall()


def agent_summary_sql():
    return """SELECT fdts.id,
                     GROUP_CONCAT(DISTINCT cabinet_agents.agent_name) AS agent_names,
                     COUNT(DISTINCT cabinet_agents.agent_name) AS agent_count
              FROM fdts
              LEFT JOIN cabinet_agents ON cabinet_agents.fdt_id = fdts.id
              GROUP BY fdts.id"""


if __name__ == "__main__":
    data = write_coverage_json()
    print("cabinets", len(data["cabinets"]))
    print("sha3b", sum(1 for item in data["cabinets"] if item["area"] == "Sha3b"))
    print("bnook", sum(1 for item in data["cabinets"] if item["area"] == "Bnook"))
