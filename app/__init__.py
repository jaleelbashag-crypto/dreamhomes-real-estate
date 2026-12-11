
from datetime import date, datetime

from flask import (
    Flask,
    abort,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)


def create_app():
    app = Flask(__name__)
    app.config["SECRET_KEY"] = "change-this-development-key"

    # Temporary in-memory user storage.
    users = []

    # Activity log starts empty.
    activity_logs = []

    roles = {
        "super_admin": "Super Admin",
        "company_admin": "Company Admin",
        "sales_manager": "Sales Manager",
        "sales_executive": "Sales Executive",
        "accounts_executive": "Accounts Executive",
        "documentation_executive": "Documentation Executive",
        "site_coordinator": "Site Coordinator",
        "broker": "Broker",
        "customer": "Customer",
    }

    departments = [
        "Administration",
        "Sales",
        "Accounts",
        "Documentation",
        "Operations",
        "Broker Relations",
        "Customer Relations",
    ]

    portals = ["admin", "employee", "sales", "broker", "customer"]
    statuses = ["active", "inactive"]

    employee_roles = [
        "sales_manager",
        "sales_executive",
        "accounts_executive",
        "documentation_executive",
        "site_coordinator",
    ]

    def find_user(user_id):
        user = next((u for u in users if u["id"] == user_id), None)
        if user is None:
            abort(404)
        return user

    def record_activity(action, details):
        activity_logs.insert(
            0,
            {
                "date": datetime.now().strftime("%Y-%m-%d %H:%M"),
                "action": action,
                "details": details,
            },
        )

    def generate_employee_id():
        existing_numbers = [
            int(user["employee_id"][3:])
            for user in users
            if user.get("employee_id", "").startswith("EMP")
            and user["employee_id"][3:].isdigit()
        ]

        next_number = max(existing_numbers, default=0) + 1
        return f"EMP{next_number:03d}"

    def validate_user_form(form, current_user_id=None):
        data = {
            "full_name": form.get("full_name", "").strip(),
            "email": form.get("email", "").strip().lower(),
            "phone": form.get("phone", "").strip(),
            "portal_type": form.get("portal_type", "").strip(),
            "role": form.get("role", "").strip(),
            "department": form.get("department", "").strip(),
            "designation": form.get("designation", "").strip(),
            "project": form.get("project", "").strip(),
            "reporting_manager": form.get("reporting_manager", "").strip(),
            "joining_date": form.get("joining_date", "").strip(),
            "status": form.get("status", "").strip(),
        }

        required_fields = {
            "full_name": "Full Name",
            "email": "Email Address",
            "phone": "Phone Number",
            "portal_type": "Portal Type",
            "role": "Role",
            "department": "Department",
            "designation": "Designation",
            "project": "Assigned Project",
            "reporting_manager": "Reporting Manager",
            "joining_date": "Joining Date",
            "status": "Account Status",
        }

        for field, label in required_fields.items():
            if not data[field]:
                return None, f"Please enter or select {label}."

        if len(data["full_name"]) < 3:
            return None, "Enter a full name with at least 3 characters."

        if (
            "@" not in data["email"]
            or "." not in data["email"].split("@")[-1]
        ):
            return None, "Enter a valid email address."

        if not data["phone"].isdigit() or len(data["phone"]) != 10:
            return None, "Enter a valid 10-digit phone number."

        if data["portal_type"] not in portals:
            return None, "Select a valid portal type."

        if data["role"] not in roles:
            return None, "Select a valid role."

        if data["department"] not in departments:
            return None, "Select a valid department."

        if data["status"] not in statuses:
            return None, "Select a valid account status."

        for existing in users:
            if (
                existing["email"] == data["email"]
                and existing["id"] != current_user_id
            ):
                return None, "That email address is already registered."

        try:
            date.fromisoformat(data["joining_date"])
        except ValueError:
            return None, "Enter a valid joining date."

        return data, None

    @app.route("/")
    def home():
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin")
    def admin_dashboard():
        total_users = len(users)
        active_users = sum(
            1 for user in users if user["status"] == "active"
        )
        inactive_users = total_users - active_users

        stats = {
            "total_users": total_users,
            "active_users": active_users,
            "inactive_users": inactive_users,
            "total_projects": len(
                {u["project"] for u in users if u["project"]}
            ),
        }

        return render_template(
            "admin/dashboard.html",
            stats=stats,
            recent_activities=activity_logs[:5],
        )

    @app.route("/admin/users")
    def user_management():
        search_query = request.args.get("q", "").strip().lower()
        status_filter = request.args.get("status", "all").lower()
        role_filter = request.args.get("role", "all").lower()

        filtered_users = users

        if search_query:
            filtered_users = [
                user for user in filtered_users
                if search_query in user.get("employee_id", "").lower()
                or search_query in user["full_name"].lower()
                or search_query in user["email"].lower()
            ]

        if status_filter in statuses:
            filtered_users = [
                user for user in filtered_users
                if user["status"] == status_filter
            ]

        if role_filter in roles:
            filtered_users = [
                user for user in filtered_users
                if user["role"] == role_filter
            ]

        return render_template(
            "admin/users.html",
            users=filtered_users,
            search_query=search_query,
            status_filter=status_filter,
            role_filter=role_filter,
            roles=roles,
        )

    # Projects overview page.
    @app.route("/admin/projects")
    def projects_page():
        project_summary = {}

        for user in users:
            project_name = user.get("project", "").strip()

            if not project_name:
                continue

            if project_name not in project_summary:
                project_summary[project_name] = {
                    "name": project_name,
                    "total_users": 0,
                    "active_users": 0,
                    "inactive_users": 0,
                }

            project_summary[project_name]["total_users"] += 1

            if user["status"] == "active":
                project_summary[project_name]["active_users"] += 1
            else:
                project_summary[project_name]["inactive_users"] += 1

        projects = sorted(
            project_summary.values(),
            key=lambda project: project["name"].lower()
        )

        return render_template(
            "admin/projects.html",
            projects=projects,
        )

    @app.route("/admin/users/add", methods=["GET", "POST"])
    def add_user():
        if request.method == "POST":
            data, error = validate_user_form(request.form)

            if error:
                flash(error, "error")
                return render_template(
                    "admin/add_user.html",
                    user=request.form,
                    roles=roles,
                    portals=portals,
                    departments=departments,
                )

            new_id = max((u["id"] for u in users), default=0) + 1
            data["id"] = new_id

            if data["role"] in employee_roles:
                data["employee_id"] = generate_employee_id()
            else:
                data["employee_id"] = ""

            data["created_at"] = date.today().isoformat()
            users.append(data)

            record_activity(
                "User created",
                f'{data["full_name"]} ({data["email"]}) was added.',
            )

            flash("User created successfully.", "success")
            return redirect(url_for("user_management"))

        return render_template(
            "admin/add_user.html",
            user={},
            roles=roles,
            portals=portals,
            departments=departments,
        )

    @app.route("/admin/users/<int:user_id>")
    def user_details(user_id):
        user = find_user(user_id)
        return render_template("admin/user_details.html", user=user)

    @app.route("/admin/users/<int:user_id>/edit", methods=["GET", "POST"])
    def edit_user(user_id):
        user = find_user(user_id)

        if request.method == "POST":
            data, error = validate_user_form(request.form, user_id)

            if error:
                flash(error, "error")
                return render_template(
                    "admin/edit_user.html",
                    user={**user, **request.form},
                    roles=roles,
                    portals=portals,
                    departments=departments,
                )

            if data["role"] in employee_roles:
                if user.get("employee_id"):
                    data["employee_id"] = user["employee_id"]
                else:
                    data["employee_id"] = generate_employee_id()
            else:
                data["employee_id"] = ""

            user.update(data)

            record_activity(
                "User updated",
                f'{user["full_name"]} ({user["email"]}) was updated.',
            )

            flash("User details updated successfully.", "success")
            return redirect(url_for("user_details", user_id=user_id))

        return render_template(
            "admin/edit_user.html",
            user=user,
            roles=roles,
            portals=portals,
            departments=departments,
        )

    @app.route(
        "/admin/users/<int:user_id>/toggle-status",
        methods=["POST"],
    )
    def toggle_user_status(user_id):
        user = find_user(user_id)

        if user["status"] == "active":
            user["status"] = "inactive"
            action = "deactivated"
        else:
            user["status"] = "active"
            action = "activated"

        record_activity(
            "User status changed",
            f'{user["full_name"]} was {action}.',
        )

        flash(f"User account {action} successfully.", "success")
        return redirect(request.referrer or url_for("user_management"))

    @app.route("/admin/activity")
    def activity_log():
        return render_template(
            "admin/activity.html",
            activities=activity_logs,
        )

    @app.route("/admin/roles")
    def roles_page():
        return render_template("admin/roles.html", roles=roles)
    
    # Assigned Leads and Bookings page.
    @app.route("/admin/assigned-leads-bookings")
    def assigned_leads_bookings():
        employees = []

        for user in users:
            if user["role"] in employee_roles:
                employee = user.copy()

                # Temporary demo values.
                employee["assigned_leads"] = 0
                employee["assigned_bookings"] = 0

                employees.append(employee)

        return render_template(
            "admin/assigned_leads_bookings.html",
            employees=employees
        )

    return app