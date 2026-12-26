# Active Context — FTTHTicket

## Current State

- **Project Phase**: Application in use; service users (`clients`) added locally
- **Documentation**: discovery-report, architecture-doc, api-db-doc complete
- **Memory Bank**: 6 essential files created
- **Display labels**: subscribers are shown as المستخدمين / المستخدم
- **`clients.is_ftth`**: `1` = وطني, `0` = ريسيلر

## Active Development Areas

### 1. Ticket Management System
- Service ticket creation and tracking
- Status workflow: open → assigned → progress → closed
- Role-based visibility (admin/leader/employee)
- Ticket notes and assignments
- Optional `tickets.client_id` link to a service user
- Ticket create uses a searchable client select
- Admin/leader can convert a ticket into a work schedule item

### 1b. Service Users
- Local SQLite `clients`, `client_offices`, and `office_accounts` are the runtime source
- Old MySQL is used only once to copy structure and sample data, then the app does not depend on it
- UI wording: المستخدمين / المستخدم
- `is_ftth=1` displays وطني; `is_ftth=0` displays ريسيلر
- Sync: SAS reseller `https://ftth.jt.iq/admin/api/index.php/api/` adds/updates users and status; CMS office accounts `https://cms.jt.iq/api/` assign office and FDT/FAT with flexible names such as `fdt38` / `fdt-38` / `fdt 38`
- Automatic sync runs every 60 minutes while Flask is up; `python3 sync_clients.py` can also be used from cron
- Admin page `/clients/sync` shows offices and SAS/CMS sync accounts as separate tabs. Editing a sync account opens the accounts tab only
- CMS remote ids map through `remote_fdts` / `remote_fats`; imported old MySQL FDT/FAT ids are remapped by name, and missing cabinets/poles are created

### 2. Network Infrastructure Management
- Fiber cabinets (FDTs) with port management
- Access terminals (FATs) linked to cabinets
- Optical Line Terminals (OLTs) with board/port tracking
- Fiber rings with core allocation
- Optical Distribution Frames (ODFs)
- Layout-based fiber mapping from CSV
- Agent coverage from `data/coverage`: ring → cabinet → agent, with FAT ranges
- Ring feeder colors: ring 1 أصفر, ring 2 بنفسجي, ring 3 أحمر
- Coverage page `/coverage` uses the same page-head, stats, cards, swatches, and pills as the other pages: colored ring cards jump to each section, cabinets stay grouped by ring/Bnook/extra red, and agent names appear as pills
- Coverage area follows the Excel area column; unnumbered `FDT FAT` belongs to leftover cabinets in that row, and is skipped when every default cabinet already has a numbered block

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
| `templates/ticket_form.html` | Searchable client select on ticket create |
| `templates/ticket_view.html` | Convert ticket to work schedule |
| `app.py` | Ticket convert action creates a linked `work_items` row |
| `static/search-select.js` | Filter clients by name, phone, or username and fill FDT/FAT |
| `sync_clients.py` | Local SAS/CMS accounts, one-time legacy copy, automatic user sync |
| `db.py` | Local `clients` / `office_accounts`; old MySQL used only once |
| `app.py` | Client list/detail/create/edit, local account management, auto sync on startup |
| `templates/clients.html` and related | Display labels المستخدمين / المستخدم; type وطني or ريسيلر |
| `templates/clients_sync.html` | Offices and user-sync accounts as separate tabs; account edit opens the accounts tab |
| `coverage.py` | Import ring/cabinet/agent coverage and FAT ranges from the Enkas sheet |
| `templates/coverage.html` | Coverage page for rings, colors, cabinets, and agents |
| `db.py` | `cabinet_agents` plus feeder colors on rings and FDTs |
| `db.py` | Original `data/ftth.db-journal` bytes restored after migrate and connection close |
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