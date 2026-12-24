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
```

## Key Modules

### `app.py` (1286 lines)
- Flask application with 20+ routes
- Authentication decorators (@login_required, @role_required)
- Context processors for template constants
- Dashboard, tickets, departments, employees management

### `db.py` (786 lines)
- SQLite database schema (25+ tables)
- Connection management via `db.connect()`
- Migration helpers
- CSV data import for network layout
- Seeding functions for demo data

## Database Schema

**25+ tables** organized into:

- **Core**: users, employees, departments, shifts
- **Tickets**: tickets, ticket_notes, work_items
- **Time**: punches, leaves, overtime
- **Network**: fdts, fats, olts, rings, odfs
- **Layout**: layout_fibers, layout_tubes, ring_cables, cable_tubes, cable_fibers

## Infrastructure

- Database: `data/ftth.db` (SQLite)
- Layout: `data/layout/` (CSV files)
- Templates: `templates/` (28 Jinja2 files)
- Static: `static/` (CSS, JS, images)