# Active Context — FTTHTicket

## Current State

- **Project Phase**: Init complete, awaiting init-05-rules
- **Documentation**: discovery-report, architecture-doc, api-db-doc complete
- **Memory Bank**: 6 essential files created

## Active Development Areas

### 1. Ticket Management System
- Service ticket creation and tracking
- Status workflow: open → assigned → progress → closed
- Role-based visibility (admin/leader/employee)
- Ticket notes and assignments

### 2. Network Infrastructure Management
- Fiber cabinets (FDTs) with port management
- Access terminals (FATs) linked to cabinets
- Optical Line Terminals (OLTs) with board/port tracking
- Fiber rings with core allocation
- Optical Distribution Frames (ODFs)
- Layout-based fiber mapping from CSV

### 3. Employee & Time Management
- Department structure with leadership hierarchy
- Shift scheduling and assignments
- Attendance tracking via punches (in/out)
- Leave requests (annual, sick, emergency, unpaid)
- Overtime tracking and approvals

## Key Patterns

### Request Flow
```
HTTP Request → Flask Router → Auth Check → View → DB → Template → Response
```

### Authentication Flow
```
POST /login → Validate credentials → Create session → g.user loaded → Access granted
```

### Authorization Flow
```
Role check (admin/leader/employee) → Permission scope → Data visibility
```

### Data Import Flow
```
CSV files → csv.DictReader → Parse → Insert/Update → Relationships
```

## Recent Changes

| File | Change |
|------|--------|
| `reports/discovery-q*.md` | Discovery questions completed |
| `reports/discovery-report.md` | Consolidated discovery findings |
| `reports/architecture-doc.md` | Architecture documentation |
| `reports/api-db-doc.md` | API and database documentation |
| `memory-bank/*.md` | 6 essential context files |

## Known Limitations

1. **No External API** - Server-side rendering only
2. **SQLite** - Single-server deployment model
3. **Session Storage** - In-memory, not shared across servers
4. **No Testing** - No test infrastructure detected
5. **No Logging** - No logging configuration
6. **Secret Key** - Hardcoded in source