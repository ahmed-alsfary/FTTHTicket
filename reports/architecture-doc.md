# Architecture Documentation — FTTHTicket

## Overview

FTTHTicket is a Flask-based web application for managing service tickets and FTTH (Fiber to the Home) network infrastructure. The application follows a traditional server-side rendering pattern with no client-side JavaScript framework and no external API.

## Architecture Pattern

### Model-View-Controller (MVC)

**Model Layer** (`db.py`):
- SQLite database with 31 tables, including `clients`, `office_accounts`, `remote_fdts`, `remote_fats`, and `cabinet_agents`
- Schema defined in SCHEMA constant
- Row factory for dictionary-like access
- No ORM abstraction

**View Layer** (`templates/`):
- 32 Jinja2 HTML templates
- `base.html` as master layout
- Feature-specific templates inheriting from base

**Controller Layer** (`app.py`):
- Flask routes as controllers
- 32 route handlers
- Decorator-based authentication and authorization

## Layering and Separation of Concerns

### 1. Application Layer (`app.py`)
```python
# Flask app initialization (line 9)
app = Flask(__name__)
app.secret_key = "ftth-ticket-local-session"

# Route handlers (32 endpoints)
# Authentication decorators (@login_required, @role_required)
# Context processors (inject constants)
```

**Responsibilities**:
- HTTP request handling
- Session management
- Authentication/Authorization
- View logic and redirection
- Flash message handling

### 2. Database Layer (`db.py`)
```python
# Schema definition (lines 9-331)
SCHEMA = """
CREATE TABLE IF NOT EXISTS departments (...)
CREATE TABLE IF NOT EXISTS employees (...)
...
"""
```

**Responsibilities**:
- Database schema definition
- Connection management
- Data migration
- CSV data import
- One-time read-only MySQL copy
- Seed data population

### 3. Template Layer (`templates/`)
- 32 Jinja2 templates
- Base layout inheritance
- Conditional rendering
- Loop iteration for data display

## Modules and Components

### Core Modules

#### Application Module (`app.py`)
**Functions**:
- `current_user()` - Load authenticated user from session
- `login_required(view)` - Authentication decorator
- `role_required(*roles)` - Role-based access decorator
- `can_manage_employee(employee_id)` - Permission check
- `visible_employee_ids(con)` - Get visible employees list
- `next_ticket_code(con)` - Generate ticket codes

**Routes** (32):
- Dashboard, tickets, clients, client sync, departments, employees
- Shifts, schedule, attendance
- Leaves, overtime
- Network planning (fdts, fats, olts, coverage)

**User sync**:
- `sync_clients.py` talks to SAS and CMS using local `office_accounts`
- Automatic sync runs every 60 minutes while Flask is up
- Old MySQL is not used after the one-time copy

#### Database Module (`db.py`)
**Functions**:
- `connect()` - SQLite connection with row factory and foreign keys; journal file bytes restored on close
- `ensure_ports(con, fdt_id)` - Create default ports
- `migrate(con)` - Schema migration
- `import_layout(con)` - CSV data import
- `seed(con, password_hash)` - Initial data seeding
- `purge_demo(con)` - Clean demo data

### Template Modules (`templates/`)
**Categories**:
- Authentication: `login.html`, `base.html`
- Dashboard: `dashboard.html`, `error.html`
- Tickets: `tickets.html`, `ticket_form.html`, `ticket_view.html`
- Network: `fdts.html`, `fats.html`, `olts.html`, `ring.html`, `odf.html`, `coverage.html`
- Management: `departments.html`, `employees.html`
- Time: `shifts.html`, `schedule.html`, `attendance.html`
- Time-off: `leaves.html`, `overtime.html`

## Design Patterns

### 1. Session-Based Authentication
- Flask sessions for user state
- Password hashing with werkzeug
- Role-based access control

### 2. Template Inheritance
- `base.html` as master layout
- Block-based template extension
- Template filters for formatting

### 3. Database Connection Pooling
- Per-request connection via `db.connect()`
- Row factory for dictionary access
- Foreign key enforcement

### 4. Context Processors
- Global constants injected to all templates
- Roles, statuses, priorities, etc.

## Data Flow Patterns

### Request Flow
```
HTTP Request
    ↓
Flask Router
    ↓
Authentication Check (@login_required, @role_required)
    ↓
View Function Execution
    ↓
Database Query (db.connect())
    ↓
Template Rendering (render_template)
    ↓
HTTP Response
```

### Authentication Flow
```
1. Session check (g.user)
2. Redirect to /login if not authenticated
3. POST /login validates credentials
4. Create session["user_id"]
5. Load user in @before_request
6. Access granted based on role
```

### Data Import Flow
```
CSV Files (data/layout/)
    ↓
import_layout()
    ↓
Parse CSV with csv.DictReader
    ↓
Insert/Update database tables
    ↓
Network mapping established
```

## Key Architectural Decisions

### 1. No External API
- All functionality via server-side rendering
- No REST API endpoints
- No client-side JavaScript framework

### 2. Direct SQL Queries
- No ORM abstraction
- Raw SQL queries
- Performance optimization via views

### 3. Session Management
- Flask sessions for state
- Password hashing for security
- Role-based decorators

### 4. CSV-Based Import
- Network layout from CSV files
- No bulk upload interface
- Manual data preparation

### 5. Template-Based Rendering
- Server-side templates
- Minimal JavaScript
- Bootstrap for styling

## Architecture Strengths

1. **Simplicity**: No external dependencies beyond Flask
2. **Performance**: Direct SQL queries, no ORM overhead
3. **Maintainability**: Clear separation of concerns
4. **Security**: Session-based auth, password hashing
5. **Flexibility**: Easy to extend routes and templates

## Architecture Considerations

1. **No API Layer**: Cannot be consumed by mobile/app clients
2. **Limited State**: Server-side only, no client-side state
3. **Session Management**: Not shared across servers
4. **Security**: Secret key hardcoded in source
5. **No Testing**: No test infrastructure detected
6. **No Logging**: No logging configuration detected
7. **Database**: SQLite file-based, single-server only

## Scalability Considerations

1. **Database**: SQLite file-based, single-server only
2. **Sessions**: In-memory, not shared across servers
3. **Templates**: Server-rendered, no CDN
4. **Static Assets**: No asset pipeline detected
5. **Caching**: No caching strategy detected

## Future Refactoring Areas

1. **API Layer**: Extract REST endpoints
2. **Frontend**: Modern JavaScript framework
3. **Database**: PostgreSQL/MySQL for scale
4. **Authentication**: OAuth2/JWT for API clients
5. **Caching**: Redis for session/cache
6. **Logging**: Structured logging
7. **Testing**: Add test suite