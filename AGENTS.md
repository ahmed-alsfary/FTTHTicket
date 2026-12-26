# AGENTS.md — FTTHTicket

## Project Overview

FTTHTicket is a web-based ticketing and network management system for an FTTH (Fiber to the Home) fiber optic company. It manages:

- **Service tickets** (installation, maintenance, fiber breaks, ONU issues)
- **Service users** (`clients`: وطني when `is_ftth=1`, ريسيلر when `is_ftth=0`)
- **Network infrastructure** (OLTs, rings, ODFs, FDTs, FATs)
- **Agent coverage** (ring feeder color, cabinet ownership, FAT ranges)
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
- **Model**: SQLite database (db.py) - 31 tables
- **View**: Jinja2 templates (templates/) - 32 files
- **Controller**: Flask routes (app.py) - 32 endpoints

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
5. **Old MySQL** - Read once to copy structure and sample data, then unused
6. **User sync** - SAS/CMS accounts live in local SQLite; automatic sync runs while Flask is up

## Project Folders

| Folder | Role | Purpose |
|--------|------|---------|
| `.clinerules/` | Rules | Coding standards and domain conventions |
| `memory-bank/` | Memory | Project context, decisions, and progress |
| `reports/` | Discovery | Discovery findings and architecture documentation |

When code or project structure changes, update the matching files in these folders so they stay aligned with the current system:

- **Rules** (`.clinerules/`): update the affected convention files
- **Memory** (`memory-bank/`): update context, patterns, decisions, and progress
- **Discovery** (`reports/`): update discovery, architecture, and API/database documentation
- **AGENTS.md**: update folder listings, architecture facts, and references

## Rules (`.clinerules/`)

- `.clinerules/flask.md` - Flask framework conventions
- `.clinerules/database.md` - SQLite/DB patterns
- `.clinerules/templates.md` - Jinja2 template rules
- `.clinerules/auth.md` - Authentication rules
- `.clinerules/ticketing.md` - Ticket management
- `.clinerules/network.md` - Network infrastructure

## Memory (`memory-bank/`)

- `memory-bank/projectbrief.md` - Project overview
- `memory-bank/techContext.md` - Technology stack
- `memory-bank/activeContext.md` - Current state
- `memory-bank/systemPatterns.md` - Architecture patterns
- `memory-bank/decisions.md` - Key decisions
- `memory-bank/progress.md` - Init and documentation progress

## Discovery (`reports/`)

- `reports/discovery-q1-instructions.md` - Instructions audit
- `reports/discovery-q2-technologies.md` - Tech stack analysis
- `reports/discovery-q3-structure.md` - Project structure
- `reports/discovery-q4-application.md` - Application overview
- `reports/discovery-q5-documentation.md` - Documentation audit
- `reports/discovery-report.md` - Consolidated discovery findings
- `reports/architecture-doc.md` - Architecture documentation
- `reports/api-db-doc.md` - API and database documentation
- `reports/rules-q1-audit.md` - Rules audit
- `reports/rules-structure.md` - Rule structure design
- `reports/rules-q7-completion.md` - Rules completion summary

## Status

**Init stages**: Complete (init-01 through init-04)
**Next**: init-05-rules (coding standards and conventions)