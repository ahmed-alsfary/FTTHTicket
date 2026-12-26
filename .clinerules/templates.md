# Template Rules — FTTHTicket

## Template Structure

### Base Layout
- `base.html` as master layout
- Block-based template extension
- Template filters for formatting

```jinja2
{# base.html #}
{% block content %}{% endblock %}

{# child.html #}
{% extends "base.html" %}
{% block content %}{% endblock %}
```

### Template Categories
- Authentication: login.html, base.html
- Dashboard: dashboard.html, error.html
- Tickets: tickets.html, ticket_form.html, ticket_view.html
- Clients: clients.html, client_form.html, client_view.html, clients_sync.html (UI labels: المستخدمين / المستخدم)
- Offices and sync accounts share `/clients/sync` (`clients_sync.html`) as two tabs: offices, and SAS/CMS sync accounts. `?edit=` opens the accounts tab; `?edit_office=` opens the offices tab
- Network: fdts.html, fats.html, olts.html, ring.html, odf.html, coverage.html
- Coverage page uses `.page-head`, colored `.coverage-stat` cards, feeder `.swatch` colors, and agent `.pill` names grouped by ring, extra red cabinets, and Bnook
- Management: departments.html, employees.html
- Time: shifts.html, schedule.html, attendance.html
- Time-off: leaves.html, overtime.html

## Context Data

Templates receive context from:
1. Context processor (ROLES, KINDS, STATUSES, etc.)
2. View functions (data from database queries)

## Rendering

```python
render_template("template.html", **context)
```

- Server-side rendering only
- No client-side JavaScript framework
- Small page scripts are allowed for UI helpers such as the searchable client select on ticket create, which also fills name, phone, and matching FDT/FAT
- Bootstrap for styling