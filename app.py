from datetime import date, datetime
from functools import wraps

import hashlib
from flask import Flask, abort, flash, g, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

import db

app = Flask(__name__)
app.secret_key = "ftth-ticket-local-session"
app.config["TEMPLATES_AUTO_RELOAD"] = True

ROLES = {"admin": "مدير", "leader": "تيم ليدر", "employee": "موظف"}
KINDS = {
    "install": "تركيب",
    "maintenance": "صيانة",
    "fiber": "انقطاع فايبر",
    "onu": "عطل ONU",
    "drop": "دروب",
    "move": "نقل خدمة",
}
PRIORITIES = {"high": "عالية", "normal": "عادية", "low": "منخفضة"}
STATUSES = {
    "open": "مفتوح",
    "assigned": "مسند",
    "progress": "قيد التنفيذ",
    "closed": "مغلق",
}
LEAVE_KINDS = {
    "annual": "سنوية",
    "sick": "مرضية",
    "emergency": "طارئة",
    "unpaid": "بدون راتب",
}
DECISIONS = {"pending": "بانتظار", "approved": "مقبولة", "rejected": "مرفوضة"}
WORK_STATUSES = {"open": "مجدول", "doing": "جارٍ", "done": "منجز"}
PORT_LANES = {"main": "مين", "backup": "باك اب"}
PORT_STATUSES = {"free": "فارغ", "used": "مشغول", "fault": "عطل"}
FIBER_STATUSES = {"LIVE": "Active", "DARK": "Backup"}
FIBER_COLORS = {
    "Blue": "#2563eb",
    "Orange": "#f97316",
    "Green": "#16a34a",
    "Brown": "#92400e",
    "Slate": "#64748b",
    "White": "#f8fafc",
    "Red": "#dc2626",
    "Black": "#111827",
    "Yellow": "#eab308",
    "Violet": "#7c3aed",
    "Rose": "#fb7185",
    "Aqua": "#22d3ee",
}


def now_text():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


def today_text():
    return date.today().isoformat()


@app.context_processor
def inject():
    return {
        "roles": ROLES,
        "kinds": KINDS,
        "priorities": PRIORITIES,
        "statuses": STATUSES,
        "leave_kinds": LEAVE_KINDS,
        "decisions": DECISIONS,
        "work_statuses": WORK_STATUSES,
        "port_lanes": PORT_LANES,
        "port_statuses": PORT_STATUSES,
        "fiber_statuses": FIBER_STATUSES,
        "fiber_colors": FIBER_COLORS,
        "today": today_text(),
    }


def current_user():
    user_id = session.get("user_id")
    if not user_id:
        return None
    con = db.connect()
    row = con.execute(
        """SELECT users.id, users.username, employees.id AS employee_id, employees.name,
                  employees.role, employees.department_id, employees.job
           FROM users JOIN employees ON employees.id = users.employee_id
           WHERE users.id = ? AND employees.active = 1""",
        (user_id,),
    ).fetchone()
    con.close()
    return row


@app.before_request
def load_user():
    g.user = current_user()


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if g.user is None:
            return redirect(url_for("login"))
        return view(*args, **kwargs)

    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("login"))
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)

        return wrapped

    return decorator


def can_manage_employee(employee_id):
    if g.user["role"] == "admin":
        return True
    if g.user["role"] == "leader":
        con = db.connect()
        row = con.execute(
            "SELECT id FROM employees WHERE id = ? AND (leader_id = ? OR id = ?)",
            (employee_id, g.user["employee_id"], g.user["employee_id"]),
        ).fetchone()
        con.close()
        return row is not None
    return employee_id == g.user["employee_id"]


def visible_employee_ids(con):
    if g.user["role"] == "admin":
        return [r["id"] for r in con.execute("SELECT id FROM employees WHERE active = 1")]
    if g.user["role"] == "leader":
        rows = con.execute(
            "SELECT id FROM employees WHERE active = 1 AND (leader_id = ? OR id = ?)",
            (g.user["employee_id"], g.user["employee_id"]),
        )
        return [r["id"] for r in rows]
    return [g.user["employee_id"]]


def next_ticket_code(con):
    year = date.today().year
    row = con.execute(
        "SELECT code FROM tickets WHERE code LIKE ? ORDER BY id DESC LIMIT 1",
        (f"FT-{year}-%",),
    ).fetchone()
    number = 1
    if row:
        number = int(row["code"].split("-")[-1]) + 1
    return f"FT-{year}-{number:04d}"


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""
        con = db.connect()
        row = con.execute(
            "SELECT id, password_hash FROM users WHERE username = ?", (username,)
        ).fetchone()
        con.close()
        if row and hashlib.sha256(password.encode()).hexdigest() == row["password_hash"]:
            session.clear()
            session["user_id"] = row["id"]
            return redirect(url_for("dashboard"))
        flash("اسم المستخدم أو كلمة المرور غير صحيحة", "error")
    return render_template("login.html")


@app.post("/logout")
@login_required
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/")
@login_required
def dashboard():
    con = db.connect()
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    open_tickets = con.execute(
        f"""SELECT COUNT(*) AS n FROM tickets
            WHERE status != 'closed' AND (
                ? = 'admin' OR leader_id = ? OR assignee_id IN ({marks})
            )""",
        (g.user["role"], g.user["employee_id"], *ids),
    ).fetchone()["n"]
    pending_leaves = con.execute(
        f"SELECT COUNT(*) AS n FROM leaves WHERE status = 'pending' AND employee_id IN ({marks})",
        ids,
    ).fetchone()["n"]
    pending_overtime = con.execute(
        f"SELECT COUNT(*) AS n FROM overtime WHERE status = 'pending' AND employee_id IN ({marks})",
        ids,
    ).fetchone()["n"]
    present = con.execute(
        f"""SELECT COUNT(DISTINCT employee_id) AS n FROM punches
            WHERE direction = 'in' AND punched_at LIKE ? AND employee_id IN ({marks})""",
        (today_text() + "%", *ids),
    ).fetchone()["n"]
    scheduled = con.execute(
        f"""SELECT COUNT(*) AS n FROM shift_assignments
            WHERE work_date = ? AND employee_id IN ({marks})""",
        (today_text(), *ids),
    ).fetchone()["n"]
    latest = con.execute(
        f"""SELECT tickets.*, departments.name AS department_name, employees.name AS assignee_name
            FROM tickets
            LEFT JOIN departments ON departments.id = tickets.department_id
            LEFT JOIN employees ON employees.id = tickets.assignee_id
            WHERE ? = 'admin' OR tickets.leader_id = ? OR tickets.assignee_id IN ({marks})
            ORDER BY tickets.id DESC LIMIT 6""",
        (g.user["role"], g.user["employee_id"], *ids),
    ).fetchall()
    works = con.execute(
        f"""SELECT work_items.*, employees.name AS employee_name, shifts.name AS shift_name
            FROM work_items
            LEFT JOIN employees ON employees.id = work_items.employee_id
            LEFT JOIN shifts ON shifts.id = work_items.shift_id
            WHERE work_items.work_date = ? AND (work_items.employee_id IN ({marks}) OR ? = 'admin')
            ORDER BY work_items.id DESC""",
        (today_text(), *ids, g.user["role"]),
    ).fetchall()
    by_dept = con.execute(
        """SELECT departments.name, COUNT(tickets.id) AS n
           FROM departments
           LEFT JOIN tickets ON tickets.department_id = departments.id AND tickets.status != 'closed'
           GROUP BY departments.id
           ORDER BY n DESC"""
    ).fetchall()
    layout = {
        row["key"]: row["value"]
        for row in con.execute("SELECT key, value FROM layout_meta")
    }
    rings = con.execute("SELECT * FROM rings ORDER BY code").fetchall()
    colors = con.execute("SELECT * FROM color_codes ORDER BY position").fetchall()
    olts = con.execute("SELECT * FROM olts ORDER BY code").fetchall()
    odfs = con.execute("SELECT * FROM odfs ORDER BY code").fetchall()
    attention = con.execute(
        """SELECT id, code, ring_code, core_count, live_count, dark_count, live_pct, olt_names
           FROM fdts
           WHERE source = 'layout' AND dark_count > 0
           ORDER BY dark_count DESC, code"""
    ).fetchall()
    cores = sum(row["core_count"] for row in rings)
    live = sum(row["live_count"] for row in rings)
    dark = sum(row["dark_count"] for row in rings)
    network = {
        "cores": cores,
        "live": live,
        "dark": dark,
        "live_pct": round((live / cores) * 100, 1) if cores else 0,
        "rings": len(rings),
        "olts": len(olts),
        "odfs": len(odfs),
        "fdts": con.execute(
            "SELECT COUNT(*) AS n FROM fdts WHERE source = 'layout'"
        ).fetchone()["n"],
    }
    con.close()
    return render_template(
        "dashboard.html",
        open_tickets=open_tickets,
        pending_leaves=pending_leaves,
        pending_overtime=pending_overtime,
        present=present,
        scheduled=scheduled,
        latest=latest,
        works=works,
        by_dept=by_dept,
        layout=layout,
        rings=rings,
        colors=colors,
        olts=olts,
        odfs=odfs,
        attention=attention,
        network=network,
    )


@app.route("/tickets")
@login_required
def tickets():
    status = request.args.get("status") or ""
    kind = request.args.get("kind") or ""
    q = (request.args.get("q") or "").strip()
    con = db.connect()
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    sql = f"""SELECT tickets.*, departments.name AS department_name,
                     leader.name AS leader_name, assignee.name AS assignee_name
              FROM tickets
              LEFT JOIN departments ON departments.id = tickets.department_id
              LEFT JOIN employees leader ON leader.id = tickets.leader_id
              LEFT JOIN employees assignee ON assignee.id = tickets.assignee_id
              WHERE (? = 'admin' OR tickets.leader_id = ? OR tickets.assignee_id IN ({marks})
                     OR tickets.created_by = ?)"""
    args = [g.user["role"], g.user["employee_id"], *ids, g.user["employee_id"]]
    if status:
        sql += " AND tickets.status = ?"
        args.append(status)
    if kind:
        sql += " AND tickets.kind = ?"
        args.append(kind)
    if q:
        sql += " AND (tickets.code LIKE ? OR tickets.customer LIKE ? OR tickets.area LIKE ? OR tickets.fat LIKE ?)"
        like = f"%{q}%"
        args.extend([like, like, like, like])
    sql += " ORDER BY tickets.id DESC"
    rows = con.execute(sql, args).fetchall()
    con.close()
    return render_template("tickets.html", rows=rows, status=status, kind=kind, q=q)


@app.route("/tickets/new", methods=["GET", "POST"])
@login_required
def ticket_new():
    con = db.connect()
    departments = con.execute("SELECT * FROM departments ORDER BY name").fetchall()
    leaders = con.execute(
        "SELECT id, name FROM employees WHERE role IN ('leader', 'admin') AND active = 1 ORDER BY name"
    ).fetchall()
    staff = con.execute(
        "SELECT id, name, department_id FROM employees WHERE active = 1 ORDER BY name"
    ).fetchall()
    fats = con.execute(
        """SELECT fats.id, fats.code, fats.area, fdts.code AS fdt_code
           FROM fats JOIN fdts ON fdts.id = fats.fdt_id
           ORDER BY fats.code"""
    ).fetchall()
    if request.method == "POST":
        form = request.form
        code = next_ticket_code(con)
        status = "assigned" if form.get("assignee_id") else "open"
        fat_id = form.get("fat_id") or None
        fat_code = ""
        area = form.get("area", "").strip()
        if fat_id:
            pole = con.execute("SELECT code, area FROM fats WHERE id = ?", (fat_id,)).fetchone()
            if pole is None:
                abort(400)
            fat_code = pole["code"]
            area = area or pole["area"]
        con.execute(
            """INSERT INTO tickets
               (code, customer, phone, area, fat, fat_id, address, kind, priority, status,
                department_id, leader_id, assignee_id, description, created_by, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                code,
                form.get("customer", "").strip(),
                form.get("phone", "").strip(),
                area,
                fat_code,
                fat_id,
                form.get("address", "").strip(),
                form.get("kind") or "maintenance",
                form.get("priority") or "normal",
                status,
                form.get("department_id") or None,
                form.get("leader_id") or None,
                form.get("assignee_id") or None,
                form.get("description", "").strip(),
                g.user["employee_id"],
                now_text(),
            ),
        )
        con.commit()
        ticket_id = con.execute("SELECT id FROM tickets WHERE code = ?", (code,)).fetchone()["id"]
        con.close()
        flash(f"تم فتح التكت {code}", "ok")
        return redirect(url_for("ticket_view", ticket_id=ticket_id))
    con.close()
    return render_template(
        "ticket_form.html",
        departments=departments,
        leaders=leaders,
        staff=staff,
        fats=fats,
        ticket=None,
    )


def load_ticket(con, ticket_id):
    row = con.execute(
        """SELECT tickets.*, departments.name AS department_name,
                  leader.name AS leader_name, assignee.name AS assignee_name,
                  creator.name AS creator_name,
                  fats.code AS fat_code, fats.name AS fat_name,
                  fdts.id AS fdt_id, fdts.code AS fdt_code, fdts.name AS fdt_name
           FROM tickets
           LEFT JOIN departments ON departments.id = tickets.department_id
           LEFT JOIN employees leader ON leader.id = tickets.leader_id
           LEFT JOIN employees assignee ON assignee.id = tickets.assignee_id
           LEFT JOIN employees creator ON creator.id = tickets.created_by
           LEFT JOIN fats ON fats.id = tickets.fat_id
           LEFT JOIN fdts ON fdts.id = fats.fdt_id
           WHERE tickets.id = ?""",
        (ticket_id,),
    ).fetchone()
    if row is None:
        abort(404)
    allowed = (
        g.user["role"] == "admin"
        or row["leader_id"] == g.user["employee_id"]
        or row["assignee_id"] == g.user["employee_id"]
        or row["created_by"] == g.user["employee_id"]
    )
    if not allowed:
        abort(403)
    return row


@app.route("/tickets/<int:ticket_id>", methods=["GET", "POST"])
@login_required
def ticket_view(ticket_id):
    con = db.connect()
    ticket = load_ticket(con, ticket_id)
    if request.method == "POST":
        action = request.form.get("action")
        if action == "note":
            note = (request.form.get("note") or "").strip()
            if note:
                con.execute(
                    "INSERT INTO ticket_notes (ticket_id, employee_id, note, created_at) VALUES (?, ?, ?, ?)",
                    (ticket_id, g.user["employee_id"], note, now_text()),
                )
                con.commit()
                flash("أضيفت الملاحظة", "ok")
        elif action == "update" and g.user["role"] in ("admin", "leader"):
            status = request.form.get("status") or ticket["status"]
            closed_at = now_text() if status == "closed" else None
            con.execute(
                """UPDATE tickets SET status = ?, assignee_id = ?, leader_id = ?,
                   department_id = ?, priority = ?, closed_at = ? WHERE id = ?""",
                (
                    status,
                    request.form.get("assignee_id") or None,
                    request.form.get("leader_id") or ticket["leader_id"],
                    request.form.get("department_id") or ticket["department_id"],
                    request.form.get("priority") or ticket["priority"],
                    closed_at,
                    ticket_id,
                ),
            )
            con.commit()
            flash("تم تحديث التكت", "ok")
        elif action == "take" and ticket["assignee_id"] in (None, g.user["employee_id"]):
            con.execute(
                "UPDATE tickets SET assignee_id = ?, status = 'progress' WHERE id = ?",
                (g.user["employee_id"], ticket_id),
            )
            con.commit()
            flash("أصبح التكت قيد التنفيذ", "ok")
        return redirect(url_for("ticket_view", ticket_id=ticket_id))
    notes = con.execute(
        """SELECT ticket_notes.*, employees.name AS employee_name
           FROM ticket_notes LEFT JOIN employees ON employees.id = ticket_notes.employee_id
           WHERE ticket_id = ? ORDER BY ticket_notes.id DESC""",
        (ticket_id,),
    ).fetchall()
    departments = con.execute("SELECT * FROM departments ORDER BY name").fetchall()
    leaders = con.execute(
        "SELECT id, name FROM employees WHERE role IN ('leader', 'admin') AND active = 1 ORDER BY name"
    ).fetchall()
    staff = con.execute("SELECT id, name FROM employees WHERE active = 1 ORDER BY name").fetchall()
    con.close()
    return render_template(
        "ticket_view.html",
        ticket=ticket,
        notes=notes,
        departments=departments,
        leaders=leaders,
        staff=staff,
    )


@app.route("/departments", methods=["GET", "POST"])
@login_required
def departments():
    con = db.connect()
    if request.method == "POST":
        if g.user["role"] != "admin":
            abort(403)
        name = (request.form.get("name") or "").strip()
        code = (request.form.get("code") or "").strip().upper()
        if name and code:
            con.execute(
                "INSERT INTO departments (name, code, note) VALUES (?, ?, ?)",
                (name, code, (request.form.get("note") or "").strip()),
            )
            con.commit()
            flash("أضيف القسم", "ok")
        return redirect(url_for("departments"))
    rows = con.execute(
        """SELECT departments.*, COUNT(employees.id) AS staff_count
           FROM departments
           LEFT JOIN employees ON employees.department_id = departments.id AND employees.active = 1
           GROUP BY departments.id ORDER BY departments.name"""
    ).fetchall()
    con.close()
    return render_template("departments.html", rows=rows)


@app.route("/employees", methods=["GET", "POST"])
@login_required
def employees():
    con = db.connect()
    if request.method == "POST":
        if g.user["role"] != "admin":
            abort(403)
        form = request.form
        con.execute(
            """INSERT INTO employees (name, phone, job, role, department_id, leader_id, pin)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (
                form.get("name", "").strip(),
                form.get("phone", "").strip(),
                form.get("job", "").strip(),
                form.get("role") or "employee",
                form.get("department_id") or None,
                form.get("leader_id") or None,
                form.get("pin", "").strip(),
            ),
        )
        employee_id = con.execute("SELECT last_insert_rowid() AS id").fetchone()["id"]
        username = (form.get("username") or "").strip()
        password = form.get("password") or ""
        if username and password:
            con.execute(
                "INSERT INTO users (username, password_hash, employee_id) VALUES (?, ?, ?)",
                (username, generate_password_hash(password), employee_id),
            )
        con.commit()
        flash("أضيف الموظف", "ok")
        return redirect(url_for("employees"))
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    rows = con.execute(
        f"""SELECT employees.*, departments.name AS department_name, leader.name AS leader_name,
                   users.username
            FROM employees
            LEFT JOIN departments ON departments.id = employees.department_id
            LEFT JOIN employees leader ON leader.id = employees.leader_id
            LEFT JOIN users ON users.employee_id = employees.id
            WHERE employees.id IN ({marks})
            ORDER BY employees.role, employees.name""",
        ids,
    ).fetchall()
    departments_rows = con.execute("SELECT * FROM departments ORDER BY name").fetchall()
    leaders = con.execute(
        "SELECT id, name FROM employees WHERE role = 'leader' AND active = 1 ORDER BY name"
    ).fetchall()
    con.close()
    return render_template(
        "employees.html",
        rows=rows,
        departments=departments_rows,
        leaders=leaders,
    )


@app.route("/shifts", methods=["GET", "POST"])
@login_required
def shifts():
    con = db.connect()
    if request.method == "POST":
        action = request.form.get("action")
        if action == "shift" and g.user["role"] == "admin":
            con.execute(
                "INSERT INTO shifts (name, start_time, end_time) VALUES (?, ?, ?)",
                (
                    request.form.get("name", "").strip(),
                    request.form.get("start_time") or "08:00",
                    request.form.get("end_time") or "16:00",
                ),
            )
            con.commit()
            flash("أضيف الشفت", "ok")
        elif action == "assign" and g.user["role"] in ("admin", "leader"):
            employee_id = int(request.form.get("employee_id"))
            if not can_manage_employee(employee_id):
                abort(403)
            con.execute(
                """INSERT INTO shift_assignments (employee_id, shift_id, work_date)
                   VALUES (?, ?, ?)
                   ON CONFLICT(employee_id, work_date)
                   DO UPDATE SET shift_id = excluded.shift_id""",
                (
                    employee_id,
                    request.form.get("shift_id"),
                    request.form.get("work_date") or today_text(),
                ),
            )
            con.commit()
            flash("تم تعيين الشفت", "ok")
        return redirect(url_for("shifts", day=request.form.get("work_date") or today_text()))
    day = request.args.get("day") or today_text()
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    shift_rows = con.execute("SELECT * FROM shifts ORDER BY id").fetchall()
    staff = con.execute(
        f"""SELECT employees.id, employees.name, departments.name AS department_name
            FROM employees LEFT JOIN departments ON departments.id = employees.department_id
            WHERE employees.id IN ({marks}) ORDER BY employees.name""",
        ids,
    ).fetchall()
    assigned = con.execute(
        f"""SELECT shift_assignments.*, employees.name AS employee_name, shifts.name AS shift_name,
                   shifts.start_time, shifts.end_time
            FROM shift_assignments
            JOIN employees ON employees.id = shift_assignments.employee_id
            JOIN shifts ON shifts.id = shift_assignments.shift_id
            WHERE shift_assignments.work_date = ? AND shift_assignments.employee_id IN ({marks})
            ORDER BY shifts.id, employees.name""",
        (day, *ids),
    ).fetchall()
    con.close()
    return render_template(
        "shifts.html",
        shifts=shift_rows,
        staff=staff,
        assigned=assigned,
        day=day,
    )


@app.route("/schedule", methods=["GET", "POST"])
@login_required
def schedule():
    con = db.connect()
    if request.method == "POST":
        if g.user["role"] not in ("admin", "leader"):
            abort(403)
        employee_id = int(request.form.get("employee_id"))
        if not can_manage_employee(employee_id) and g.user["role"] != "admin":
            abort(403)
        ticket_id = request.form.get("ticket_id") or None
        con.execute(
            """INSERT INTO work_items (work_date, shift_id, ticket_id, employee_id, area, task, status)
               VALUES (?, ?, ?, ?, ?, ?, 'open')""",
            (
                request.form.get("work_date") or today_text(),
                request.form.get("shift_id") or None,
                ticket_id,
                employee_id,
                request.form.get("area", "").strip(),
                request.form.get("task", "").strip(),
            ),
        )
        con.commit()
        flash("أضيف العمل إلى السكجول", "ok")
        return redirect(url_for("schedule", day=request.form.get("work_date") or today_text()))
    day = request.args.get("day") or today_text()
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    rows = con.execute(
        f"""SELECT work_items.*, employees.name AS employee_name, shifts.name AS shift_name,
                   tickets.code AS ticket_code
            FROM work_items
            LEFT JOIN employees ON employees.id = work_items.employee_id
            LEFT JOIN shifts ON shifts.id = work_items.shift_id
            LEFT JOIN tickets ON tickets.id = work_items.ticket_id
            WHERE work_items.work_date = ? AND (work_items.employee_id IN ({marks}) OR ? = 'admin')
            ORDER BY work_items.id""",
        (day, *ids, g.user["role"]),
    ).fetchall()
    staff = con.execute(
        f"SELECT id, name FROM employees WHERE id IN ({marks}) ORDER BY name", ids
    ).fetchall()
    shift_rows = con.execute("SELECT * FROM shifts ORDER BY id").fetchall()
    open_tickets = con.execute(
        "SELECT id, code, customer FROM tickets WHERE status != 'closed' ORDER BY id DESC"
    ).fetchall()
    con.close()
    return render_template(
        "schedule.html",
        rows=rows,
        staff=staff,
        shifts=shift_rows,
        open_tickets=open_tickets,
        day=day,
    )


@app.post("/schedule/<int:item_id>")
@login_required
def schedule_status(item_id):
    con = db.connect()
    item = con.execute("SELECT * FROM work_items WHERE id = ?", (item_id,)).fetchone()
    if item is None:
        abort(404)
    if g.user["role"] != "admin" and item["employee_id"] != g.user["employee_id"] and not can_manage_employee(item["employee_id"]):
        abort(403)
    status = request.form.get("status") or "open"
    if status not in WORK_STATUSES:
        abort(400)
    con.execute("UPDATE work_items SET status = ? WHERE id = ?", (status, item_id))
    con.commit()
    con.close()
    return redirect(url_for("schedule", day=item["work_date"]))


@app.route("/attendance", methods=["GET", "POST"])
@login_required
def attendance():
    con = db.connect()
    if request.method == "POST":
        pin = (request.form.get("pin") or "").strip()
        direction = request.form.get("direction") or "in"
        employee = con.execute(
            "SELECT * FROM employees WHERE pin = ? AND active = 1", (pin,)
        ).fetchone()
        if employee is None:
            flash("رقم البصمة غير معروف", "error")
        elif direction not in ("in", "out"):
            flash("نوع البصمة غير صحيح", "error")
        else:
            con.execute(
                """INSERT INTO punches (employee_id, punched_at, direction, source, note)
                   VALUES (?, ?, ?, 'fingerprint', ?)""",
                (employee["id"], now_text(), direction, "تسجيل من جهاز البصمة"),
            )
            con.commit()
            flash(f"سجلت بصمة {'دخول' if direction == 'in' else 'خروج'} لـ {employee['name']}", "ok")
        con.close()
        return redirect(url_for("attendance", day=today_text()))
    day = request.args.get("day") or today_text()
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    rows = con.execute(
        f"""SELECT punches.*, employees.name AS employee_name, employees.pin
            FROM punches JOIN employees ON employees.id = punches.employee_id
            WHERE punches.punched_at LIKE ? AND punches.employee_id IN ({marks})
            ORDER BY punches.punched_at DESC""",
        (day + "%", *ids),
    ).fetchall()
    summary = con.execute(
        f"""SELECT employees.id, employees.name, employees.pin,
                   MIN(CASE WHEN punches.direction = 'in' THEN punches.punched_at END) AS first_in,
                   MAX(CASE WHEN punches.direction = 'out' THEN punches.punched_at END) AS last_out
            FROM employees
            LEFT JOIN punches ON punches.employee_id = employees.id AND punches.punched_at LIKE ?
            WHERE employees.id IN ({marks})
            GROUP BY employees.id
            ORDER BY employees.name""",
        (day + "%", *ids),
    ).fetchall()
    con.close()
    return render_template("attendance.html", rows=rows, summary=summary, day=day)


@app.route("/leaves", methods=["GET", "POST"])
@login_required
def leaves():
    con = db.connect()
    if request.method == "POST":
        con.execute(
            """INSERT INTO leaves (employee_id, kind, date_from, date_to, reason, status, created_at)
               VALUES (?, ?, ?, ?, ?, 'pending', ?)""",
            (
                g.user["employee_id"],
                request.form.get("kind") or "annual",
                request.form.get("date_from") or today_text(),
                request.form.get("date_to") or today_text(),
                request.form.get("reason", "").strip(),
                now_text(),
            ),
        )
        con.commit()
        flash("أرسل طلب الإجازة", "ok")
        con.close()
        return redirect(url_for("leaves"))
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    rows = con.execute(
        f"""SELECT leaves.*, employees.name AS employee_name, decider.name AS decider_name
            FROM leaves
            JOIN employees ON employees.id = leaves.employee_id
            LEFT JOIN employees decider ON decider.id = leaves.decided_by
            WHERE leaves.employee_id IN ({marks})
            ORDER BY leaves.id DESC""",
        ids,
    ).fetchall()
    con.close()
    return render_template("leaves.html", rows=rows)


@app.post("/leaves/<int:leave_id>")
@login_required
def leave_decide(leave_id):
    if g.user["role"] not in ("admin", "leader"):
        abort(403)
    decision = request.form.get("decision")
    if decision not in ("approved", "rejected"):
        abort(400)
    con = db.connect()
    row = con.execute("SELECT * FROM leaves WHERE id = ?", (leave_id,)).fetchone()
    if row is None:
        abort(404)
    if not can_manage_employee(row["employee_id"]):
        abort(403)
    con.execute(
        "UPDATE leaves SET status = ?, decided_by = ? WHERE id = ?",
        (decision, g.user["employee_id"], leave_id),
    )
    con.commit()
    con.close()
    flash("تم تحديث طلب الإجازة", "ok")
    return redirect(url_for("leaves"))


@app.route("/overtime", methods=["GET", "POST"])
@login_required
def overtime():
    con = db.connect()
    if request.method == "POST":
        try:
            hours = float(request.form.get("hours") or 0)
        except ValueError:
            hours = 0
        if hours <= 0:
            flash("عدد ساعات الزمنيات غير صحيح", "error")
        else:
            con.execute(
                """INSERT INTO overtime (employee_id, work_date, hours, reason, status, created_at)
                   VALUES (?, ?, ?, ?, 'pending', ?)""",
                (
                    g.user["employee_id"],
                    request.form.get("work_date") or today_text(),
                    hours,
                    request.form.get("reason", "").strip(),
                    now_text(),
                ),
            )
            con.commit()
            flash("أرسل طلب الزمنيات", "ok")
        con.close()
        return redirect(url_for("overtime"))
    ids = visible_employee_ids(con)
    marks = ",".join("?" * len(ids)) or "NULL"
    rows = con.execute(
        f"""SELECT overtime.*, employees.name AS employee_name, decider.name AS decider_name
            FROM overtime
            JOIN employees ON employees.id = overtime.employee_id
            LEFT JOIN employees decider ON decider.id = overtime.decided_by
            WHERE overtime.employee_id IN ({marks})
            ORDER BY overtime.id DESC""",
        ids,
    ).fetchall()
    con.close()
    return render_template("overtime.html", rows=rows)


@app.post("/overtime/<int:item_id>")
@login_required
def overtime_decide(item_id):
    if g.user["role"] not in ("admin", "leader"):
        abort(403)
    decision = request.form.get("decision")
    if decision not in ("approved", "rejected"):
        abort(400)
    con = db.connect()
    row = con.execute("SELECT * FROM overtime WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        abort(404)
    if not can_manage_employee(row["employee_id"]):
        abort(403)
    con.execute(
        "UPDATE overtime SET status = ?, decided_by = ? WHERE id = ?",
        (decision, g.user["employee_id"], item_id),
    )
    con.commit()
    con.close()
    flash("تم تحديث طلب الزمنيات", "ok")
    return redirect(url_for("overtime"))


def can_edit_network():
    return g.user["role"] in ("admin", "leader")


@app.route("/network")
@login_required
def network():
    return redirect(url_for("fdts"))


@app.route("/fdt", methods=["GET", "POST"])
@login_required
def fdts():
    con = db.connect()
    if request.method == "POST":
        if not can_edit_network():
            abort(403)
        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        if not code or not name:
            flash("رمز الكابينة واسمها مطلوبان", "error")
        elif con.execute("SELECT id FROM fdts WHERE code = ?", (code,)).fetchone():
            flash("رمز الكابينة مستخدم", "error")
        else:
            con.execute(
                "INSERT INTO fdts (code, name, area, address, note) VALUES (?, ?, ?, ?, ?)",
                (
                    code,
                    name,
                    (request.form.get("area") or "").strip(),
                    (request.form.get("address") or "").strip(),
                    (request.form.get("note") or "").strip(),
                ),
            )
            fdt_id = con.execute("SELECT id FROM fdts WHERE code = ?", (code,)).fetchone()["id"]
            db.ensure_ports(con, fdt_id)
            con.commit()
            flash(f"أضيفت الكابينة {code} مع 24 بورت", "ok")
            con.close()
            return redirect(url_for("fdt_view", fdt_id=fdt_id))
        con.close()
        return redirect(url_for("fdts"))

    cabinets = con.execute(
        """SELECT fdts.*,
                  (SELECT COUNT(*) FROM fats WHERE fats.fdt_id = fdts.id) AS pole_count,
                  (SELECT COUNT(*) FROM fdt_ports WHERE fdt_id = fdts.id AND status = 'free') AS free_ports,
                  (SELECT COUNT(*) FROM fdt_ports WHERE fdt_id = fdts.id AND lane = 'main' AND status = 'used') AS main_used,
                  (SELECT COUNT(*) FROM fdt_ports WHERE fdt_id = fdts.id AND lane = 'backup' AND status = 'used') AS backup_used
           FROM fdts
           ORDER BY fdts.source DESC, fdts.ring_code, fdts.code"""
    ).fetchall()
    con.close()
    return render_template("fdts.html", cabinets=cabinets)


@app.route("/fat", methods=["GET", "POST"])
@login_required
def fats():
    con = db.connect()
    if request.method == "POST":
        if not can_edit_network():
            abort(403)
        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        fdt_id = request.form.get("fdt_id")
        cabinet = con.execute("SELECT * FROM fdts WHERE id = ?", (fdt_id,)).fetchone() if fdt_id else None
        if not code or not name or cabinet is None:
            flash("العمود يحتاج رمزاً واسماً وكابينة", "error")
        elif con.execute("SELECT id FROM fats WHERE code = ?", (code,)).fetchone():
            flash("رمز العمود مستخدم", "error")
        else:
            con.execute(
                "INSERT INTO fats (code, name, area, fdt_id, note) VALUES (?, ?, ?, ?, ?)",
                (
                    code,
                    name,
                    (request.form.get("area") or cabinet["area"] or "").strip(),
                    cabinet["id"],
                    (request.form.get("note") or "").strip(),
                ),
            )
            fat_id = con.execute("SELECT id FROM fats WHERE code = ?", (code,)).fetchone()["id"]
            port_id = request.form.get("port_id")
            if port_id:
                port = con.execute(
                    "SELECT * FROM fdt_ports WHERE id = ? AND fdt_id = ?",
                    (port_id, cabinet["id"]),
                ).fetchone()
                if port is None or port["status"] != "free":
                    con.rollback()
                    flash("البورت غير متاح على هذه الكابينة", "error")
                    con.close()
                    return redirect(url_for("fats"))
                con.execute(
                    "UPDATE fdt_ports SET status = 'used', fat_id = ? WHERE id = ?",
                    (fat_id, port["id"]),
                )
            con.commit()
            flash(f"أضيف العمود {code} وربط بالكابينة {cabinet['code']}", "ok")
        con.close()
        return redirect(url_for("fats"))

    cabinets = con.execute("SELECT id, code, name FROM fdts ORDER BY code").fetchall()
    poles = con.execute(
        """SELECT fats.*, fdts.code AS fdt_code, fdts.name AS fdt_name,
                  fdt_ports.lane, fdt_ports.port_no
           FROM fats
           JOIN fdts ON fdts.id = fats.fdt_id
           LEFT JOIN fdt_ports ON fdt_ports.fat_id = fats.id
           ORDER BY fats.code"""
    ).fetchall()
    free_ports = con.execute(
        """SELECT fdt_ports.*, fdts.code AS fdt_code
           FROM fdt_ports JOIN fdts ON fdts.id = fdt_ports.fdt_id
           WHERE fdt_ports.status = 'free'
           ORDER BY fdts.code, fdt_ports.lane, fdt_ports.port_no"""
    ).fetchall()
    con.close()
    return render_template("fats.html", cabinets=cabinets, poles=poles, free_ports=free_ports)


def layout_fibers(con, where, args):
    return con.execute(
        f"""SELECT layout_fibers.*, rings.code AS ring_code
            FROM layout_fibers
            JOIN rings ON rings.id = layout_fibers.ring_id
            WHERE {where}
            ORDER BY rings.code, layout_fibers.core_no""",
        args,
    ).fetchall()


@app.route("/olt", methods=["GET", "POST"])
@login_required
def olts():
    con = db.connect()
    if request.method == "POST":
        if not can_edit_network():
            abort(403)
        code = (request.form.get("code") or "").strip().upper()
        name = (request.form.get("name") or "").strip()
        if not code or not name:
            flash("رمز OLT والاسم مطلوبان", "error")
        elif con.execute("SELECT id FROM olts WHERE code = ?", (code,)).fetchone():
            flash("رمز OLT مستخدم", "error")
        else:
            con.execute(
                "INSERT INTO olts (code, name, area, note) VALUES (?, ?, ?, ?)",
                (
                    code,
                    name,
                    (request.form.get("area") or "").strip(),
                    (request.form.get("note") or "").strip(),
                ),
            )
            con.commit()
            olt_id = con.execute("SELECT id FROM olts WHERE code = ?", (code,)).fetchone()["id"]
            flash(f"أضيف {code}", "ok")
            con.close()
            return redirect(url_for("olt_view", olt_id=olt_id))
        con.close()
        return redirect(url_for("olts"))

    rows = con.execute(
        """SELECT olts.*,
                  (SELECT GROUP_CONCAT(DISTINCT rings.code)
                     FROM layout_fibers
                     JOIN rings ON rings.id = layout_fibers.ring_id
                    WHERE layout_fibers.olt_id = olts.id) AS ring_names
           FROM olts
           ORDER BY olts.code"""
    ).fetchall()
    con.close()
    return render_template("olts.html", rows=rows)


@app.route("/olt/<int:olt_id>")
@login_required
def olt_view(olt_id):
    con = db.connect()
    olt = con.execute("SELECT * FROM olts WHERE id = ?", (olt_id,)).fetchone()
    if olt is None:
        abort(404)
    boards = con.execute(
        "SELECT * FROM olt_boards WHERE olt_id = ? ORDER BY id", (olt_id,)
    ).fetchall()
    status = request.args.get("status") or ""
    board = request.args.get("board") or ""
    sql = "layout_fibers.olt_id = ?"
    args = [olt_id]
    if status in FIBER_STATUSES:
        sql += " AND layout_fibers.status = ?"
        args.append(status)
    if board:
        sql += " AND layout_fibers.board = ?"
        args.append(board)
    fibers = layout_fibers(con, sql, args)
    con.close()
    return render_template(
        "olt.html",
        olt=olt,
        boards=boards,
        fibers=fibers,
        status=status,
        board=board,
    )


@app.route("/rings")
@login_required
def rings():
    con = db.connect()
    rows = con.execute("SELECT * FROM rings ORDER BY code").fetchall()
    colors = con.execute("SELECT * FROM color_codes ORDER BY position").fetchall()
    layout = {
        row["key"]: row["value"]
        for row in con.execute("SELECT key, value FROM layout_meta")
    }
    con.close()
    return render_template("rings.html", rows=rows, colors=colors, layout=layout)


@app.route("/rings/<int:ring_id>")
@login_required
def ring_view(ring_id):
    con = db.connect()
    ring = con.execute("SELECT * FROM rings WHERE id = ?", (ring_id,)).fetchone()
    if ring is None:
        abort(404)
    tubes = con.execute(
        "SELECT * FROM layout_tubes WHERE ring_id = ? ORDER BY tube_no", (ring_id,)
    ).fetchall()
    status = request.args.get("status") or ""
    tube = request.args.get("tube") or ""
    sql = "layout_fibers.ring_id = ?"
    args = [ring_id]
    if status in FIBER_STATUSES:
        sql += " AND layout_fibers.status = ?"
        args.append(status)
    if tube:
        sql += " AND layout_fibers.tube_no = ?"
        args.append(tube)
    fibers = layout_fibers(con, sql, args)
    colors = con.execute("SELECT * FROM color_codes ORDER BY position").fetchall()
    con.close()
    return render_template(
        "ring.html",
        ring=ring,
        tubes=tubes,
        fibers=fibers,
        colors=colors,
        status=status,
        tube=tube,
    )


@app.route("/odf")
@login_required
def odfs():
    con = db.connect()
    rows = con.execute("SELECT * FROM odfs ORDER BY code").fetchall()
    con.close()
    return render_template("odfs.html", rows=rows)


@app.route("/odf/<int:odf_id>")
@login_required
def odf_view(odf_id):
    con = db.connect()
    odf = con.execute("SELECT * FROM odfs WHERE id = ?", (odf_id,)).fetchone()
    if odf is None:
        abort(404)
    status = request.args.get("status") or ""
    sql = "layout_fibers.odf_id = ?"
    args = [odf_id]
    if status in FIBER_STATUSES:
        sql += " AND layout_fibers.status = ?"
        args.append(status)
    fibers = layout_fibers(con, sql, args)
    con.close()
    return render_template("odf.html", odf=odf, fibers=fibers, status=status)


@app.route("/network/fdt/<int:fdt_id>")
@login_required
def fdt_legacy(fdt_id):
    return redirect(url_for("fdt_view", fdt_id=fdt_id))


@app.route("/fdt/<int:fdt_id>", methods=["GET", "POST"])
@login_required
def fdt_view(fdt_id):
    con = db.connect()
    cabinet = con.execute("SELECT * FROM fdts WHERE id = ?", (fdt_id,)).fetchone()
    if cabinet is None:
        abort(404)
    if request.method == "POST":
        if not can_edit_network():
            abort(403)
        port_id = request.form.get("port_id")
        port = con.execute(
            "SELECT * FROM fdt_ports WHERE id = ? AND fdt_id = ?", (port_id, fdt_id)
        ).fetchone()
        if port is None:
            abort(404)
        status = request.form.get("status") or "free"
        fat_id = request.form.get("fat_id") or None
        if status not in PORT_STATUSES:
            abort(400)
        if fat_id:
            pole = con.execute(
                "SELECT * FROM fats WHERE id = ? AND fdt_id = ?", (fat_id, fdt_id)
            ).fetchone()
            if pole is None:
                flash("العمود لا يتبع هذه الكابينة", "error")
                con.close()
                return redirect(url_for("fdt_view", fdt_id=fdt_id))
            con.execute("UPDATE fdt_ports SET fat_id = NULL, status = 'free' WHERE fat_id = ?", (fat_id,))
            status = "used"
        elif status != "used":
            fat_id = None
        if status == "free":
            fat_id = None
        con.execute(
            "UPDATE fdt_ports SET status = ?, fat_id = ?, note = ? WHERE id = ?",
            (status, fat_id, (request.form.get("note") or "").strip(), port_id),
        )
        con.commit()
        flash("تم تحديث البورت", "ok")
        con.close()
        return redirect(url_for("fdt_view", fdt_id=fdt_id))

    ports = con.execute(
        """SELECT fdt_ports.*, fats.code AS fat_code
           FROM fdt_ports
           LEFT JOIN fats ON fats.id = fdt_ports.fat_id
           WHERE fdt_ports.fdt_id = ?
           ORDER BY fdt_ports.lane DESC, fdt_ports.port_no""",
        (fdt_id,),
    ).fetchall()
    poles = con.execute(
        """SELECT fats.*, fdt_ports.lane, fdt_ports.port_no
           FROM fats
           LEFT JOIN fdt_ports ON fdt_ports.fat_id = fats.id
           WHERE fats.fdt_id = ?
           ORDER BY fats.code""",
        (fdt_id,),
    ).fetchall()
    fibers = []
    ring = None
    if cabinet["source"] == "layout":
        fibers = layout_fibers(con, "layout_fibers.fdt_id = ?", (fdt_id,))
        if cabinet["ring_code"]:
            ring = con.execute(
                "SELECT id, code FROM rings WHERE code = ?", (cabinet["ring_code"],)
            ).fetchone()
    con.close()
    main_ports = [port for port in ports if port["lane"] == "main"]
    backup_ports = [port for port in ports if port["lane"] == "backup"]
    return render_template(
        "fdt.html",
        cabinet=cabinet,
        main_ports=main_ports,
        backup_ports=backup_ports,
        poles=poles,
        fibers=fibers,
        ring=ring,
    )


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", message="ليست لديك صلاحية هذه الصفحة"), 403


@app.errorhandler(404)
def missing(_error):
    return render_template("error.html", message="الصفحة غير موجودة"), 404


def create_app():
    password_hash = hashlib.sha256(b"ftth123").hexdigest()
    db.init(password_hash)
    return app


create_app()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5055, debug=False)
