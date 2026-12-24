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
- Network: fdts.html, fats.html, olts.html, ring.html, odf.html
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
- Bootstrap for styling