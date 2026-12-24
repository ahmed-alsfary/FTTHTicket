# Authentication Rules — FTTHTicket

## Session Management

### Storage
```python
session["user_id"] = user_id
```

### Loading User
```python
@app.before_request
def load_user():
    g.user = current_user()
```

### Decorators
```python
@login_required  # Requires authenticated user
@role_required(*roles)  # Requires specific role(s)
```

## Role Hierarchy

| Role | Code | Access |
|------|------|--------|
| Admin | `admin` | Full access to all data |
| Leader | `leader` | Access to team members and their data |
| Employee | `employee` | Access to own data only |

## Authorization Pattern

```python
def can_manage_employee(employee_id):
    if g.user["role"] == "admin":
        return True
    if g.user["role"] == "leader":
        # Check if employee is in leader's team
        return row is not None
    return employee_id == g.user["employee_id"]
```

## Password Security

```python
# Hash
generate_password_hash(password)

# Verify
check_password_hash(password_hash, password)
```

## Logout

```python
@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))
```