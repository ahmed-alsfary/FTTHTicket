# Flask Rules — FTTHTicket

## Application Structure

### Core Module (app.py)
- Flask app initialization with `app = Flask(__name__)`
- Secret key set for sessions
- Auto-reload templates for development
- Context processor for template constants

```python
app = Flask(__name__)
app.secret_key = "ftth-ticket-local-session"
app.config["TEMPLATES_AUTO_RELOAD"] = True
```

### Routes (20+)
- Dashboard, tickets, clients, offices and client sync, departments, employees
- Shifts, schedule, attendance, leaves, overtime
- Network planning (fdts, fats, olts, rings, odf, coverage)

`create_app()` starts automatic user sync. While Flask is running, SAS/CMS accounts are fetched every 60 minutes from local `office_accounts`.

### Decorators
- `@login_required` - Authentication check
- `@role_required(*roles)` - Role-based access control

## Context Processor

Injects constants to all templates:
```python
@context_processor
def inject():
    return {
        "roles": ROLES,
        "kinds": KINDS,
        "priorities": PRIORITIES,
        "statuses": STATUSES,
        "leave_kinds": LEAVE_KINDS,
        "decisions": DECISIONS,
        "work_statuses": WORK_STATUSES,
        ...
    }
```

## Authentication Flow

1. POST /login validates credentials
2. Create session["user_id"]
3. @before_request loads user into g.user
4. @login_required and @role_required decorators enforce access

```python
@app.before_request
def load_user():
    g.user = current_user()
```

## Session Management

- Store only `user_id` in session
- Use werkzeug for password hashing
- No external dependencies beyond Flask