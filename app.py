from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import date

app = Flask(__name__)
app.secret_key = "prime_estates_secure_secret_key"

# Mee AWS RDS or Local MySQL details ikkada ivvandi
DB_CONFIG = {
    "host": "localhost",
    "user": "root",
    "password": "root1234",
    "database": "real_estate_portal"
}

def get_db_connection():
    return mysql.connector.connect(**DB_CONFIG)

# Role-Based Access Decorator
def role_required(allowed_role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if "user_id" not in session:
                flash("Please login to continue.", "warning")
                return redirect(url_for("customer_login"))
            if session.get("role") != allowed_role:
                flash("Unauthorized access for your account role.", "danger")
                return redirect(url_for("broker_dashboard" if session.get("role") == "broker" else "customer_dashboard"))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Login Required Decorator (Common for Profile)
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please login to access this page.", "warning")
            return redirect(url_for("customer_login"))
        return f(*args, **kwargs)
    return decorated_function

# Demo kosam kotha customer ki sample property & payment data create chestundi
def seed_sample_customer_data(cursor, customer_id):
    cursor.execute("""
        INSERT INTO bookings (customer_id, property_name, unit_number, location, total_amount, booking_status, registration_status, booking_date)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, (customer_id, "Skyline Luxury Residency", "Tower B - Flat 402", "Gachibowli, Hyderabad", 8500000.00, "Registered", "Documents Verified", date.today()))
    booking_id = cursor.lastrowid

    payments_data = [
        (booking_id, customer_id, "Booking Token Advance (10%)", 850000.00, "2026-10-15", "Paid", "RCP-2026-8841", "2026-10-14"),
        (booking_id, customer_id, "Agreement & Allotment (20%)", 1700000.00, "2026-11-20", "Paid", "RCP-2026-9104", "2026-11-19"),
        (booking_id, customer_id, "Construction Milestone (30%)", 2550000.00, "2027-01-15", "Pending", None, None),
    ]
    cursor.executemany("""
        INSERT INTO payments (booking_id, customer_id, installment_name, amount, due_date, payment_status, receipt_number, paid_date)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    """, payments_data)

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("broker_dashboard" if session.get("role") == "broker" else "customer_dashboard"))
    return redirect(url_for("customer_login"))

# 1. Registration Route (Customer / Broker Role Dropdown)
@app.route("/customer/register", methods=["GET", "POST"])
def customer_register():
    if request.method == "POST":
        role = request.form.get("role", "customer").strip().lower()
        full_name = request.form.get("full_name").strip()
        email = request.form.get("email").strip().lower()
        phone = request.form.get("phone").strip()
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")
        address = request.form.get("address", "").strip()
        pan_aadhar = request.form.get("pan_aadhar", "").strip()
        rera_license = request.form.get("rera_license", "").strip() if role == "broker" else None

        if password != confirm_password:
            flash("Passwords do not match!", "danger")
            return redirect(url_for("customer_register"))

        # Broker ki Admin Approval mandatory ('Pending'), Customer ki direct 'Approved'
        approval_status = "Pending" if role == "broker" else "Approved"
        hashed_pw = generate_password_hash(password, method="pbkdf2:sha256")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        try:
            cursor.execute("SELECT user_id FROM users WHERE email = %s", (email,))
            if cursor.fetchone():
                flash("Email is already registered. Please login.", "warning")
                return redirect(url_for("customer_login"))

            cursor.execute("""
                INSERT INTO users (role, full_name, email, phone, password_hash, address, pan_aadhar, rera_license, approval_status)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (role, full_name, email, phone, hashed_pw, address, pan_aadhar, rera_license, approval_status))
            new_user_id = cursor.lastrowid

            if role == "customer":
                seed_sample_customer_data(cursor, new_user_id)
                conn.commit()
                flash("Customer registration successful! You can login now.", "success")
            else:
                conn.commit()
                flash("Broker registration submitted! You can access your Broker Dashboard once Admin approves your account.", "info")

            return redirect(url_for("customer_login"))
        except Exception as e:
            conn.rollback()
            flash(f"Registration error: {str(e)}", "danger")
        finally:
            cursor.close()
            conn.close()

    return render_template("register.html")

# 2. Login Interface Route (Role & Admin Approval Check)
@app.route("/customer/login", methods=["GET", "POST"])
def customer_login():
    if request.method == "POST":
        email = request.form.get("email").strip().lower()
        password = request.form.get("password")

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()

        if user and check_password_hash(user["password_hash"], password):
            # Broker Approval Check
            if user["role"] == "broker":
                if user["approval_status"] == "Pending":
                    flash("Your Broker account is still pending Admin approval. Please wait for verification.", "warning")
                    return redirect(url_for("customer_login"))
                elif user["approval_status"] == "Rejected":
                    flash("Your Broker registration was rejected by Admin. Contact support.", "danger")
                    return redirect(url_for("customer_login"))

            # Set Session
            session["user_id"] = user["user_id"]
            session["user_name"] = user["full_name"]
            session["role"] = user["role"]

            flash(f"Welcome back, {user['full_name']}!", "success")
            if user["role"] == "broker":
                return redirect(url_for("broker_dashboard"))
            return redirect(url_for("customer_dashboard"))
        else:
            flash("Invalid email or password.", "danger")

    return render_template("login.html")

# 3. Forgot Password Route
@app.route("/customer/forgot-password", methods=["GET", "POST"])
def forgot_password():
    if request.method == "POST":
        email = request.form.get("email").strip().lower()
        phone = request.form.get("phone").strip()
        new_password = request.form.get("new_password")
        confirm_password = request.form.get("confirm_password")

        if new_password != confirm_password:
            flash("New passwords do not match!", "danger")
            return redirect(url_for("forgot_password"))

        conn = get_db_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT user_id FROM users WHERE email = %s AND phone = %s", (email, phone))
        user = cursor.fetchone()

        if user:
            new_hash = generate_password_hash(new_password, method="pbkdf2:sha256")
            cursor.execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (new_hash, user["user_id"]))
            conn.commit()
            cursor.close()
            conn.close()
            flash("Password reset successful! Please login with your new password.", "success")
            return redirect(url_for("customer_login"))
        else:
            cursor.close()
            conn.close()
            flash("No account found matching that Email and Registered Phone Number.", "danger")

    return render_template("forgot_password.html")

# 4. Customer Dashboard Route
@app.route("/customer/dashboard", methods=["GET", "POST"])
@role_required("customer")
def customer_dashboard():
    customer_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    # New Service Request Submission
    if request.method == "POST":
        category = request.form.get("category")
        subject = request.form.get("subject").strip()
        description = request.form.get("description").strip()

        cursor.execute("""
            INSERT INTO service_requests (customer_id, category, subject, description)
            VALUES (%s, %s, %s, %s)
        """, (customer_id, category, subject, description))
        conn.commit()
        flash("Service request raised successfully!", "success")
        return redirect(url_for("customer_dashboard"))

    cursor.execute("SELECT * FROM bookings WHERE customer_id = %s ORDER BY booking_date DESC", (customer_id,))
    bookings = cursor.fetchall()

    cursor.execute("""
        SELECT p.*, b.property_name, b.unit_number
        FROM payments p
        JOIN bookings b ON p.booking_id = b.booking_id
        WHERE p.customer_id = %s
        ORDER BY p.due_date ASC
    """, (customer_id,))
    payments = cursor.fetchall()

    cursor.execute("SELECT * FROM service_requests WHERE customer_id = %s ORDER BY created_at DESC", (customer_id,))
    service_requests = cursor.fetchall()

    total_paid = sum(p["amount"] for p in payments if p["payment_status"] == "Paid")
    total_pending = sum(p["amount"] for p in payments if p["payment_status"] != "Paid")

    cursor.close()
    conn.close()

    return render_template(
        "customer_dashboard.html",
        bookings=bookings,
        payments=payments,
        service_requests=service_requests,
        total_paid=total_paid,
        total_pending=total_pending
    )

# 5. Broker Dashboard Route (Approved Brokers Only)
@app.route("/broker/dashboard")
@role_required("broker")
def broker_dashboard():
    broker_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    cursor.execute("""
        SELECT b.*, u.full_name AS client_name, u.phone AS client_phone, u.email AS client_email
        FROM bookings b
        JOIN users u ON b.customer_id = u.user_id
        WHERE b.broker_id = %s
        ORDER BY b.booking_date DESC
    """, (broker_id,))
    assigned_deals = cursor.fetchall()

    total_sales = sum(d["total_amount"] for d in assigned_deals)
    total_commission = sum(d["broker_commission"] for d in assigned_deals)

    cursor.close()
    conn.close()

    return render_template(
        "broker_dashboard.html",
        assigned_deals=assigned_deals,
        total_sales=total_sales,
        total_commission=total_commission
    )

# 6. Profile Management Route (Both Customer & Broker)
@app.route("/customer/profile", methods=["GET", "POST"])
@login_required
def customer_profile():
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor(dictionary=True)

    if request.method == "POST":
        action = request.form.get("action")

        if action == "update_profile":
            full_name = request.form.get("full_name").strip()
            phone = request.form.get("phone").strip()
            address = request.form.get("address").strip()
            pan_aadhar = request.form.get("pan_aadhar").strip()

            cursor.execute("""
                UPDATE users
                SET full_name = %s, phone = %s, address = %s, pan_aadhar = %s
                WHERE user_id = %s
            """, (full_name, phone, address, pan_aadhar, user_id))
            conn.commit()
            session["user_name"] = full_name
            flash("Profile updated successfully!", "success")

        elif action == "change_password":
            current_pw = request.form.get("current_password")
            new_pw = request.form.get("new_password")

            cursor.execute("SELECT password_hash FROM users WHERE user_id = %s", (user_id,))
            user = cursor.fetchone()

            if user and check_password_hash(user["password_hash"], current_pw):
                new_hash = generate_password_hash(new_pw, method="pbkdf2:sha256")
                cursor.execute("UPDATE users SET password_hash = %s WHERE user_id = %s", (new_hash, user_id))
                conn.commit()
                flash("Password changed securely!", "success")
            else:
                flash("Current password is incorrect.", "danger")

        return redirect(url_for("customer_profile"))

    cursor.execute("SELECT * FROM users WHERE user_id = %s", (user_id,))
    user = cursor.fetchone()
    cursor.close()
    conn.close()

    return render_template("profile.html", user=user)

@app.route("/customer/logout")
def customer_logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("customer_login"))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)