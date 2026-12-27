# Database Rules — FTTHTicket

## Connection Configuration

```python
DB_PATH = Path(__file__).resolve().parent / "data" / "ftth.db"
```

### Settings
- SQLite with row factory for dictionary access
- Foreign keys enforced (`PRAGMA foreign_keys = ON`)
- WAL journal mode (`PRAGMA journal_mode = WAL`); SQLite sidecar files stay out of Git
- Auto-creates data directory if missing

## Schema

**31 tables** organized into:

| Category | Tables |
|----------|--------|
| Core | users, employees, departments, shifts, shift_assignments |
| Clients | clients, client_offices, office_accounts, remote_fdts, remote_fats |
| Tickets | tickets, ticket_notes, work_items |
| Time | punches, leaves, overtime |
| Network | fdts, fats, olts, rings, odfs, cabinet_agents, layout_fibers, layout_tubes, ring_cables, cable_tubes, cable_fibers |

`clients.is_ftth`: `1` = وطني, `0` = ريسيلر. Display name for these records is المستخدمين / المستخدم.

CMS FDT/FAT ids are stored in `remote_fdts` / `remote_fats` and must not be treated as local primary keys. Name matching treats `fdt38`, `fdt-38`, and `FDT 38` as the same cabinet, while a suffix such as `FDT5-Bnook` stays distinct from `FDT 05`.

Agent coverage is imported from `data/coverage/cabinets.json` into `cabinet_agents`. If the Excel sheet is newer and `openpyxl` is available, the JSON is rebuilt first. Ring feeder colors are رنك 1 أصفر, رنك 2 بنفسجي, رنك 3 أحمر. Bnook cabinets use codes such as `FDT 01 Bnook` and stay separate from Sha3b cabinets with the same number. The Excel `المنطقة` column decides Sha3b vs Bnook. Unnumbered `FDT FAT` applies only to leftover cabinets in that row.

Old MySQL is used only for a one-time copy. After `layout_meta.legacy_imported` is set, runtime sync reads local `office_accounts` only.

## Connection Pattern

```python
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con
```

WAL mode writes through `data/ftth.db-wal` and `data/ftth.db-shm`. Those files, plus `data/ftth.db-journal`, are runtime SQLite files and are gitignored.

## Migration Helpers

- `migrate(con)` - Schema migration
- `import_layout(con)` - CSV data import
- `seed(con, password_hash)` - Initial data seeding
- `purge_demo(con)` - Clean demo data

## Data Import

1. Read CSV files from `data/layout/`
2. Parse with `csv.DictReader`
3. Insert/update database tables
4. Establish relationships between entities

## Queries

- Use `?` placeholders for parameters
- No string concatenation in SQL
- Row factory for dictionary access