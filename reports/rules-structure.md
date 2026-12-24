# Rules Structure — FTTHTicket

## Q2 — Design the Rule Structure

### Project Technologies

| Layer | Technology |
|-------|-----------|
| Language | Python 3.x |
| Framework | Flask >=3.0 |
| Database | SQLite |
| Templates | Jinja2 |
| Styling | Bootstrap |
| Security | werkzeug |

### Proposed Rule Structure

#### Central Rule Files

| File | Location | Purpose |
|------|----------|---------|
| `AGENTS.md` | Project root | Central agent instructions |
| `.clinerules` | Project root | Cline-specific rules |

#### Directory Structure

```
FTTHTicket/
├── AGENTS.md           # Central instructions
└── .clinerules/        # Focused rules directory
    ├── flask.md        # Flask framework rules
    ├── database.md     # SQLite/DB rules
    ├── templates.md    # Jinja2 template rules
    ├── auth.md         # Authentication rules
    ├── ticketing.md    # Ticket management rules
    └── network.md      # Network infrastructure rules
```

### Responsibilities Assignment

#### AGENTS.md (Central Instructions)
- Project purpose and essential facts
- Architecture constraints
- Development and verification expectations
- References to specialized rules when useful

#### .clinerules/

| File | Responsibility |
|------|---------------|
| `flask.md` | Flask framework conventions, app structure |
| `database.md` | SQLite schema, connection patterns, migration |
| `templates.md` | Jinja2 template structure, filters, blocks |
| `auth.md` | Session-based auth, decorators, access control |
| `ticketing.md` | Ticket management workflows, status flow |
| `network.md` | Network infrastructure conventions |

### Rule File Organization

**Central**:
- `AGENTS.md` - One file for central instructions
- Minimal duplication across files

**Specialized**:
- `.clinerules/` directory for focused rules
- Each rule file has one clear responsibility
- Avoid global rules duplication

### Key Principles

1. **Centralize**: AGENTS.md for overview, reference specialized rules
2. **Specialize**: Each .clinerules file has specific responsibility
3. **Preserve**: No duplication of global rules
4. **Context**: Rules reference project-specific patterns