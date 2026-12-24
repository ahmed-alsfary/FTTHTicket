# Q4 — Inspect Application Organization

## Application Architecture

### Design Pattern
- **Flask Application Factory** (with direct instantiation)
- **Model-View-Controller** (MVC) pattern
- Database layer separates data access from business logic

## Layering and Separation of Concerns

### 1. Application Layer (`app.py`)
- **Routing**: Flask routes decorated with `@app.route()`
- **Authentication**: `@login_required` and `@role_required` decorators
- **Session Management**: Flask sessions for user state
- **View Functions**: 20+ route handlers

### 2. Database Layer (`db.py`)
- **Schema Definition**: SQL CREATE TABLE statements
- **Connection Management**: `connect()` function with row factory
- **Migration Helpers**: `migrate()` function for schema updates
- **Data Import**: `import_layout()` for CSV-based data import

### 3. View Layer (`templates/`)
- 28 Jinja2 HTML templates
- `base.html` as base layout template
- Feature-specific templates for each view

## Routing and Navigation

### Main Routes
| Route | Method | Purpose |
|-------|--------|---------|
| `/` | GET | Dashboard |
| `/login` | GET/POST | User authentication |
| `/logout` | POST | Session termination |
| `/tickets` | GET | Ticket listing |
| `/tickets/new` | GET/POST | Create new ticket |
| `/tickets/<id>` | GET/POST | View/edit ticket |
| `/departments` | GET/POST | Department management |
| `/employees` | GET/POST | Employee management |
| `/shifts` | GET/POST | Shift assignments |
| `/schedule` | GET/POST | Work schedule |
| `/attendance` | GET/POST | Attendance recording |
| `/leaves` | GET/POST | Leave requests |
| `/overtime` | GET/POST | Overtime requests |
| `/network` | GET | Network overview |
| `/fdts` | GET/POST | FDT cabinets |
| `/fats` | GET/POST | FAT poles |
| `/olts` | GET/POST | OLT devices |

### Authentication Flow
1. Check for existing session in `g.user`
2. Redirect to `/login` if not authenticated
3. Validate credentials against `users` table
4. Store `user_id` in session
5. Load user data in `@before_request` hook

## State Management

### Session State
- `user_id` - Current authenticated user ID
- Flash messages for user feedback

### Application State
- **Constants**: ROLES, KINDS, PRIORITIES, STATUSES, etc.
- **Database**: SQLite with 25+ tables
- **Template context**: Global context processor injects constants

## API/Service Layer

### No External API
- Internal Flask routes serve all functionality
- No REST API endpoints
- No external service integration

### Database Access Pattern
- Direct SQL queries via `sqlite3`
- Row factory for dictionary-like access
- No ORM abstraction

## Authentication and Authorization

### Authentication
- **Method**: Session-based with Flask sessions
- **Credential Storage**: Password hashes using `werkzeug.security`
- **User Table**: `users` table with username and password_hash

### Authorization
- **Role-based Access Control (RBAC)**:
  - `admin` - Full access
  - `leader` - Team leader access
  - `employee` - Standard user access
- **Decorators**: `@login_required`, `@role_required`
- **Permission Functions**: `can_manage_employee()`, `visible_employee_ids()`

## Application Startup

### Initialization
1. Flask app creation (line 9)
2. Secret key configuration
3. Template auto-reload enabled
4. Context processor injects constants
5. Request hooks: `@before_request` loads user

### Database Initialization
- `db.init(password_hash)` creates schema
- Seeds initial data if empty
- Runs migrations for schema updates