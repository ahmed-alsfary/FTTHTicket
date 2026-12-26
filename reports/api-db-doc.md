# API & Database Documentation — FTTHTicket

## Overview

FTTHTicket is a Flask-based web application with **no external API**. All functionality is delivered via server-side rendering using Jinja2 templates. The application uses SQLite for data storage with direct SQL queries (no ORM).

---

## API Overview

### API Style
- **Type**: Server-side rendering (SSR) only
- **External API**: None
- **Authentication**: Session-based with Flask sessions
- **Password Security**: werkzeug password hashing

### Authentication Mechanism

**Session Management**:
- Flask sessions store `user_id`
- `@before_request` loads user into `g.user` before each request
- Session cleared on logout via `/logout` POST endpoint

**Password Security**:
- Password hashing using `werkzeug.security.check_password_hash`
- Passwords stored in `users` table as `password_hash`

**Role-Based Access Control**:
```python
# Decorators
@login_required  # Requires authenticated user
@role_required(*roles)  # Requires specific role(s)
```

**Role Hierarchy**:
- `admin` - Full access to all employees and data
- `leader` - Access to team members and their data
- `employee` - Access to their own data only

### Endpoints Summary

| Route | Method | Access | Description |
|-------|--------|--------|-------------|
| `/` | GET | Authenticated | Dashboard overview |
| `/login` | GET/POST | Public | Login page |
| `/logout` | POST | Authenticated | Logout |
| `/tickets` | GET | Authenticated | Ticket list |
| `/tickets/new` | GET/POST | Authenticated | Create ticket with searchable client select |
| `/tickets/<id>` | GET/POST | Authenticated | View/update ticket and convert it to work schedule |
| `/clients` | GET | Authenticated | Service users list (المستخدمين) |
| `/clients/new` | GET/POST | admin/leader | Create service user |
| `/clients/<id>` | GET/POST | Authenticated | View/update/hide service user |
| `/clients/sync` | GET/POST | admin | Manage local SAS/CMS accounts and sync users automatically or manually |
| `/departments` | GET/POST | Authenticated | Manage departments |
| `/employees` | GET/POST | Authenticated | Manage employees |
| `/shifts` | GET/POST | Authenticated | Shift management |
| `/schedule` | GET/POST | Authenticated | Schedule shifts |
| `/schedule/<id>` | POST | Authenticated | Update schedule item |
| `/attendance` | GET/POST | Authenticated | Attendance punches |
| `/leaves` | GET/POST | Authenticated | Leave requests |
| `/leaves/<id>` | POST | Authenticated | Approve/reject leave |
| `/overtime` | GET/POST | Authenticated | Overtime requests |
| `/overtime/<id>` | POST | Authenticated | Approve/reject overtime |
| `/network` | GET | Authenticated | Network overview |
| `/fdt` | GET/POST | Authenticated | FDT cabinet management |
| `/fat` | GET/POST | Authenticated | FAT pole management |
| `/olt` | GET/POST | Authenticated | OLT management |
| `/olt/<id>` | GET | Authenticated | OLT details |
| `/rings` | GET | Authenticated | Ring list |
| `/rings/<id>` | GET | Authenticated | Ring details |
| `/odf` | GET | Authenticated | ODF list |
| `/odf/<id>` | GET | Authenticated | ODF details |
| `/fdt/<id>` | GET/POST | Authenticated | FDT cabinet details |
| `/coverage` | GET | Authenticated | Ring, feeder color, cabinet, and agent coverage |

---

## Database Schema

### Connection Configuration
```python
DB_PATH = Path(__file__).resolve().parent / "data" / "ftth.db"
```

**Connection Settings**:
- SQLite with row factory for dictionary access
- Foreign keys enforced (`PRAGMA foreign_keys = ON`)
- After migrate/commit and connection close, original `data/ftth.db-journal` bytes are restored
- Auto-creates data directory if missing

### Schema Overview

**Total Tables**: 31 tables

#### Core Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `departments` | Department info | id, name, code |
| `employees` | Employee info | id, name, role, department_id, leader_id |
| `users` | Auth users | id, username, password_hash, employee_id |
| `clients` | Service users (المستخدمين) | id, name, phone, username, is_ftth, office_id |
| `client_offices` | Subscriber offices | id, name |
| `office_accounts` | Local SAS reseller and CMS office login accounts | id, type_sas, link, username, office_id |
| `remote_fdts` | CMS FDT id mapping | source, remote_id, local_id |
| `remote_fats` | CMS FAT id mapping | source, remote_id, local_id |
| `shifts` | Shift schedules | id, name, start_time, end_time |
| `shift_assignments` | Employee shift assignments | employee_id, shift_id, work_date |

#### Ticket System Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `tickets` | Service tickets | id, code, customer, client_id, status, priority, department_id, leader_id, assignee_id |
| `ticket_notes` | Ticket notes | id, ticket_id, employee_id, note, created_at |
| `work_items` | Work assignments | id, ticket_id, employee_id, work_date, status |

#### Time Management Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `punches` | Time punches | id, employee_id, punched_at, direction, source |
| `leaves` | Leave requests | id, employee_id, kind, date_from, date_to, status |
| `overtime` | Overtime requests | id, employee_id, work_date, hours, status |

#### Network Infrastructure Tables

| Table | Description | Key Fields |
|-------|-------------|------------|
| `fdts` | Fiber cabinets | id, code, name, area, ring_code, feeder_color, core_count, tube_count |
| `fats` | Fiber access terminals | id, code, name, area, fdt_id |
| `cabinet_agents` | Agent ownership of cabinets and FAT ranges | id, fdt_id, office_id, agent_name, sas_user, fat_numbers |
| `fdt_ports` | Cabinet port assignments | id, fdt_id, lane, port_no, status |
| `olts` | Optical line terminals | id, code, name, board_count, port_count |
| `olt_boards` | OLT board configurations | id, olt_id, code, port_count |
| `rings` | Fiber rings | id, code, feeder_color, core_count, tube_count |
| `odfs` | Optical distribution frames | id, code, core_count |
| `layout_tubes` | Layout tube info | id, ring_id, tube_no, fiber_count |
| `layout_fibers` | Fiber connections | id, ring_id, core_no, tube_id, fdt_id, olt_id |
| `ring_cables` | Cable connections | id, olt_id, code, fiber_count |
| `cable_tubes` | Cable tube assignments | id, cable_id, tube_no |
| `cable_fibers` | Fiber in cable | id, tube_id, fiber_no |
| `color_codes` | Fiber color codes | position, fiber_name, color_en, color_ar |
| `layout_meta` | Layout metadata | key, value |

Runtime data lives in SQLite. Old MySQL is used only once to copy structure and sample data (`layout_meta.legacy_imported` and `clients_imported`). After that, user sync reads local `office_accounts` and talks to SAS/CMS directly. Automatic sync runs every 60 minutes while Flask is up.