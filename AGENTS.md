# AGENTS.md — FTTHTicket

## Project Overview

FTTHTicket is a web-based ticketing and network management system for an FTTH (Fiber to the Home) fiber optic company. It manages:

- **Service tickets** (installation, maintenance, fiber breaks, ONU issues)
- **Network infrastructure** (OLTs, rings, ODFs, FDTs, FATs)
- **Employee management** and attendance
- **Shift scheduling** and work assignments
- **Leave and overtime** requests
- **Network core allocation** and fiber mapping

## Technology Stack

| Layer | Technology |
|-------|-----------|
| Language | Python 3.x |
| Framework | Flask >=3.0 |
| Database | SQLite |
| Templates | Jinja2 |
| Styling | Bootstrap |
| Security | werkzeug |

## Architecture

### MVC Pattern
- **Model**: SQLite database (db.py) - 25+ tables
- **View**: Jinja2 templates (templates/) - 28 files
- **Controller**: Flask routes (app.py) - 20+ endpoints

### Layering
1. **Application Layer** (app.py)
   - HTTP request handling
   - Session management
   - Authentication/Authorization
2. **Database Layer** (db.py)
   - Schema definition
   - Connection management
   - Migration helpers
3. **Template Layer** (templates/)
   - HTML rendering
   - Inheritance from base.html

## Development

### Running the Application
```bash
cd /home/storm/FTTHTicket
.venv/bin/python app.py
```
- Opens on port 5055

### Login Credentials
- `admin` - مدير (Administrator)
- Password: `ftth123`

## Authentication

**Session-based with role hierarchy**:
- `admin` - Full access to all data
- `leader` - Access to team members' data
- `employee` - Access to own data only

## Important Constraints

1. **No external API** - Server-side rendering only
2. **Direct SQL queries** - No ORM abstraction
3. **SQLite database** - Single-server deployment
4. **Session storage** - In-memory, not shared across servers

## Rule Reference

- `.clinerules/flask.md` - Flask framework conventions
- `.clinerules/database.md` - SQLite/DB patterns
- `.clinerules/templates.md` - Jinja2 template rules
- `.clinerules/auth.md` - Authentication rules
- `.clinerules/ticketing.md` - Ticket management
- `.clinerules/network.md` - Network infrastructure

## Status

**Init stages**: Complete (init-01 through init-04)
**Next**: init-05-rules (coding standards and conventions)