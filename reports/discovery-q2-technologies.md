# Q2 — Detect Technologies

## Configuration Files Inspected

- `requirements.txt` - Python dependencies
- `app.py` - Main application file
- `db.py` - Database module

## Technologies Identified

### Primary Stack
- **Language**: Python
- **Framework**: Flask (>=3.0)
- **Database**: SQLite (via `sqlite3` module)
- **Template Engine**: Jinja2 (Flask built-in)

### Key Dependencies
```
flask>=3.0
```

### Runtime Environment
- Python virtual environment: `.venv`
- Application entry point: `app.py`
- Database path: `data/ftth.db`
- Development server: Port 5055 (inferred from README)

### Infrastructure
- File-based SQLite database
- CSV-based data import for network layout
- Session-based authentication with Flask

### Build/Deployment
- No build tools detected (no package.json, Cargo.toml, etc.)
- Simple Python virtual environment approach
- No Docker or containerization configuration