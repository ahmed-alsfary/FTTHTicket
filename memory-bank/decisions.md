# Architectural Decisions — FTTHTicket

## Decisions Made

### 1. No External API
**Decision**: All functionality via server-side rendering only
**Rationale**: Simplicity, no external dependencies beyond Flask
**Impact**: Cannot be consumed by mobile/app clients

### 2. Direct SQL Queries
**Decision**: No ORM abstraction, raw SQL queries
**Rationale**: Performance optimization, no ORM overhead
**Impact**: More control over queries, no database portability

### 3. Session Management
**Decision**: Flask sessions for state, password hashing with werkzeug
**Rationale**: Built-in Flask features, security best practices
**Impact**: In-memory sessions, not shared across servers

### 4. CSV-Based Import
**Decision**: Network layout from CSV files, no bulk upload interface
**Rationale**: Manual data preparation, simplicity
**Impact**: Requires CSV file preparation for data import

### 5. Template-Based Rendering
**Decision**: Server-side templates, minimal JavaScript, Bootstrap for styling
**Rationale**: Server-side rendering only, no client-side state
**Impact**: No frontend framework, Bootstrap for CSS

### 6. Local Clients Copy
**Decision**: Store subscribers in SQLite `clients` after a one-time read-only copy from old MySQL
**Rationale**: Keep the old Laravel project and its database unchanged
**Impact**: Runtime uses the local copy only; `is_ftth=1` means وطني and `is_ftth=0` means ريسيلر; UI labels are المستخدمين / المستخدم

### 7. One-Time Legacy Copy
**Decision**: Use old MySQL only once to copy structure and sample data
**Rationale**: Runtime must not depend on the old project or its database
**Impact**: Office accounts are managed locally; user sync talks to SAS/CMS directly

### 9. Agent Cabinet Coverage
**Decision**: Store ring feeder color and agent FAT ownership from the Enkas coverage sheet
**Rationale**: Cabinets are often shared, and the office/user link depends on FDT and FAT
**Impact**: `/coverage` shows ring → cabinet → agent; Bnook numbering stays separate from Sha3b; unnumbered `FDT FAT` applies only to leftover cabinets in that Excel row

### 8. Automatic User Sync
**Decision**: Fetch users automatically while Flask is running
**Rationale**: New and updated subscribers should appear without a manual sync click
**Impact**: Background sync every 60 minutes; cron can call `python3 sync_clients.py`

## Technical Decisions

### Database
- SQLite for simplicity
- Foreign key enforcement enabled
- Row factory for dictionary access
- WAL journal mode so writes do not create and delete `data/ftth.db-journal`
- SQLite sidecar files (`*-journal`, `*-wal`, `*-shm`) stay out of Git
- Per-request connection via `db.connect()`

### Authentication
- Session-based with Flask sessions
- Password hashing via werkzeug
- Role-based decorators: `@login_required`, `@role_required()`

### Error Handling
- 404 for missing resources
- 403 for unauthorized access
- Flash messages for user feedback

## Future Considerations

1. **API Layer**: Extract REST endpoints
2. **Frontend**: Modern JavaScript framework
3. **Database**: PostgreSQL/MySQL for scale
4. **Authentication**: OAuth2/JWT for API clients
5. **Caching**: Redis for session/cache
6. **Logging**: Structured logging
7. **Testing**: Add test suite