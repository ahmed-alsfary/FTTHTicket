import csv
import logging
import os
import sqlite3
import threading
import weakref
from datetime import date, datetime, timedelta
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent / "data" / "ftth.db"
LAYOUT_DIR = Path(__file__).resolve().parent / "data" / "layout"
JOURNAL_MAGIC = bytes.fromhex("d9d505f920a163d7")
log = logging.getLogger(__name__)
MYSQL_CONFIG = {
    "host": os.environ.get("FTTH_MYSQL_HOST", "127.0.0.1"),
    "port": int(os.environ.get("FTTH_MYSQL_PORT", "3306")),
    "user": os.environ.get("FTTH_MYSQL_USER", "root"),
    "password": os.environ.get("FTTH_MYSQL_PASSWORD", ""),
    "database": os.environ.get("FTTH_MYSQL_DATABASE", "ftth_storm_db"),
}
CLIENT_SAMPLE_QUERIES = (
    """SELECT * FROM agents
       WHERE deleted_at IS NULL AND status = 'Active' AND is_online = 1
         AND phone IS NOT NULL AND phone != '' AND fdt_value IS NOT NULL
       ORDER BY id DESC LIMIT 40""",
    """SELECT * FROM agents
       WHERE deleted_at IS NULL AND status = 'Active' AND is_online = 0
         AND phone IS NOT NULL AND phone != '' AND fdt_value IS NOT NULL
       ORDER BY id DESC LIMIT 40""",
    """SELECT * FROM agents
       WHERE deleted_at IS NULL AND status = 'Expired'
         AND phone IS NOT NULL AND phone != '' AND fdt_value IS NOT NULL
       ORDER BY id DESC LIMIT 40""",
    """SELECT * FROM agents
       WHERE deleted_at IS NULL AND (status IS NULL OR is_suspended = 1)
         AND phone IS NOT NULL AND phone != ''
       ORDER BY id DESC LIMIT 20""",
    """SELECT * FROM agents
       WHERE deleted_at IS NULL AND office_id IS NOT NULL
       ORDER BY id DESC LIMIT 20""",
)
CLIENT_COLUMNS = (
    "id",
    "ftth_id",
    "ftth_uuid",
    "sas_id",
    "name",
    "mother_name",
    "national_id_card",
    "phone",
    "secondary_phone",
    "username",
    "password",
    "office_id",
    "city_id",
    "fdt_id",
    "port",
    "fat_id",
    "port_id",
    "profile_id",
    "cabin_number",
    "tel_number",
    "notes",
    "ont",
    "ont_vendor",
    "fdt_value",
    "fat",
    "status",
    "mac_address",
    "ip_address",
    "is_trial",
    "is_pending",
    "is_suspended",
    "address",
    "neighborhood",
    "mahala",
    "street",
    "house",
    "nearest_point",
    "latitude",
    "longitude",
    "created_at",
    "updated_at",
    "deleted_at",
    "profile_name",
    "profile_card",
    "parent_name",
    "expiration",
    "started_at",
    "first_started_at",
    "office_account_id",
    "is_ftth",
    "is_online",
    "onu_status",
    "onu_last_status_change",
    "onu_signal",
    "onu_signal_in",
    "onu_signal_out",
    "distance",
    "last_send_whatsapp_at",
)

_journal_lock = threading.Lock()
_open_connections = 0
_journal_snapshot = None

SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    code TEXT NOT NULL,
    note TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS employees (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    phone TEXT DEFAULT '',
    job TEXT NOT NULL,
    role TEXT NOT NULL,
    department_id INTEGER,
    leader_id INTEGER,
    pin TEXT DEFAULT '',
    active INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (department_id) REFERENCES departments(id),
    FOREIGN KEY (leader_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY,
    username TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    employee_id INTEGER NOT NULL,
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS shifts (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    start_time TEXT NOT NULL,
    end_time TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS shift_assignments (
    id INTEGER PRIMARY KEY,
    employee_id INTEGER NOT NULL,
    shift_id INTEGER NOT NULL,
    work_date TEXT NOT NULL,
    UNIQUE (employee_id, work_date),
    FOREIGN KEY (employee_id) REFERENCES employees(id),
    FOREIGN KEY (shift_id) REFERENCES shifts(id)
);

CREATE TABLE IF NOT EXISTS punches (
    id INTEGER PRIMARY KEY,
    employee_id INTEGER NOT NULL,
    punched_at TEXT NOT NULL,
    direction TEXT NOT NULL,
    source TEXT NOT NULL,
    note TEXT DEFAULT '',
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS leaves (
    id INTEGER PRIMARY KEY,
    employee_id INTEGER NOT NULL,
    kind TEXT NOT NULL,
    date_from TEXT NOT NULL,
    date_to TEXT NOT NULL,
    reason TEXT DEFAULT '',
    status TEXT NOT NULL,
    decided_by INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS overtime (
    id INTEGER PRIMARY KEY,
    employee_id INTEGER NOT NULL,
    work_date TEXT NOT NULL,
    hours REAL NOT NULL,
    reason TEXT DEFAULT '',
    status TEXT NOT NULL,
    decided_by INTEGER,
    created_at TEXT NOT NULL,
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    customer TEXT NOT NULL,
    phone TEXT DEFAULT '',
    area TEXT DEFAULT '',
    fat TEXT DEFAULT '',
    address TEXT DEFAULT '',
    kind TEXT NOT NULL,
    priority TEXT NOT NULL,
    status TEXT NOT NULL,
    department_id INTEGER,
    leader_id INTEGER,
    assignee_id INTEGER,
    description TEXT DEFAULT '',
    created_by INTEGER,
    created_at TEXT NOT NULL,
    closed_at TEXT,
    FOREIGN KEY (department_id) REFERENCES departments(id)
);

CREATE TABLE IF NOT EXISTS ticket_notes (
    id INTEGER PRIMARY KEY,
    ticket_id INTEGER NOT NULL,
    employee_id INTEGER,
    note TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id)
);

CREATE TABLE IF NOT EXISTS work_items (
    id INTEGER PRIMARY KEY,
    work_date TEXT NOT NULL,
    shift_id INTEGER,
    ticket_id INTEGER,
    employee_id INTEGER,
    area TEXT DEFAULT '',
    task TEXT NOT NULL,
    status TEXT NOT NULL,
    FOREIGN KEY (ticket_id) REFERENCES tickets(id),
    FOREIGN KEY (employee_id) REFERENCES employees(id)
);

CREATE TABLE IF NOT EXISTS fdts (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    area TEXT DEFAULT '',
    address TEXT DEFAULT '',
    note TEXT DEFAULT '',
    source TEXT NOT NULL DEFAULT 'local',
    ring_code TEXT DEFAULT '',
    core_count INTEGER NOT NULL DEFAULT 0,
    core_from INTEGER,
    core_to INTEGER,
    tube_names TEXT DEFAULT '',
    tube_count INTEGER NOT NULL DEFAULT 0,
    splitters TEXT DEFAULT '',
    odf_names TEXT DEFAULT '',
    olt_names TEXT DEFAULT '',
    board_names TEXT DEFAULT '',
    live_count INTEGER NOT NULL DEFAULT 0,
    dark_count INTEGER NOT NULL DEFAULT 0,
    live_pct REAL NOT NULL DEFAULT 0,
    feeder_color TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS fats (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    area TEXT DEFAULT '',
    fdt_id INTEGER NOT NULL,
    note TEXT DEFAULT '',
    FOREIGN KEY (fdt_id) REFERENCES fdts(id)
);

CREATE TABLE IF NOT EXISTS fdt_ports (
    id INTEGER PRIMARY KEY,
    fdt_id INTEGER NOT NULL,
    lane TEXT NOT NULL,
    port_no INTEGER NOT NULL,
    status TEXT NOT NULL DEFAULT 'free',
    fat_id INTEGER,
    note TEXT DEFAULT '',
    UNIQUE (fdt_id, lane, port_no),
    FOREIGN KEY (fdt_id) REFERENCES fdts(id),
    FOREIGN KEY (fat_id) REFERENCES fats(id)
);

CREATE TABLE IF NOT EXISTS olts (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    area TEXT DEFAULT '',
    note TEXT DEFAULT '',
    board_count INTEGER NOT NULL DEFAULT 0,
    port_count INTEGER NOT NULL DEFAULT 0,
    live_count INTEGER NOT NULL DEFAULT 0,
    dark_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS rings (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    core_count INTEGER NOT NULL,
    tube_count INTEGER NOT NULL,
    fdt_count INTEGER NOT NULL DEFAULT 0,
    fdt_names TEXT DEFAULT '',
    odf_names TEXT DEFAULT '',
    olt_names TEXT DEFAULT '',
    live_count INTEGER NOT NULL DEFAULT 0,
    dark_count INTEGER NOT NULL DEFAULT 0,
    live_pct REAL NOT NULL DEFAULT 0,
    feeder_color TEXT DEFAULT ''
);

CREATE TABLE IF NOT EXISTS cabinet_agents (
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
);
CREATE INDEX IF NOT EXISTS idx_cabinet_agents_fdt ON cabinet_agents(fdt_id);

CREATE TABLE IF NOT EXISTS odfs (
    id INTEGER PRIMARY KEY,
    code TEXT NOT NULL UNIQUE,
    core_count INTEGER NOT NULL,
    ring_names TEXT DEFAULT '',
    fdt_names TEXT DEFAULT '',
    olt_names TEXT DEFAULT '',
    cassettes TEXT DEFAULT '',
    live_count INTEGER NOT NULL DEFAULT 0,
    dark_count INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS olt_boards (
    id INTEGER PRIMARY KEY,
    olt_id INTEGER NOT NULL,
    code TEXT NOT NULL,
    port_count INTEGER NOT NULL,
    live_count INTEGER NOT NULL,
    dark_count INTEGER NOT NULL,
    port_numbers TEXT DEFAULT '',
    UNIQUE (olt_id, code),
    FOREIGN KEY (olt_id) REFERENCES olts(id)
);

CREATE TABLE IF NOT EXISTS color_codes (
    position INTEGER PRIMARY KEY,
    fiber_name TEXT NOT NULL,
    tube_pair TEXT NOT NULL,
    color_en TEXT NOT NULL,
    color_ar TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS layout_tubes (
    id INTEGER PRIMARY KEY,
    ring_id INTEGER NOT NULL,
    tube_no INTEGER NOT NULL,
    tube_name TEXT NOT NULL,
    color_en TEXT NOT NULL,
    color_ar TEXT NOT NULL,
    fiber_count INTEGER NOT NULL,
    core_from INTEGER NOT NULL,
    core_to INTEGER NOT NULL,
    fdt_names TEXT DEFAULT '',
    fdt_count INTEGER NOT NULL DEFAULT 0,
    odf_code TEXT DEFAULT '',
    olt_names TEXT DEFAULT '',
    live_count INTEGER NOT NULL DEFAULT 0,
    dark_count INTEGER NOT NULL DEFAULT 0,
    UNIQUE (ring_id, tube_no),
    FOREIGN KEY (ring_id) REFERENCES rings(id)
);

CREATE TABLE IF NOT EXISTS layout_fibers (
    id INTEGER PRIMARY KEY,
    ring_id INTEGER NOT NULL,
    core_no INTEGER NOT NULL,
    tube_id INTEGER NOT NULL,
    tube_no INTEGER NOT NULL,
    tube_name TEXT DEFAULT '',
    tube_color_en TEXT DEFAULT '',
    tube_color_ar TEXT DEFAULT '',
    fiber_name TEXT DEFAULT '',
    fiber_no INTEGER NOT NULL,
    fiber_color_en TEXT DEFAULT '',
    fiber_color_ar TEXT DEFAULT '',
    fdt_id INTEGER,
    fdt_name TEXT DEFAULT '',
    fdt_port TEXT DEFAULT '',
    splitter TEXT DEFAULT '',
    odf_id INTEGER,
    odf_code TEXT DEFAULT '',
    cassette TEXT DEFAULT '',
    odf_port TEXT DEFAULT '',
    olt_id INTEGER,
    olt_code TEXT DEFAULT '',
    board TEXT DEFAULT '',
    olt_port TEXT DEFAULT '',
    patch_active TEXT DEFAULT '',
    patch_protection TEXT DEFAULT '',
    gpon_a TEXT DEFAULT '',
    gpon_p TEXT DEFAULT '',
    status TEXT NOT NULL,
    UNIQUE (ring_id, core_no),
    FOREIGN KEY (ring_id) REFERENCES rings(id),
    FOREIGN KEY (tube_id) REFERENCES layout_tubes(id),
    FOREIGN KEY (fdt_id) REFERENCES fdts(id),
    FOREIGN KEY (odf_id) REFERENCES odfs(id),
    FOREIGN KEY (olt_id) REFERENCES olts(id)
);

CREATE TABLE IF NOT EXISTS layout_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ring_cables (
    id INTEGER PRIMARY KEY,
    olt_id INTEGER NOT NULL,
    code TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    fiber_count INTEGER NOT NULL DEFAULT 288,
    tube_count INTEGER NOT NULL DEFAULT 12,
    FOREIGN KEY (olt_id) REFERENCES olts(id)
);

CREATE TABLE IF NOT EXISTS cable_tubes (
    id INTEGER PRIMARY KEY,
    cable_id INTEGER NOT NULL,
    tube_no INTEGER NOT NULL,
    fiber_from INTEGER NOT NULL,
    fiber_to INTEGER NOT NULL,
    fdt_id INTEGER,
    UNIQUE (cable_id, tube_no),
    FOREIGN KEY (cable_id) REFERENCES ring_cables(id),
    FOREIGN KEY (fdt_id) REFERENCES fdts(id)
);

CREATE TABLE IF NOT EXISTS cable_fibers (
    id INTEGER PRIMARY KEY,
    tube_id INTEGER NOT NULL,
    fiber_no INTEGER NOT NULL,
    fiber_in_tube INTEGER NOT NULL,
    UNIQUE (tube_id, fiber_in_tube),
    FOREIGN KEY (tube_id) REFERENCES cable_tubes(id)
);

CREATE TABLE IF NOT EXISTS client_offices (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY,
    ftth_id TEXT,
    ftth_uuid TEXT,
    sas_id TEXT,
    name TEXT NOT NULL,
    mother_name TEXT,
    national_id_card TEXT,
    phone TEXT,
    secondary_phone TEXT,
    username TEXT,
    password TEXT,
    office_id INTEGER,
    city_id INTEGER,
    fdt_id INTEGER,
    port TEXT,
    fat_id TEXT,
    port_id TEXT,
    profile_id TEXT,
    cabin_number TEXT,
    tel_number TEXT,
    notes TEXT,
    ont TEXT,
    ont_vendor TEXT,
    fdt_value TEXT,
    fat TEXT,
    status TEXT,
    mac_address TEXT,
    ip_address TEXT,
    is_trial INTEGER NOT NULL DEFAULT 0,
    is_pending INTEGER NOT NULL DEFAULT 0,
    is_suspended INTEGER NOT NULL DEFAULT 0,
    address TEXT,
    neighborhood TEXT,
    mahala TEXT,
    street INTEGER,
    house INTEGER,
    nearest_point TEXT,
    latitude TEXT,
    longitude TEXT,
    created_at TEXT,
    updated_at TEXT,
    deleted_at TEXT,
    profile_name TEXT,
    profile_card TEXT,
    parent_name TEXT,
    expiration TEXT,
    started_at TEXT,
    first_started_at TEXT,
    office_account_id INTEGER,
    is_ftth INTEGER NOT NULL DEFAULT 1,
    is_online INTEGER NOT NULL DEFAULT 0,
    onu_status TEXT,
    onu_last_status_change TEXT,
    onu_signal TEXT,
    onu_signal_in REAL,
    onu_signal_out REAL,
    distance INTEGER,
    last_send_whatsapp_at TEXT,
    FOREIGN KEY (office_id) REFERENCES client_offices(id)
);
"""


def _journal_path():
    return Path(str(DB_PATH) + "-journal")


def _preserved_journal_bytes():
    journal_path = _journal_path()
    if not journal_path.exists():
        return None
    data = journal_path.read_bytes()
    if data.startswith(JOURNAL_MAGIC):
        return None
    return data


def _restore_preserved_journal():
    if _journal_snapshot is None:
        return
    _journal_path().write_bytes(_journal_snapshot)


def _release_open_connection():
    global _open_connections
    with _journal_lock:
        _open_connections = max(0, _open_connections - 1)
        if _open_connections == 0:
            _restore_preserved_journal()


class Connection(sqlite3.Connection):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._journal_finalizer = weakref.finalize(self, _release_open_connection)

    def close(self):
        super().close()
        self._journal_finalizer()


def connect():
    global _open_connections, _journal_snapshot
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with _journal_lock:
        if _open_connections == 0:
            _journal_snapshot = _preserved_journal_bytes()
        _open_connections += 1
    con = None
    try:
        con = sqlite3.connect(DB_PATH, factory=Connection)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        return con
    except Exception:
        if con is not None:
            con.close()
        else:
            _release_open_connection()
        raise


def columns(con, table):
    return {row[1] for row in con.execute(f"PRAGMA table_info({table})")}


def ensure_ports(con, fdt_id):
    cabinet = con.execute("SELECT source FROM fdts WHERE id = ?", (fdt_id,)).fetchone()
    if cabinet and cabinet["source"] == "layout":
        return
    count = con.execute(
        "SELECT COUNT(*) AS n FROM fdt_ports WHERE fdt_id = ?", (fdt_id,)
    ).fetchone()["n"]
    if count:
        return
    rows = []
    for lane in ("main", "backup"):
        for port_no in range(1, 13):
            rows.append((fdt_id, lane, port_no, "free"))
    con.executemany(
        "INSERT INTO fdt_ports (fdt_id, lane, port_no, status) VALUES (?, ?, ?, ?)",
        rows,
    )


def seed_network(con):
    return


FIBERS_PER_CABLE = 288
TUBES_PER_CABLE = 12
FIBERS_PER_TUBE = FIBERS_PER_CABLE // TUBES_PER_CABLE


def ensure_cable(con, cable_id):
    count = con.execute(
        "SELECT COUNT(*) AS n FROM cable_tubes WHERE cable_id = ?", (cable_id,)
    ).fetchone()["n"]
    if count:
        return
    for tube_no in range(1, TUBES_PER_CABLE + 1):
        fiber_from = (tube_no - 1) * FIBERS_PER_TUBE + 1
        fiber_to = tube_no * FIBERS_PER_TUBE
        con.execute(
            """INSERT INTO cable_tubes (cable_id, tube_no, fiber_from, fiber_to)
               VALUES (?, ?, ?, ?)""",
            (cable_id, tube_no, fiber_from, fiber_to),
        )
        tube_id = con.execute(
            "SELECT id FROM cable_tubes WHERE cable_id = ? AND tube_no = ?",
            (cable_id, tube_no),
        ).fetchone()["id"]
        fibers = [
            (tube_id, fiber_from + offset, offset + 1)
            for offset in range(FIBERS_PER_TUBE)
        ]
        con.executemany(
            "INSERT INTO cable_fibers (tube_id, fiber_no, fiber_in_tube) VALUES (?, ?, ?)",
            fibers,
        )


def seed_olts(con):
    if con.execute("SELECT COUNT(*) AS n FROM olts").fetchone()["n"]:
        return
    con.execute(
        "INSERT INTO olts (code, name, area) VALUES ('OLT-01', 'مركز بغداد', 'بغداد')"
    )
    olt_id = con.execute("SELECT id FROM olts WHERE code = 'OLT-01'").fetchone()["id"]
    con.execute(
        "INSERT INTO ring_cables (olt_id, code, name) VALUES (?, 'RING-01', 'رنك الكرادة')",
        (olt_id,),
    )
    cable_id = con.execute(
        "SELECT id FROM ring_cables WHERE code = 'RING-01'"
    ).fetchone()["id"]
    ensure_cable(con, cable_id)
    mapping = [
        (1, "FDT-KR-01"),
        (2, "FDT-MN-01"),
        (3, "FDT-AD-01"),
        (4, "FDT-ZN-01"),
    ]
    for tube_no, fdt_code in mapping:
        fdt = con.execute("SELECT id FROM fdts WHERE code = ?", (fdt_code,)).fetchone()
        if fdt:
            con.execute(
                "UPDATE cable_tubes SET fdt_id = ? WHERE cable_id = ? AND tube_no = ?",
                (fdt["id"], cable_id, tube_no),
            )


def add_column(con, table, name, definition):
    if name not in columns(con, table):
        con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")


def read_layout(name):
    path = LAYOUT_DIR / name
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def cell(row, key):
    return (row.get(key) or "").strip()


def as_int(value, default=0):
    value = (value or "").strip()
    return int(float(value)) if value else default


def as_float(value, default=0):
    value = (value or "").strip()
    return float(value) if value else default


def import_layout(con):
    if not (LAYOUT_DIR / "04-fibers-cores.csv").exists():
        return
    imported = con.execute(
        "SELECT COUNT(*) AS n FROM layout_fibers"
    ).fetchone()["n"]
    if imported:
        return

    con.execute("DELETE FROM cable_fibers")
    con.execute("DELETE FROM cable_tubes")
    con.execute("DELETE FROM ring_cables")
    con.execute("DELETE FROM olt_boards")
    con.execute("DELETE FROM olts")

    summary = read_layout("00-network-summary.csv")[0]
    for key, value in summary.items():
        con.execute(
            "INSERT OR REPLACE INTO layout_meta (key, value) VALUES (?, ?)",
            (key, value),
        )

    for row in read_layout("06-olts.csv"):
        code = cell(row, "OLT")
        con.execute(
            """INSERT INTO olts (code, name, board_count, port_count, live_count, dark_count)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                code,
                code,
                as_int(cell(row, "البوردات")),
                as_int(cell(row, "المنافذ_الكلية")),
                as_int(cell(row, "حية")),
                as_int(cell(row, "داكنة")),
            ),
        )
    olts = {row["code"]: row["id"] for row in con.execute("SELECT id, code FROM olts")}

    for row in read_layout("07-olt-boards.csv"):
        con.execute(
            """INSERT INTO olt_boards (olt_id, code, port_count, live_count, dark_count, port_numbers)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (
                olts[cell(row, "OLT")],
                cell(row, "Board"),
                as_int(cell(row, "المنافذ")),
                as_int(cell(row, "حية")),
                as_int(cell(row, "داكنة")),
                cell(row, "أرقام_المنافذ"),
            ),
        )

    for row in read_layout("01-rings.csv"):
        con.execute(
            """INSERT INTO rings
               (code, core_count, tube_count, fdt_count, fdt_names, odf_names, olt_names,
                live_count, dark_count, live_pct)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                cell(row, "الرنك"),
                as_int(cell(row, "الأنوية")),
                as_int(cell(row, "التيوبات")),
                as_int(cell(row, "الكابينات_FDT")),
                cell(row, "أسماء_FDT"),
                cell(row, "ODF"),
                cell(row, "OLT"),
                as_int(cell(row, "حية")),
                as_int(cell(row, "داكنة")),
                as_float(cell(row, "نسبة_الحية_%")),
            ),
        )
    rings = {row["code"]: row["id"] for row in con.execute("SELECT id, code FROM rings")}

    for row in read_layout("05-odfs.csv"):
        con.execute(
            """INSERT INTO odfs
               (code, core_count, ring_names, fdt_names, olt_names, cassettes, live_count, dark_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                cell(row, "ODF"),
                as_int(cell(row, "الأنوية")),
                cell(row, "الحلقات"),
                cell(row, "الكابينات_FDT"),
                cell(row, "OLT"),
                cell(row, "Cassettes"),
                as_int(cell(row, "حية")),
                as_int(cell(row, "داكنة")),
            ),
        )
    odfs = {row["code"]: row["id"] for row in con.execute("SELECT id, code FROM odfs")}

    for row in read_layout("03-fdts-cabinets.csv"):
        code = cell(row, "الكابينة_FDT")
        existing = con.execute("SELECT id FROM fdts WHERE code = ?", (code,)).fetchone()
        values = (
            code,
            cell(row, "الرنك"),
            as_int(cell(row, "الأنوية")),
            as_int(cell(row, "Core_من"), None) if cell(row, "Core_من") else None,
            as_int(cell(row, "Core_إلى"), None) if cell(row, "Core_إلى") else None,
            cell(row, "التيوبات"),
            as_int(cell(row, "عدد_التيوبات")),
            cell(row, "Splitters"),
            cell(row, "ODF"),
            cell(row, "OLT"),
            cell(row, "Boards"),
            as_int(cell(row, "حية")),
            as_int(cell(row, "داكنة")),
            as_float(cell(row, "نسبة_الحية_%")),
        )
        if existing:
            con.execute(
                """UPDATE fdts SET name = ?, source = 'layout', ring_code = ?, core_count = ?,
                   core_from = ?, core_to = ?, tube_names = ?, tube_count = ?, splitters = ?,
                   odf_names = ?, olt_names = ?, board_names = ?, live_count = ?, dark_count = ?,
                   live_pct = ? WHERE id = ?""",
                (code, *values[1:], existing["id"]),
            )
        else:
            con.execute(
                """INSERT INTO fdts
                   (code, name, source, ring_code, core_count, core_from, core_to, tube_names,
                    tube_count, splitters, odf_names, olt_names, board_names, live_count,
                    dark_count, live_pct)
                   VALUES (?, ?, 'layout', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (code, code, *values[1:]),
            )
    fdts = {row["code"]: row["id"] for row in con.execute("SELECT id, code FROM fdts")}

    for row in read_layout("02-tubes.csv"):
        con.execute(
            """INSERT INTO layout_tubes
               (ring_id, tube_no, tube_name, color_en, color_ar, fiber_count, core_from, core_to,
                fdt_names, fdt_count, odf_code, olt_names, live_count, dark_count)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                rings[cell(row, "الرنك")],
                as_int(cell(row, "رقم_التيوب")),
                cell(row, "التيوب"),
                cell(row, "لون_التيوب_EN"),
                cell(row, "لون_التيوب_AR"),
                as_int(cell(row, "الشعرايات")),
                as_int(cell(row, "Core_من")),
                as_int(cell(row, "Core_إلى")),
                cell(row, "الكابينات_FDT"),
                as_int(cell(row, "عدد_FDT")),
                cell(row, "ODF"),
                cell(row, "OLT"),
                as_int(cell(row, "حية")),
                as_int(cell(row, "داكنة")),
            ),
        )
    tubes = {
        (row["ring_id"], row["tube_no"]): row["id"]
        for row in con.execute("SELECT id, ring_id, tube_no FROM layout_tubes")
    }

    for row in read_layout("08-color-code.csv"):
        con.execute(
            """INSERT INTO color_codes (position, fiber_name, tube_pair, color_en, color_ar)
               VALUES (?, ?, ?, ?, ?)""",
            (
                as_int(cell(row, "الرقم")),
                cell(row, "الشعراية"),
                cell(row, "التيوب"),
                cell(row, "اللون_EN"),
                cell(row, "اللون_AR"),
            ),
        )

    fibers = []
    for row in read_layout("04-fibers-cores.csv"):
        ring_id = rings[cell(row, "الرنك")]
        tube_no = as_int(cell(row, "رقم_التيوب"))
        fdt_name = cell(row, "الكابينة_FDT")
        odf_code = cell(row, "ODF")
        olt_code = cell(row, "OLT")
        fibers.append(
            (
                ring_id,
                as_int(cell(row, "Core")),
                tubes[(ring_id, tube_no)],
                tube_no,
                cell(row, "التيوب"),
                cell(row, "لون_التيوب_EN"),
                cell(row, "لون_التيوب_AR"),
                cell(row, "الشعراية"),
                as_int(cell(row, "رقم_الشعراية")),
                cell(row, "لون_الشعراية_EN"),
                cell(row, "لون_الشعراية_AR"),
                fdts.get(fdt_name),
                fdt_name,
                cell(row, "منفذ_FDT"),
                cell(row, "Splitter"),
                odfs.get(odf_code),
                odf_code,
                cell(row, "Cassette"),
                cell(row, "منفذ_ODF"),
                olts.get(olt_code),
                olt_code,
                cell(row, "Board"),
                cell(row, "منفذ_OLT"),
                cell(row, "Patch_Active"),
                cell(row, "Patch_Protection"),
                cell(row, "GPON_A"),
                cell(row, "GPON_P"),
                cell(row, "الحالة"),
            )
        )
    con.executemany(
        """INSERT INTO layout_fibers
           (ring_id, core_no, tube_id, tube_no, tube_name, tube_color_en, tube_color_ar,
            fiber_name, fiber_no, fiber_color_en, fiber_color_ar, fdt_id, fdt_name, fdt_port,
            splitter, odf_id, odf_code, cassette, odf_port, olt_id, olt_code, board, olt_port,
            patch_active, patch_protection, gpon_a, gpon_p, status)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
        fibers,
    )


def migrate(con):
    if "fat_id" not in columns(con, "tickets"):
        con.execute("ALTER TABLE tickets ADD COLUMN fat_id INTEGER")
    add_column(con, "fdts", "source", "TEXT NOT NULL DEFAULT 'local'")
    add_column(con, "fdts", "ring_code", "TEXT DEFAULT ''")
    add_column(con, "fdts", "core_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "fdts", "core_from", "INTEGER")
    add_column(con, "fdts", "core_to", "INTEGER")
    add_column(con, "fdts", "tube_names", "TEXT DEFAULT ''")
    add_column(con, "fdts", "tube_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "fdts", "splitters", "TEXT DEFAULT ''")
    add_column(con, "fdts", "odf_names", "TEXT DEFAULT ''")
    add_column(con, "fdts", "olt_names", "TEXT DEFAULT ''")
    add_column(con, "fdts", "board_names", "TEXT DEFAULT ''")
    add_column(con, "fdts", "live_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "fdts", "dark_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "fdts", "live_pct", "REAL NOT NULL DEFAULT 0")
    add_column(con, "fdts", "feeder_color", "TEXT DEFAULT ''")
    add_column(con, "rings", "feeder_color", "TEXT DEFAULT ''")
    add_column(con, "olts", "board_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "olts", "port_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "olts", "live_count", "INTEGER NOT NULL DEFAULT 0")
    add_column(con, "olts", "dark_count", "INTEGER NOT NULL DEFAULT 0")
    seed_network(con)
    for row in con.execute("SELECT id FROM fdts"):
        ensure_ports(con, row["id"])
    import_layout(con)
    purge_demo(con)
    add_column(con, "tickets", "client_id", "INTEGER")
    import_clients_sample(con)
    import sync_clients
    sync_clients.ensure_sync_schema(con)
    sync_clients.import_legacy_once(con)
    sync_clients.remap_client_network(con)
    sync_clients.clear_stale_sync(con)
    import coverage
    coverage.import_coverage(con)


def init(password_hash):
    con = connect()
    try:
        con.executescript(SCHEMA)
        count = con.execute("SELECT COUNT(*) AS n FROM users").fetchone()["n"]
        if count == 0:
            seed(con, password_hash)
        migrate(con)
        con.commit()
    finally:
        con.close()


def purge_demo(con):
    cleared = con.execute(
        "SELECT value FROM layout_meta WHERE key = 'demo_cleared'"
    ).fetchone()
    if cleared:
        return
    con.execute("DELETE FROM ticket_notes")
    con.execute("DELETE FROM work_items")
    con.execute("DELETE FROM tickets")
    con.execute("DELETE FROM leaves")
    con.execute("DELETE FROM overtime")
    con.execute("DELETE FROM punches")
    con.execute("DELETE FROM shift_assignments")
    con.execute("DELETE FROM shifts")
    local_ids = [
        row["id"]
        for row in con.execute("SELECT id FROM fdts WHERE source != 'layout'")
    ]
    if local_ids:
        marks = ",".join("?" * len(local_ids))
        con.execute(f"DELETE FROM fdt_ports WHERE fdt_id IN ({marks})", local_ids)
    con.execute("DELETE FROM fats")
    con.execute("DELETE FROM fdts WHERE source != 'layout'")
    con.execute("DELETE FROM users WHERE username != 'admin'")
    admin = con.execute(
        "SELECT employee_id FROM users WHERE username = 'admin'"
    ).fetchone()
    if admin:
        con.execute(
            "UPDATE employees SET leader_id = NULL, department_id = NULL WHERE id = ?",
            (admin["employee_id"],),
        )
        con.execute("DELETE FROM employees WHERE id != ?", (admin["employee_id"],))
    con.execute("UPDATE employees SET leader_id = NULL, department_id = NULL")
    con.execute("DELETE FROM departments")
    con.execute(
        "INSERT OR REPLACE INTO layout_meta (key, value) VALUES ('demo_cleared', '1')"
    )


def mysql_text(value):
    if value is None:
        return None
    if hasattr(value, "strftime"):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, str):
        return value.strip()
    return value


def mysql_connect():
    try:
        import mysql.connector
    except ImportError:
        log.warning("mysql.connector is not installed; client sample was not imported")
        return None
    try:
        connection = mysql.connector.connect(**MYSQL_CONFIG)
        cursor = connection.cursor()
        cursor.execute("SET SESSION TRANSACTION READ ONLY")
        cursor.close()
        return connection
    except Exception:
        log.exception("MySQL client sample source is unavailable")
        return None


def import_clients_sample(con):
    if "clients" not in {
        row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    }:
        return
    imported = con.execute(
        "SELECT value FROM layout_meta WHERE key = 'clients_imported'"
    ).fetchone()
    if imported:
        return
    mysql = mysql_connect()
    if mysql is None:
        return
    try:
        cursor = mysql.cursor(dictionary=True)
        rows = []
        seen = set()
        for sql in CLIENT_SAMPLE_QUERIES:
            cursor.execute(sql)
            for row in cursor.fetchall():
                if row["id"] in seen:
                    continue
                seen.add(row["id"])
                rows.append(row)
        cursor.execute("SELECT id, name FROM offices WHERE deleted_at IS NULL ORDER BY id")
        for office in cursor.fetchall():
            con.execute(
                "INSERT OR IGNORE INTO client_offices (id, name) VALUES (?, ?)",
                (office["id"], office["name"]),
            )
        known_offices = {
            row["id"] for row in con.execute("SELECT id FROM client_offices")
        }
        placeholders = ", ".join("?" * len(CLIENT_COLUMNS))
        columns_sql = ", ".join(CLIENT_COLUMNS)
        for row in rows:
            values = []
            for column in CLIENT_COLUMNS:
                value = mysql_text(row.get(column))
                if column == "office_id" and value not in known_offices:
                    value = None
                if column in {"is_trial", "is_pending", "is_suspended", "is_ftth", "is_online"}:
                    value = 1 if value else 0
                values.append(value)
            con.execute(
                f"INSERT OR IGNORE INTO clients ({columns_sql}) VALUES ({placeholders})",
                values,
            )
        con.execute(
            "INSERT OR REPLACE INTO layout_meta (key, value) VALUES ('clients_imported', ?)",
            (str(len(rows)),),
        )
    finally:
        mysql.close()


def seed(con, password_hash):
    con.execute(
        """INSERT INTO employees (name, phone, job, role, department_id, leader_id, pin)
           VALUES ('مدير النظام', '', 'مدير', 'admin', NULL, NULL, '1001')"""
    )
    employee_id = con.execute("SELECT id FROM employees WHERE role = 'admin'").fetchone()["id"]
    con.execute(
        "INSERT INTO users (username, password_hash, employee_id) VALUES ('admin', ?, ?)",
        (password_hash, employee_id),
    )
