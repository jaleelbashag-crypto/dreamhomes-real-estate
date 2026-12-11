"""Login + role checks for every Sales Portal route.

Expected session keys (set by the login module):
    session["user_id"], session["user_name"], session["role"]
Role names accepted (case-insensitive): Admin, Sales Manager, Sales Agent / Sales Executive.
"""
from functools import wraps

from flask import current_app, jsonify, redirect, render_template, request, session, url_for

from .db import db_cursor

ROLE_MAP = {
    "admin": "admin",
    "sales manager": "manager",
    "manager": "manager",
    "sales agent": "agent",
    "sales executive": "agent",
    "agent": "agent",
}


def current_role():
    """Returns 'admin', 'manager', 'agent' or None (broker/customer/not signed in)."""
    raw = session.get("role")
    if raw is None and session.get("user_id"):
        # Login module did not store the role in the session, so read it from the users table.
        try:
            with db_cursor() as cur:
                cur.execute("SELECT role FROM users WHERE id = %s", (session["user_id"],))
                row = cur.fetchone()
                raw = row["role"] if row else None
                if raw:
                    session["role"] = raw
        except Exception:
            raw = None
    return ROLE_MAP.get(str(raw or "").strip().lower().replace("_", " "))


def is_manager(role):
    return role in ("manager", "admin")


def sales_required(*allowed):
    """Protects a route. allowed = optional list of roles, e.g. sales_required('manager', 'admin')."""
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            is_api = "/api/" in request.path
            if not session.get("user_id"):
                if is_api:
                    return jsonify({"error": "Please log in to continue."}), 401
                login_endpoint = current_app.config.get("SALES_LOGIN_ENDPOINT", "login_page")
                return redirect(url_for(login_endpoint))
            role = current_role()
            if role is None or (allowed and role not in allowed):
                if is_api:
                    return jsonify({"error": "You do not have access to this action."}), 403
                return render_template("sales/403.html"), 403
            return view(*args, **kwargs)
        return wrapped
    return decorator
