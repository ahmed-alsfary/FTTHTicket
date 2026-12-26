# System Patterns — FTTHTicket

## Architecture Pattern

### MVC Pattern
- **Model**: SQLite database (db.py)
- **View**: Jinja2 templates (templates/)
- **Controller**: Flask routes (app.py)

### Layering
1. **Application Layer** (app.py)
   - HTTP request handling
   - Session management
   - Authentication/Authorization
   - View logic and redirection

2. **Database Layer** (db.py)
   - Schema definition
   - Connection management
   - Migration helpers
   - CSV data import
   - One-time read-only MySQL copy for `clients` and office accounts
   - Seed data population
   - Runtime user sync uses local `office_accounts` only

3. **Template Layer** (templates/)
   - HTML rendering
   - Inheritance from base.html
   - Conditional rendering
   - Loop iteration for data display

## Design Patterns

### 1. Session-Based Authentication
```python
# Store user_id in session
session["user_id"] = user_id

# Load user before each request
@app.before_request
def load_user():
    g.user = current_user()

# Decorators for access control
@login_required
@role_required(*roles)
```

### 2. Template Inheritance
```jinja2
{# base.html #}
{% block content %}{% endblock %}

{# child.html #}
{% extends "base.html" %}
{% block content %}{% endblock %}
```

### 3. Context Processors
```python
@app.context_processor
def inject():
    return {"roles": ROLES, "kinds": KINDS, ...}
```

### 4. Parameterized SQL Queries
- All queries use `?` placeholders
- No direct string concatenation in SQL

## Data Flow Patterns

### Request Flow
```
1. User makes HTTP request
2. Flask router matches route
3. @before_request loads g.user from session
4. @login_required checks authentication
5. View function executes
6. Database query via db.connect()
7. Template renders with data
8. Returns HTML response
```

### Authentication Flow
```
1. POST /login with username/password
2. Query users table for username
3. Check password_hash with werkzeug
4. Create session["user_id"]
5. @before_request loads user on next request
6. g.user available in all views
```

### Data Import Flow (CSV)
```
1. Read CSV files from data/layout/
2. Parse with csv.DictReader
3. Insert/update database tables
4. Establish relationships between entities
```

### User Sync Flow
```
1. One-time copy of office accounts and sample clients into SQLite
2. Runtime reads local office_accounts only
3. SAS reseller sync adds/updates users and status
4. CMS office sync assigns office and FDT/FAT
5. Automatic sync runs every 60 minutes while Flask is up
```

## Database Connection Pattern

```python
def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    con.execute("PRAGMA journal_mode = WAL")
    return con
```

WAL mode keeps writes in `data/ftth.db-wal` instead of creating and deleting `data/ftth.db-journal`.

## Authorization Pattern

```python
def can_manage_employee(employee_id):
    if g.user["role"] == "admin":
        return True
    if g.user["role"] == "leader":
        # Check if employee is in leader's team
        return row is not None
    return employee_id == g.user["employee_id"]
```