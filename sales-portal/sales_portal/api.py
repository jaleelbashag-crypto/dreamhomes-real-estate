"""JSON API for the Sales Portal.

One generic set of routes (list / create / update / delete) serves leads, enquiries,
follow-ups, site visits, quotations and booking requests. Each resource is described
in RESOURCES below, so adding a field or a status only needs a change in one place.

Access rules
- Sales Executive (agent): sees and edits only records assigned to them.
- Sales Manager / Admin: see everything, assign leads, delete records, approve bookings.
"""
import csv
import io
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

from flask import Response, jsonify, request, session
from mysql.connector import Error

from . import sales_bp
from .db import db_cursor
from .guards import current_role, is_manager, sales_required

# ---------------------------------------------------------------- choices
SOURCES = ["Website", "Referral", "Walk-in", "Social Media", "Broker", "Phone Call", "Property Portal"]
LEAD_STATUS = ["New", "Contacted", "Qualified", "Site Visit", "Negotiation", "Won", "Lost"]
PRIORITY = ["Hot", "Warm", "Cold"]
ENQUIRY_STATUS = ["New", "In Progress", "Converted", "Closed"]
FOLLOWUP_TYPE = ["Call", "WhatsApp", "Email", "Meeting"]
FOLLOWUP_STATUS = ["Pending", "Done", "Cancelled"]
VISIT_STATUS = ["Scheduled", "Completed", "Cancelled", "No Show"]
QUOTE_STATUS = ["Draft", "Sent", "Accepted", "Rejected", "Expired"]
BOOKING_STATUS = ["Pending", "Approved", "Rejected", "Cancelled"]
PAYMENT_MODES = ["Bank Transfer", "Cheque", "UPI", "Cash", "Demand Draft"]
AGENT_ROLES = ("Sales Agent", "Sales Executive")

LABELS = {
    "full_name": "Name", "customer_name": "Name", "phone": "Phone number", "email": "Email",
    "lead_id": "Lead", "due_at": "Due date and time", "visit_at": "Visit date and time",
    "property_title": "Property", "base_price": "Base price", "booking_amount": "Booking amount",
}

# ---------------------------------------------------------------- resource definitions
RESOURCES = {
    "leads": {
        "table": "sales_leads",
        "select": "t.*, u.full_name AS assigned_name",
        "join": "LEFT JOIN users u ON u.id = t.assigned_to",
        "search": ["t.full_name", "t.phone", "t.email", "t.property_interest"],
        "filters": ["status", "priority", "source"],
        "fields": ["full_name", "email", "phone", "city", "source", "status", "priority",
                   "budget", "property_interest", "notes", "assigned_to"],
        "required": ["full_name", "phone"],
        "enums": {"source": SOURCES, "status": LEAD_STATUS, "priority": PRIORITY},
        "numbers": ["budget"], "ints": ["assigned_to"],
        "order": "t.created_at DESC",
    },
    "enquiries": {
        "table": "sales_enquiries",
        "select": "t.*, u.full_name AS assigned_name",
        "join": "LEFT JOIN users u ON u.id = t.assigned_to",
        "search": ["t.customer_name", "t.phone", "t.email", "t.property_interest"],
        "filters": ["status", "source"],
        "fields": ["customer_name", "email", "phone", "property_interest", "message",
                   "source", "status", "assigned_to"],
        "required": ["customer_name", "phone"],
        "enums": {"source": SOURCES, "status": ENQUIRY_STATUS},
        "ints": ["assigned_to"],
        "order": "t.created_at DESC",
    },
    "followups": {
        "table": "sales_followups",
        "select": "t.*, l.full_name AS lead_name, l.phone AS lead_phone, u.full_name AS assigned_name",
        "join": "JOIN sales_leads l ON l.id = t.lead_id LEFT JOIN users u ON u.id = t.assigned_to",
        "search": ["l.full_name", "l.phone", "t.notes"],
        "filters": ["status", "type"],
        "fields": ["lead_id", "due_at", "type", "notes", "status"],
        "required": ["lead_id", "due_at"],
        "enums": {"type": FOLLOWUP_TYPE, "status": FOLLOWUP_STATUS},
        "ints": ["lead_id"], "datetimes": ["due_at"],
        "time_col": "t.due_at", "open_status": "Pending",
        "order": "t.due_at ASC",
    },
    "visits": {
        "table": "sales_site_visits",
        "select": "t.*, l.full_name AS lead_name, l.phone AS lead_phone, u.full_name AS assigned_name",
        "join": "JOIN sales_leads l ON l.id = t.lead_id LEFT JOIN users u ON u.id = t.assigned_to",
        "search": ["l.full_name", "l.phone", "t.property_title"],
        "filters": ["status"],
        "fields": ["lead_id", "property_title", "visit_at", "status", "feedback"],
        "required": ["lead_id", "property_title", "visit_at"],
        "enums": {"status": VISIT_STATUS},
        "ints": ["lead_id"], "datetimes": ["visit_at"],
        "time_col": "t.visit_at", "open_status": "Scheduled",
        "order": "t.visit_at DESC",
    },
    "quotations": {
        "table": "sales_quotations",
        "select": "t.*, l.full_name AS lead_name, u.full_name AS assigned_name",
        "join": "JOIN sales_leads l ON l.id = t.lead_id LEFT JOIN users u ON u.id = t.assigned_to",
        "search": ["l.full_name", "t.property_title", "t.quote_no"],
        "filters": ["status"],
        "fields": ["lead_id", "property_title", "base_price", "discount", "gst_percent",
                   "valid_until", "status", "notes"],
        "required": ["lead_id", "property_title", "base_price"],
        "enums": {"status": QUOTE_STATUS},
        "numbers": ["base_price", "discount", "gst_percent"], "ints": ["lead_id"], "dates": ["valid_until"],
        "number_prefix": ("quote_no", "QT"),
        "order": "t.created_at DESC",
    },
    "bookings": {
        "table": "sales_bookings",
        "select": "t.*, l.full_name AS lead_name, u.full_name AS assigned_name",
        "join": "JOIN sales_leads l ON l.id = t.lead_id LEFT JOIN users u ON u.id = t.assigned_to",
        "search": ["l.full_name", "t.property_title", "t.booking_no", "t.unit_no"],
        "filters": ["status", "payment_mode"],
        "fields": ["lead_id", "quotation_id", "property_title", "unit_no", "booking_amount",
                   "payment_mode", "status", "remarks"],
        "required": ["lead_id", "property_title", "booking_amount"],
        "enums": {"status": BOOKING_STATUS, "payment_mode": PAYMENT_MODES},
        "numbers": ["booking_amount"], "ints": ["lead_id", "quotation_id"],
        "number_prefix": ("booking_no", "BK"),
        "order": "t.created_at DESC",
    },
}

MAX_LEN = {"full_name": 120, "customer_name": 120, "email": 190, "city": 80, "unit_no": 40,
           "notes": 4000, "message": 4000, "feedback": 4000, "remarks": 4000}


# ---------------------------------------------------------------- helpers
def clean(row):
    """Makes a DB row JSON friendly (Decimal -> float, datetime -> ISO text)."""
    out = {}
    for key, value in row.items():
        if isinstance(value, Decimal):
            value = float(value)
        elif isinstance(value, datetime):
            value = value.strftime("%Y-%m-%dT%H:%M")
        elif isinstance(value, date):
            value = value.isoformat()
        out[key] = value
    return out


def err(message, code=400):
    return jsonify({"error": message}), code


def label(field):
    return LABELS.get(field, field.replace("_", " ").capitalize())


def scope_sql(alias="t."):
    """Agents only see their own records; managers see all."""
    if current_role() == "agent":
        return f" AND {alias}assigned_to = %s", [session["user_id"]]
    return "", []


def validate(cfg, data, creating):
    """Returns (clean_values, error_message)."""
    out = {}
    enums = cfg.get("enums", {})
    for field in cfg["fields"]:
        if field not in data:
            continue
        value = data[field]
        if isinstance(value, str):
            value = value.strip()
        if value in ("", None):
            if creating:
                continue                      # let the DB default apply
            if field in cfg["required"] or field in enums:
                return None, f"{label(field)} cannot be empty."
            out[field] = None
            continue
        if field in enums and value not in enums[field]:
            return None, f"Choose a valid {label(field).lower()}."
        if field in cfg.get("numbers", []):
            try:
                value = Decimal(str(value))
            except InvalidOperation:
                return None, f"{label(field)} must be a number."
            if value < 0 or value > Decimal("99999999999"):
                return None, f"{label(field)} is out of range."
        elif field in cfg.get("ints", []):
            try:
                value = int(value)
            except (TypeError, ValueError):
                return None, f"{label(field)} is not valid."
        elif field in cfg.get("datetimes", []):
            try:
                value = datetime.fromisoformat(str(value).replace(" ", "T"))
            except ValueError:
                return None, f"Enter a valid {label(field).lower()}."
        elif field in cfg.get("dates", []):
            try:
                value = date.fromisoformat(str(value))
            except ValueError:
                return None, f"Enter a valid {label(field).lower()}."
        elif field == "phone":
            digits = re.sub(r"\D", "", str(value))
            if len(digits) > 10 and digits[:2] == "91":
                digits = digits[2:]
            if not re.fullmatch(r"[6-9]\d{9}", digits):
                return None, "Enter a valid 10-digit Indian mobile number."
            value = "+91" + digits
        elif field == "email":
            if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", str(value)) or len(str(value)) > 190:
                return None, "Enter a valid email address."
        else:
            value = str(value)
            if len(value) > MAX_LEN.get(field, 180):
                return None, f"{label(field)} is too long."
        out[field] = value
    if creating:
        for field in cfg["required"]:
            if field not in out:
                return None, f"{label(field)} is required."
    return out, None


def calc_total(base, discount, gst):
    base, discount, gst = Decimal(base or 0), Decimal(discount or 0), Decimal(gst if gst is not None else 5)
    if discount > base:
        return None
    return ((base - discount) * (1 + gst / 100)).quantize(Decimal("0.01"))


def fetch_lead(cur, lead_id):
    """Returns the lead if it exists and the current user may use it."""
    sql, params = "SELECT * FROM sales_leads WHERE id = %s", [lead_id]
    extra, extra_params = scope_sql("")
    cur.execute(sql + extra, params + extra_params)
    return cur.fetchone()


def valid_sales_assignee(cur, user_id):
    """Only active Sales Agent / Sales Executive accounts may receive records."""
    if user_id in (None, ""):
        return True
    marks = ", ".join(["%s"] * len(AGENT_ROLES))
    cur.execute(
        f"SELECT id FROM users WHERE id = %s AND role IN ({marks})",
        [user_id, *AGENT_ROLES],
    )
    return cur.fetchone() is not None


def get_cfg(resource):
    cfg = RESOURCES.get(resource)
    return cfg


# ---------------------------------------------------------------- dropdown choices
@sales_bp.get("/api/options")
@sales_required()
def options():
    return jsonify({
        "source": SOURCES, "lead_status": LEAD_STATUS, "priority": PRIORITY,
        "enquiry_status": ENQUIRY_STATUS, "followup_type": FOLLOWUP_TYPE,
        "followup_status": FOLLOWUP_STATUS, "visit_status": VISIT_STATUS,
        "quote_status": QUOTE_STATUS, "booking_status": BOOKING_STATUS,
        "payment_mode": PAYMENT_MODES,
    })


# ---------------------------------------------------------------- list
@sales_bp.get("/api/<resource>")
@sales_required()
def list_records(resource):
    cfg = get_cfg(resource)
    if not cfg:
        return err("Not found.", 404)
    where, params = ["1=1"], []
    extra, extra_params = scope_sql()
    if extra:
        where.append(extra[5:])
        params += extra_params
    q = request.args.get("q", "").strip()
    if q:
        where.append("(" + " OR ".join(f"{c} LIKE %s" for c in cfg["search"]) + ")")
        params += [f"%{q}%"] * len(cfg["search"])
    for field in cfg["filters"]:
        value = request.args.get(field, "").strip()
        if value:
            where.append(f"t.{field} = %s")
            params.append(value)
    assigned = request.args.get("assigned", "").strip()
    if assigned and is_manager(current_role()):
        if assigned == "unassigned":
            where.append("t.assigned_to IS NULL")
        elif assigned.isdigit():
            where.append("t.assigned_to = %s")
            params.append(int(assigned))
    when = request.args.get("when", "")
    if when and cfg.get("time_col"):
        col, open_status = cfg["time_col"], cfg["open_status"]
        if when == "today":
            where.append(f"DATE({col}) = CURDATE() AND t.status = %s")
        elif when == "overdue":
            where.append(f"{col} < NOW() AND t.status = %s")
        elif when == "upcoming":
            where.append(f"{col} >= NOW() AND t.status = %s")
        else:
            when = ""
        if when:
            params.append(open_status)
    try:
        limit = max(1, min(int(request.args.get("limit", 500) or 500), 500))
    except (TypeError, ValueError):
        limit = 500
    sql = (f"SELECT {cfg['select']} FROM {cfg['table']} t {cfg['join']} "
           f"WHERE {' AND '.join(where)} ORDER BY {cfg['order']} LIMIT {limit}")
    try:
        with db_cursor() as cur:
            cur.execute(sql, params)
            return jsonify([clean(r) for r in cur.fetchall()])
    except Error:
        return err("Could not load records. Check the database connection.", 500)


# ---------------------------------------------------------------- create
@sales_bp.post("/api/<resource>")
@sales_required()
def create_record(resource):
    cfg = get_cfg(resource)
    if not cfg:
        return err("Not found.", 404)
    role = current_role()
    values, problem = validate(cfg, request.get_json(silent=True) or {}, creating=True)
    if problem:
        return err(problem)
    try:
        with db_cursor(commit=True) as cur:
            if "lead_id" in cfg["fields"]:
                lead = fetch_lead(cur, values["lead_id"])
                if not lead:
                    return err("Choose one of your leads.")
                values["assigned_to"] = lead["assigned_to"]
            elif role == "agent":
                # Never trust a browser-supplied assigned_to value for an executive.
                values["assigned_to"] = session["user_id"]
            elif "assigned_to" in values and not valid_sales_assignee(cur, values["assigned_to"]):
                return err("Assign the record to an active Sales Executive.")
            if resource == "quotations":
                total = calc_total(values["base_price"], values.get("discount"), values.get("gst_percent"))
                if total is None:
                    return err("Discount cannot be more than the base price.")
                values["total_amount"] = total
            if resource == "bookings" and values.get("status", "Pending") in ("Approved", "Rejected") and role == "agent":
                return err("Only a Sales Manager can approve or reject a booking.", 403)
            if resource == "bookings" and values.get("quotation_id"):
                cur.execute("SELECT id FROM sales_quotations WHERE id = %s AND lead_id = %s", (values["quotation_id"], values["lead_id"]))
                if not cur.fetchone():
                    return err("That quotation does not belong to the selected lead.")
            values["created_by"] = session["user_id"]
            columns = ", ".join(values)
            marks = ", ".join(["%s"] * len(values))
            cur.execute(f"INSERT INTO {cfg['table']} ({columns}) VALUES ({marks})", list(values.values()))
            new_id = cur.lastrowid
            if cfg.get("number_prefix"):
                column, prefix = cfg["number_prefix"]
                cur.execute(f"UPDATE {cfg['table']} SET {column} = %s WHERE id = %s", (f"{prefix}-{new_id:04d}", new_id))
            after_change(cur, resource, new_id, values)
        return jsonify({"message": "Saved.", "id": new_id}), 201
    except Error:
        return err("Could not save. Check the database connection.", 500)


# ---------------------------------------------------------------- update
@sales_bp.put("/api/<resource>/<int:record_id>")
@sales_required()
def update_record(resource, record_id):
    cfg = get_cfg(resource)
    if not cfg:
        return err("Not found.", 404)
    role = current_role()
    values, problem = validate(cfg, request.get_json(silent=True) or {}, creating=False)
    if problem:
        return err(problem)
    if role == "agent":
        values.pop("assigned_to", None)           # only managers can reassign
    try:
        with db_cursor(commit=True) as cur:
            extra, extra_params = scope_sql("")
            cur.execute(f"SELECT * FROM {cfg['table']} WHERE id = %s{extra}", [record_id] + extra_params)
            existing = cur.fetchone()
            if not existing:
                return err("Record not found.", 404)
            if "lead_id" in values and values["lead_id"] != existing["lead_id"]:
                return err("The lead of a record cannot be changed.")
            if "assigned_to" in values and not valid_sales_assignee(cur, values["assigned_to"]):
                return err("Assign the record to an active Sales Executive.")
            if resource == "quotations":
                merged = {**existing, **values}
                total = calc_total(merged["base_price"], merged["discount"], merged["gst_percent"])
                if total is None:
                    return err("Discount cannot be more than the base price.")
                values["total_amount"] = total
            if resource == "bookings" and role == "agent" and values.get("status") in ("Approved", "Rejected"):
                return err("Only a Sales Manager can approve or reject a booking.", 403)
            if resource == "followups" and values.get("status") == "Done":
                values["completed_at"] = datetime.now()
            if values:
                sets = ", ".join(f"{k} = %s" for k in values)
                cur.execute(f"UPDATE {cfg['table']} SET {sets} WHERE id = %s", list(values.values()) + [record_id])
            after_change(cur, resource, record_id, values, existing)
        return jsonify({"message": "Saved."})
    except Error:
        return err("Could not save. Check the database connection.", 500)


def after_change(cur, resource, record_id, values, existing=None):
    """Keeps related records in step (small business rules)."""
    if resource == "leads" and "assigned_to" in values:
        # When a lead is reassigned, its follow-ups, visits, quotes and bookings move with it.
        for table in ("sales_followups", "sales_site_visits", "sales_quotations", "sales_bookings"):
            cur.execute(f"UPDATE {table} SET assigned_to = %s WHERE lead_id = %s", (values["assigned_to"], record_id))
    if resource == "visits" and values.get("status", "Scheduled" if existing is None else None) == "Scheduled":
        lead_id = values.get("lead_id") or (existing or {}).get("lead_id")
        if lead_id is None:
            cur.execute("SELECT lead_id FROM sales_site_visits WHERE id = %s", (record_id,))
            lead_id = cur.fetchone()["lead_id"]
        cur.execute("UPDATE sales_leads SET status = 'Site Visit' WHERE id = %s AND status IN ('New','Contacted','Qualified')", (lead_id,))
    if resource == "bookings" and values.get("status") == "Approved":
        lead_id = (existing or {}).get("lead_id") or values.get("lead_id")
        if lead_id is None:
            cur.execute("SELECT lead_id FROM sales_bookings WHERE id = %s", (record_id,))
            lead_id = cur.fetchone()["lead_id"]
        cur.execute("UPDATE sales_leads SET status = 'Won' WHERE id = %s", (lead_id,))


# ---------------------------------------------------------------- delete
@sales_bp.delete("/api/<resource>/<int:record_id>")
@sales_required("manager", "admin")
def delete_record(resource, record_id):
    cfg = get_cfg(resource)
    if not cfg:
        return err("Not found.", 404)
    try:
        with db_cursor(commit=True) as cur:
            cur.execute(f"DELETE FROM {cfg['table']} WHERE id = %s", (record_id,))
            if cur.rowcount == 0:
                return err("Record not found.", 404)
        return jsonify({"message": "Deleted."})
    except Error:
        return err("Could not delete. Check the database connection.", 500)


# ---------------------------------------------------------------- enquiry -> lead
@sales_bp.post("/api/enquiries/<int:enquiry_id>/convert")
@sales_required()
def convert_enquiry(enquiry_id):
    try:
        with db_cursor(commit=True) as cur:
            extra, extra_params = scope_sql("")
            cur.execute(f"SELECT * FROM sales_enquiries WHERE id = %s{extra}", [enquiry_id] + extra_params)
            enquiry = cur.fetchone()
            if not enquiry:
                return err("Enquiry not found.", 404)
            if enquiry["lead_id"]:
                return err("This enquiry is already converted to a lead.")
            cur.execute(
                """INSERT INTO sales_leads (full_name, email, phone, source, status, property_interest,
                                            notes, assigned_to, created_by)
                   VALUES (%s, %s, %s, %s, 'New', %s, %s, %s, %s)""",
                (enquiry["customer_name"], enquiry["email"], enquiry["phone"], enquiry["source"],
                 enquiry["property_interest"], enquiry["message"], enquiry["assigned_to"], session["user_id"]),
            )
            lead_id = cur.lastrowid
            cur.execute("UPDATE sales_enquiries SET status = 'Converted', lead_id = %s WHERE id = %s", (lead_id, enquiry_id))
        return jsonify({"message": "Converted to a lead.", "lead_id": lead_id})
    except Error:
        return err("Could not convert the enquiry.", 500)


# ---------------------------------------------------------------- team list
@sales_bp.get("/api/agents")
@sales_required()
def list_agents():
    role = current_role()
    try:
        with db_cursor() as cur:
            if role == "agent":
                cur.execute("SELECT id, full_name FROM users WHERE id = %s", (session["user_id"],))
            else:
                marks = ", ".join(["%s"] * len(AGENT_ROLES))
                cur.execute(f"SELECT id, full_name FROM users WHERE role IN ({marks}) ORDER BY full_name", AGENT_ROLES)
            return jsonify(cur.fetchall())
    except Error:
        return err("Could not load the team.", 500)


# ---------------------------------------------------------------- dashboard
@sales_bp.get("/api/dashboard")
@sales_required()
def dashboard_data():
    # Dashboard KPI tables are queried without aliases, so use an unqualified column.
    sc, scp = scope_sql("")
    def one(cur, sql, extra=()):
        cur.execute(sql, list(extra) + scp)
        return list(cur.fetchone().values())[0] or 0
    try:
        with db_cursor() as cur:
            total = one(cur, f"SELECT COUNT(*) FROM sales_leads WHERE 1=1{sc}")
            won = one(cur, f"SELECT COUNT(*) FROM sales_leads WHERE status = 'Won'{sc}")
            stats = {
                "total_leads": total,
                "new_this_week": one(cur, f"SELECT COUNT(*) FROM sales_leads WHERE created_at >= NOW() - INTERVAL 7 DAY{sc}"),
                "hot_leads": one(cur, f"SELECT COUNT(*) FROM sales_leads WHERE priority = 'Hot' AND status NOT IN ('Won','Lost'){sc}"),
                "won": won,
                "conversion": round(won * 100 / total, 1) if total else 0,
                "followups_today": one(cur, f"SELECT COUNT(*) FROM sales_followups WHERE status = 'Pending' AND DATE(due_at) = CURDATE(){sc}"),
                "followups_overdue": one(cur, f"SELECT COUNT(*) FROM sales_followups WHERE status = 'Pending' AND due_at < NOW(){sc}"),
                "visits_upcoming": one(cur, f"SELECT COUNT(*) FROM sales_site_visits WHERE status = 'Scheduled' AND visit_at >= NOW() AND visit_at < NOW() + INTERVAL 7 DAY{sc}"),
                "open_quotes": one(cur, f"SELECT COUNT(*) FROM sales_quotations WHERE status IN ('Draft','Sent'){sc}"),
                "pending_bookings": one(cur, f"SELECT COUNT(*) FROM sales_bookings WHERE status = 'Pending'{sc}"),
                "booking_value": float(one(cur, f"SELECT SUM(booking_amount) FROM sales_bookings WHERE status = 'Approved'{sc}")),
                "unassigned": one(cur, "SELECT COUNT(*) FROM sales_leads WHERE assigned_to IS NULL") if is_manager(current_role()) else 0,
            }
            cur.execute(f"SELECT status, COUNT(*) AS count FROM sales_leads WHERE 1=1{sc} GROUP BY status", scp)
            counts = {r["status"]: r["count"] for r in cur.fetchall()}
            funnel = [{"status": s, "count": counts.get(s, 0)} for s in LEAD_STATUS]
            cur.execute(
                f"""SELECT f.id, f.due_at, f.type, l.full_name AS lead_name FROM sales_followups f
                    JOIN sales_leads l ON l.id = f.lead_id
                    WHERE f.status = 'Pending' AND f.due_at < CURDATE() + INTERVAL 1 DAY{sc.replace('assigned_to', 'f.assigned_to')}
                    ORDER BY f.due_at LIMIT 6""", scp)
            todays = [clean(r) for r in cur.fetchall()]
            cur.execute(
                f"""SELECT v.id, v.visit_at, v.property_title, l.full_name AS lead_name FROM sales_site_visits v
                    JOIN sales_leads l ON l.id = v.lead_id
                    WHERE v.status = 'Scheduled' AND v.visit_at >= NOW(){sc.replace('assigned_to', 'v.assigned_to')}
                    ORDER BY v.visit_at LIMIT 6""", scp)
            visits = [clean(r) for r in cur.fetchall()]
            cur.execute(f"SELECT id, full_name, status, priority, property_interest, created_at FROM sales_leads WHERE 1=1{sc} ORDER BY created_at DESC LIMIT 6", scp)
            recent = [clean(r) for r in cur.fetchall()]
        return jsonify({"stats": stats, "funnel": funnel, "followups": todays, "visits": visits, "recent_leads": recent})
    except Error:
        return err("Could not load the dashboard.", 500)


# ---------------------------------------------------------------- reports + team performance
def agent_performance(cur, since, only_user=None):
    marks = ", ".join(["%s"] * len(AGENT_ROLES))
    sql = f"""
        SELECT u.id, u.full_name,
          (SELECT COUNT(*) FROM sales_leads l WHERE l.assigned_to = u.id AND l.created_at >= %s) AS leads,
          (SELECT COUNT(*) FROM sales_leads l WHERE l.assigned_to = u.id AND l.status = 'Won' AND l.created_at >= %s) AS won,
          (SELECT COUNT(*) FROM sales_followups f WHERE f.assigned_to = u.id AND f.status = 'Pending') AS pending_followups,
          (SELECT COUNT(*) FROM sales_site_visits v WHERE v.assigned_to = u.id AND v.status = 'Completed' AND v.visit_at >= %s) AS visits_done,
          (SELECT COALESCE(SUM(b.booking_amount), 0) FROM sales_bookings b WHERE b.assigned_to = u.id AND b.status = 'Approved' AND b.created_at >= %s) AS booking_value
        FROM users u WHERE u.role IN ({marks})"""
    params = [since] * 4 + list(AGENT_ROLES)
    if only_user:
        sql += " AND u.id = %s"
        params.append(only_user)
    cur.execute(sql + " ORDER BY booking_value DESC, won DESC", params)
    rows = []
    for r in cur.fetchall():
        r = clean(r)
        r["conversion"] = round(r["won"] * 100 / r["leads"], 1) if r["leads"] else 0
        rows.append(r)
    return rows


@sales_bp.get("/api/reports")
@sales_required()
def reports_data():
    days = request.args.get("days", "90")
    days = int(days) if days.isdigit() and 1 <= int(days) <= 730 else 90
    since = datetime.now() - timedelta(days=days)
    sc, scp = scope_sql("")
    role = current_role()
    try:
        with db_cursor() as cur:
            cur.execute(f"""SELECT source, COUNT(*) AS leads, SUM(status = 'Won') AS won
                            FROM sales_leads WHERE created_at >= %s{sc} GROUP BY source ORDER BY leads DESC""", [since] + scp)
            by_source = [{"source": r["source"], "leads": r["leads"], "won": int(r["won"] or 0)} for r in cur.fetchall()]
            cur.execute(f"SELECT status, COUNT(*) AS count FROM sales_leads WHERE created_at >= %s{sc} GROUP BY status", [since] + scp)
            counts = {r["status"]: r["count"] for r in cur.fetchall()}
            funnel = [{"status": s, "count": counts.get(s, 0)} for s in LEAD_STATUS]
            month_start = (date.today().replace(day=1) - timedelta(days=150)).replace(day=1)
            cur.execute(f"""SELECT CONCAT(YEAR(created_at), '-', LPAD(MONTH(created_at), 2, '0')) AS month, COUNT(*) AS leads
                            FROM sales_leads WHERE created_at >= %s{sc} GROUP BY month ORDER BY month""", [month_start] + scp)
            leads_by_month = {r["month"]: r["leads"] for r in cur.fetchall()}
            cur.execute(f"""SELECT CONCAT(YEAR(created_at), '-', LPAD(MONTH(created_at), 2, '0')) AS month, SUM(booking_amount) AS value
                            FROM sales_bookings WHERE status = 'Approved' AND created_at >= %s{sc} GROUP BY month ORDER BY month""", [month_start] + scp)
            value_by_month = {r["month"]: float(r["value"] or 0) for r in cur.fetchall()}
            months = sorted(set(leads_by_month) | set(value_by_month))
            monthly = [{"month": m, "leads": leads_by_month.get(m, 0), "booking_value": value_by_month.get(m, 0)} for m in months]
            agents = agent_performance(cur, since, None if is_manager(role) else session["user_id"])
            total = sum(counts.values())
            summary = {"leads": total, "won": counts.get("Won", 0),
                       "conversion": round(counts.get("Won", 0) * 100 / total, 1) if total else 0,
                       "booking_value": sum(a["booking_value"] for a in agents)}
        return jsonify({"days": days, "summary": summary, "by_source": by_source, "funnel": funnel,
                        "monthly": monthly, "agents": agents})
    except Error:
        return err("Could not load reports.", 500)


@sales_bp.get("/api/team")
@sales_required("manager", "admin")
def team_data():
    since = datetime.now() - timedelta(days=90)
    try:
        with db_cursor() as cur:
            agents = agent_performance(cur, since)
            cur.execute("""SELECT id, full_name, phone, source, priority, property_interest, created_at
                           FROM sales_leads WHERE assigned_to IS NULL AND status NOT IN ('Won','Lost')
                           ORDER BY created_at DESC LIMIT 50""")
            unassigned = [clean(r) for r in cur.fetchall()]
        return jsonify({"agents": agents, "unassigned": unassigned})
    except Error:
        return err("Could not load the team view.", 500)


@sales_bp.get("/api/leads/export")
@sales_required()
def export_leads():
    sc, scp = scope_sql()
    try:
        with db_cursor() as cur:
            cur.execute(f"""SELECT t.id, t.full_name, t.phone, t.email, t.city, t.source, t.status, t.priority,
                                   t.budget, t.property_interest, u.full_name AS assigned_to, t.created_at
                            FROM sales_leads t LEFT JOIN users u ON u.id = t.assigned_to
                            WHERE 1=1{sc} ORDER BY t.created_at DESC""", scp)
            rows = cur.fetchall()
    except Error:
        return err("Could not export leads.", 500)
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(["ID", "Name", "Phone", "Email", "City", "Source", "Status", "Priority", "Budget",
                     "Property interest", "Assigned to", "Created"])
    def safe(value):
        """Stops spreadsheet formula injection (cells starting with = + - @)."""
        if value is None:
            return ""
        return "'" + value if isinstance(value, str) and value[:1] in ("=", "+", "-", "@") else value

    for r in rows:
        r = clean(r)
        phone = r.pop("phone")                      # validated as +91 and 10 digits, safe as is
        values = [safe(v) for v in r.values()]
        values.insert(2, phone)
        writer.writerow(values)
    return Response(buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=sales_leads.csv"})
