# Ticketing Rules — FTTHTicket

## Ticket Kinds

| Code | Arabic |
|------|--------|
| `install` | تركيب (Installation) |
| `maintenance` | صيانة (Maintenance) |
| `fiber` | انقطاع فايبر (Fiber Break) |
| `onu` | عطل ONU (ONU Issue) |
| `drop` | دروب (Drop) |
| `move` | نقل خدمة (Service Move) |

## Ticket Statuses

| Code | Arabic |
|------|--------|
| `open` | مفتوح |
| `assigned` | مسند |
| `progress` | قيد التنفيذ |
| `closed` | مغلق |

## Priority Levels

| Code | Arabic |
|------|--------|
| `high` | عالية |
| `normal` | عادية |
| `low` | منخفضة |

## Ticket Creation

1. Generate unique ticket code
2. Set status to `open`
3. Assign to department, leader, or employee
4. Set priority level
5. Optionally link `tickets.client_id` to a service user (`clients`)
6. The client select on ticket create is searchable by name, phone, or username, and fills name, phone, and matching FDT/FAT

## Ticket Flow

```
open → assigned → progress → closed
```

## Work Items

| Status | Arabic |
|--------|--------|
| `open` | مجدول |
| `doing` | جارٍ |
| `done` | منجز |

Admin and leader can convert an open ticket to a work schedule item. Conversion creates a `work_items` row linked to the ticket, assigns the chosen employee, and moves `open`/`assigned` tickets to `progress`.