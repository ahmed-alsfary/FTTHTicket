# Project Brief — FTTHTicket

## Purpose

FTTHTicket is a web-based ticketing and network management system for an FTTH (Fiber to the Home) fiber optic company. It manages:

- **Service tickets** (installation, maintenance, fiber breaks, ONU issues)
- **Service users** (`clients`; display name المستخدمين)
- **Network infrastructure** (OLTs, rings, ODFs, FDTs, FATs)
- **Employee management** and attendance
- **Shift scheduling** and work assignments
- **Leave and overtime** requests
- **Network core allocation** and fiber mapping

## Key Features

| Feature | Description |
|---------|-------------|
| Ticket Management | Create, track, and resolve service tickets |
| Service Users | List, view, and edit subscribers; `is_ftth=1` is وطني, `is_ftth=0` is ريسيلر |
| Network Planning | Manage fiber cabinets, poles, OLTs, rings, ODFs |
| Employee Management | Manage departments, employees, shifts |
| Attendance | Track time punches and attendance |
| Leave System | Manage leave requests and approvals |
| Overtime | Track and approve overtime requests |
| Fiber Mapping | Core allocation and fiber connections |

## Status

**Stage**: Init phase complete (init-01 through init-04)
**Next**: init-05-rules (coding standards and conventions)

## Domain Model

- **Admins** have full access to all data
- **Leaders** can manage their team members
- **Employees** can only see their own data
- **Tickets** have status workflow: open → assigned → progress → closed
- **Network** uses 288 cores per ring cable, 12 fibers per tube