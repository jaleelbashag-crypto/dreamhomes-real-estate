"""HTML pages of the Sales Portal. The data comes from api.py through fetch() in sales.js."""
from flask import redirect, render_template, session, url_for

from . import sales_bp
from .guards import current_role, sales_required

LIST_PAGES = {
    "leads": "Leads",
    "enquiries": "Customer enquiries",
    "followups": "Follow-ups",
    "visits": "Site visits",
    "quotations": "Quotations",
    "bookings": "Booking requests",
}


@sales_bp.context_processor
def inject_user():
    role = current_role()
    return {
        "user_name": session.get("user_name", "User"),
        "role_key": role,
        "role_label": {"admin": "Admin", "manager": "Sales Manager", "agent": "Sales Executive"}.get(role, ""),
    }


@sales_bp.get("/")
@sales_required()
def index():
    return redirect(url_for("sales.dashboard"))


@sales_bp.get("/dashboard")
@sales_required()
def dashboard():
    return render_template("sales/dashboard.html", page="dashboard", title="Sales dashboard")


@sales_bp.get("/manager")
@sales_required("manager", "admin")
def manager_workspace():
    return render_template("sales/manager.html", page="manager", title="Sales Manager workspace")


@sales_bp.get("/workspace")
@sales_required("agent")
def executive_workspace():
    return render_template("sales/workspace.html", page="workspace", title="My workspace")


@sales_bp.get("/leads")
@sales_required()
def leads():
    return render_template("sales/list.html", page="leads", title=LIST_PAGES["leads"])


@sales_bp.get("/enquiries")
@sales_required()
def enquiries():
    return render_template("sales/list.html", page="enquiries", title=LIST_PAGES["enquiries"])


@sales_bp.get("/followups")
@sales_required()
def followups():
    return render_template("sales/list.html", page="followups", title=LIST_PAGES["followups"])


@sales_bp.get("/site-visits")
@sales_required()
def site_visits():
    return render_template("sales/list.html", page="visits", title=LIST_PAGES["visits"])


@sales_bp.get("/quotations")
@sales_required()
def quotations():
    return render_template("sales/list.html", page="quotations", title=LIST_PAGES["quotations"])


@sales_bp.get("/bookings")
@sales_required()
def bookings():
    return render_template("sales/list.html", page="bookings", title=LIST_PAGES["bookings"])


@sales_bp.get("/reports")
@sales_required()
def reports():
    return render_template("sales/reports.html", page="reports", title="Sales performance reports")
