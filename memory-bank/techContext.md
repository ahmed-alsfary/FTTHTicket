# Technology Context — FTTHTicket

## Stack Overview

| Layer | Technology |
|-------|-----------|
| Language | Python 3.x |
| Framework | Flask >=3.0 |
| Database | SQLite |
| Templates | Jinja2 |
| Styling | Bootstrap |
| Security | werkzeug |

## Dependencies

```txt
flask>=3.0
mysql-connector-python>=8.0  # one-time legacy copy only
pycryptodome>=3.20
```

## Key Modules

### `app.py`
- Flask application with 30+ routes
- Authentication decorators (@login_required, @role_required)
- Context processors for template constants
- Dashboard, tickets, clients, client sync, departments, employees management
- Starts automatic user sync on startup

### `db.py`
- SQLite database schema (30 tables, including `clients`, `office_accounts`, `remote_fdts`, and `remote_fats`)
- Connection management via `db.connect()`
- Migration helpers
- CSV data import for network layout
- One-time read-only MySQL copy, then unused at runtime
- Seeding functions for demo data

### `sync_clients.py`
- SAS reseller and CMS office user sync
- Local office-account storage
- Automatic sync every 60 minutes while Flask is up

## Database Schema

**25+ tables** organized into:

- **Core**: users, employees, departments, shifts
- **Clients**: clients, client_offices, office_accounts, remote_fdts, remote_fats (`is_ftth`: 1 وطني, 0 ريسيلر)
- **Tickets**: tickets, ticket_notes, work_items
- **Time**: punches, leaves, overtime
- **Network**: fdts, fats, olts, rings, odfs, cabinet_agents
- **Layout**: layout_fibers, layout_tubes, ring_cables, cable_tubes, cable_fibers

## Infrastructure

- Database: `data/ftth.db` (SQLite)
- Layout: `data/layout/` (CSV files)
- Coverage: `data/coverage/` (Enkas FDT/FAT sheet and parsed JSON)
- Templates: `templates/` (32 Jinja2 files)
- Static: `static/` (CSS, JS, images)