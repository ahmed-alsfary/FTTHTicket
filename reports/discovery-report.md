# Discovery Report — FTTHTicket Project

## Project Purpose

FTTHTicket is a web-based ticketing and network management system for an FTTH (Fiber to the Home) fiber optic company. The system manages:
- Service tickets (installation, maintenance, fiber breaks, ONU issues, etc.)
- Network infrastructure (OLTs, rings, ODFs, FDTs, FATs)
- Employee management and attendance
- Shift scheduling and work assignments
- Leave and overtime requests
- Network core allocation and fiber mapping

## Languages and Technologies

### Primary Stack
- **Language**: Python 3.x
- **Framework**: Flask >=3.0
- **Database**: SQLite
- **Templates**: Jinja2 (built into Flask)

### Key Dependencies
- `flask>=3.0`

### Infrastructure
- SQLite database at `data/ftth.db`
- CSV-based data import for network layout
- Session-based authentication
- Web server (Flask development server on port 5055)

## Important Dependencies

### Python Modules
- `flask` - Web framework
- `werkzeug.security` - Password hashing
- `sqlite3` - Database
- Standard library: `datetime`, `csv`, `pathlib`

### Database Tables (25+)
- `users` - Authentication
- `employees` - Employee information
- `departments` - Department structure
- `tickets` - Service tickets
- `shifts`, `shift_assignments` - Shift management
- `punches` - Attendance tracking
- `leaves`, `overtime` - Time off requests
- `fdts`, `fats` - Network cabinets and poles
- `olts`, `rings`, `odfs` - Network infrastructure
- `layout_fibers`, `layout_tubes` - Fiber mapping

## Project Structure and Major Modules

### Directory Layout
```
FTTHTicket/
├── app.py              # Main Flask application (1286 lines)
├── db.py               # Database module (786 lines)
├── requirements.txt    # Dependencies
├── data/
│   ├── layout/         # Network layout CSVs (9 files)
│   └── ftth.db         # SQLite database
├── templates/          # Jinja2 templates (28 files)
└── static/             # Static assets
```

### Major Components
1. **Application Layer** (`app.py`):
   - 20+ route handlers
   - Authentication decorators
   - Role-based access control
   - Dashboard and CRUD operations

2. **Database Layer** (`db.py`):
   - Schema definition (25+ tables)
   - Migration helpers
   - Data seeding and import
   - Connection management

3. **Views** (`templates/`):
   - Dashboard, ticket management, network planning
   - Employee, shift, attendance, leave, overtime management
   - 28 feature-specific templates

## Existing Instructions

### Current State
- **README.md** provides basic project overview
- No AGENTS.md or .clinerules found
- No AI agent-specific configuration
- No conflicting instructions detected

### Content Scope
- Basic run instructions
- Login credentials
- Feature list in Arabic
- No detailed architecture or development guidelines

## Documentation Gaps

### Missing Documentation
1. Architecture documentation (no detailed design docs)
2. API documentation (no external API exists)
3. Database schema documentation
4. Deployment instructions
5. Development setup guide
6. Code style guidelines
7. Testing documentation

### Documentation Status
- README is current and accurate
- No outdated documentation
- No conflicting information

## Important Technical Constraints

### Database Constraints
- SQLite database with foreign key enforcement
- No external database dependencies
- CSV-based data import workflow

### Authentication Constraints
- Session-based with Flask sessions
- Password hashing with werkzeug
- Role-based access (admin, leader, employee)

### Network Constraints
- 288 cores per ring cable
- 12 fibers per tube
- 24 FDT ports (main and backup lanes)
- 144 cores per ODF

## Unknowns Requiring Investigation

1. Production deployment configuration
2. Database backup procedures
3. Security considerations (secret key is hardcoded)
4. Error handling and logging strategy
5. Testing approach (no test files detected)
6. Frontend asset compilation workflow
7. Session management in production
8. Database backup/restore procedures

## Verified Facts

| Fact | Source |
|------|--------|
| Flask application with 20+ routes | app.py |
| SQLite database with 25+ tables | db.py SCHEMA |
| 28 HTML templates | templates/ directory |
| CSV-based network layout import | data/layout/ |
| Session-based authentication | app.py lines 82-110 |
| Role-based access control | app.py decorators |
| 3 attendance punch directions | app.py lines 728-744 |
| 6 ticket kinds | app.py lines 14-21 |
| 4 leave types | app.py lines 29-34 |

## Assumptions

- Project uses Flask development server (not specified otherwise)
- No production deployment config detected
- No external API services
- No Docker or containerization
- Single-server deployment model