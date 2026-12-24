# Q3 — Inspect Project Structure

## Directory Structure

```
FTTHTicket/
├── app.py              # Main Flask application (1286 lines)
├── db.py               # Database module (786 lines)
├── requirements.txt    # Python dependencies
├── .gitignore          # Git ignore rules
├── README.md           # Project documentation
├── data/               # Data directory
│   ├── layout/         # Network layout CSV files (9 files)
│   └── ftth.db         # SQLite database (created at runtime)
├── templates/          # Jinja2 HTML templates (28 files)
├── static/             # Static assets
└── .git/               # Git repository
```

## Source Directories

### Main Application
- `app.py` - Flask application with all routes and business logic
- `db.py` - SQLite database connection, schema definition, and data migration

### Data Directory
- `layout/` - CSV files for network layout data:
  - `00-network-summary.csv` - Network summary metadata
  - `01-rings.csv` - Ring cable information
  - `02-tubes.csv` - Tube/cable structure
  - `03-fdts-cabinets.csv` - FDT cabinet definitions
  - `04-fibers-cores.csv` - Fiber/core mapping
  - `05-odfs.csv` - ODF definitions
  - `06-olts.csv` -OLT definitions
  - `07-olt-boards.csv` - OLT board details
  - `08-color-code.csv` - Fiber color codes

## Application Entry Points

### Main Application
- `app.py` (line 9): `app = Flask(__name__)`
- Entry point for Flask application

### Database Entry Points
- `db.py` (line 334): `def connect():` - SQLite connection
- `db.py` (line 705): `def init(password_hash):` - Database initialization

## Major Modules

### Application Module (`app.py`)
- Route handlers for all features (lines 166-1286)
- User authentication decorators (`@login_required`, `@role_required`)
- Role-based access control
- Session management

### Database Module (`db.py`)
- Schema definition (SCHEMA constant, lines 9-331)
- Connection management (`connect()` function)
- Data migration helpers (`migrate()`, `import_layout()`)
- Data seeding (`seed()`, `seed_olts()`)

### Templates Module (`templates/`)
- HTML templates for all views
- Base template (`base.html`) for layout inheritance
- Feature-specific templates (28 files)

## Test & Configuration
- No test directory detected
- Configuration embedded in source files
- No separate config files (config embedded in app.py and db.py)