# Database Rules — FTTHTicket

## Connection Configuration

```python
DB_PATH = Path(__file__).resolve().parent / "data" / "ftth.db"
```

### Settings
- SQLite with row factory for dictionary access
- Foreign keys enforced (`PRAGMA foreign_keys = ON`)
- Auto-creates data directory if missing

## Schema

**25+ tables** organized into:

| Category | Tables |
|----------|--------|
| Core | users, employees, departments, shifts, shift_assignments |
| Tickets | tickets, ticket_notes, work_items |
| Time | punches, leaves, overtime |
| Network | fdts, fats, olts, rings, odfs, layout_fibers, layout_tubes, ring_cables, cable_tubes, cable_fibers |

## Connection Pattern

```python
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con
```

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