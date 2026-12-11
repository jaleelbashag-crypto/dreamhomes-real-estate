import os
from datetime import date
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, flash, session, abort
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_db_connection

load_dotenv()

app = Flask(__name__)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "change-this-development-secret")

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("user_id"):
            flash("Please log in as an administrator.", "warning")
            return redirect(url_for("login"))
        if session.get("role") != "admin":
            abort(403)
        return view(*args, **kwargs)
    return wrapped

def query_db(sql, params=(), one=False):
    conn = get_db_connection()
    try:
        cur = conn.cursor(dictionary=True)
        cur.execute(sql, params)
        result = cur.fetchone() if one else cur.fetchall()
        return result
    finally:
        cur.close()
        conn.close()

def execute_db(sql, params=()):
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(sql, params)
        conn.commit()
        return cur.lastrowid
    except Exception:
        conn.rollback()
        raise
    finally:
        cur.close()
        conn.close()

@app.context_processor
def inject_globals():
    return {"current_user": session.get("full_name"), "current_role": session.get("role")}

@app.route("/")
def index():
    properties = query_db("""
        SELECT p.*, u.full_name AS owner_name
        FROM properties p LEFT JOIN users u ON p.created_by = u.user_id
        WHERE p.status = 'Available'
        ORDER BY p.created_at DESC LIMIT 6
    """)
    return render_template("index.html", properties=properties)

@app.route("/properties")
def properties():
    city = request.args.get("city", "").strip()
    property_type = request.args.get("type", "").strip()
    purpose = request.args.get("purpose", "").strip()
    min_price = request.args.get("min_price", "").strip()
    max_price = request.args.get("max_price", "").strip()

    sql = """SELECT * FROM properties WHERE status='Available'"""
    params = []
    if city:
        sql += " AND (city LIKE %s OR locality LIKE %s)"
        params.extend([f"%{city}%", f"%{city}%"])
    if property_type:
        sql += " AND property_type=%s"
        params.append(property_type)
    if purpose:
        sql += " AND purpose=%s"
        params.append(purpose)
    if min_price:
        try:
            sql += " AND price >= %s"
            params.append(float(min_price))
        except ValueError:
            flash("Minimum price must be a number.", "warning")
    if max_price:
        try:
            sql += " AND price <= %s"
            params.append(float(max_price))
        except ValueError:
            flash("Maximum price must be a number.", "warning")
    sql += " ORDER BY created_at DESC"
    results = query_db(sql, tuple(params))
    return render_template("properties.html", properties=results,
                           filters={"city": city, "type": property_type, "purpose": purpose,
                                    "min_price": min_price, "max_price": max_price})

@app.route("/property/<int:property_id>")
def property_detail(property_id):
    prop = query_db("SELECT * FROM properties WHERE property_id=%s", (property_id,), one=True)
    if not prop:
        abort(404)
    images = query_db("SELECT * FROM property_images WHERE property_id=%s ORDER BY image_id", (property_id,))
    return render_template("property_details.html", property=prop, images=images)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        phone = request.form.get("phone", "").strip()
        password = request.form.get("password", "")
        confirm = request.form.get("confirm_password", "")
        if not full_name or not email or not password:
            flash("Name, email and password are required.", "danger")
        elif password != confirm:
            flash("Passwords do not match.", "danger")
        elif len(password) < 8:
            flash("Password must contain at least 8 characters.", "danger")
        else:
            try:
                execute_db("""INSERT INTO users (full_name,email,phone,password_hash,role)
                               VALUES (%s,%s,%s,%s,'customer')""",
                            (full_name, email, phone, generate_password_hash(password)))
                flash("Account created. Please log in.", "success")
                return redirect(url_for("login"))
            except Exception:
                flash("That email may already be registered. Please try another.", "danger")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = query_db("SELECT * FROM users WHERE email=%s", (email,), one=True)
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["user_id"]
            session["full_name"] = user["full_name"]
            session["role"] = user["role"]
            next_url = request.args.get("next")
            return redirect(next_url if next_url and next_url.startswith("/") else url_for("admin_dashboard" if user["role"] == "admin" else "index"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "success")
    return redirect(url_for("index"))

@app.route("/booking/<int:property_id>", methods=["POST"])
@login_required
def book_visit(property_id):
    prop = query_db("SELECT property_id FROM properties WHERE property_id=%s AND status='Available'",
                    (property_id,), one=True)
    if not prop:
        abort(404)
    visit_date = request.form.get("visit_date", "")
    visit_time = request.form.get("visit_time", "")
    message = request.form.get("message", "").strip()
    try:
        if date.fromisoformat(visit_date) < date.today():
            raise ValueError
        execute_db("""INSERT INTO bookings (user_id,property_id,visit_date,visit_time,message)
                      VALUES (%s,%s,%s,%s,%s)""",
                   (session["user_id"], property_id, visit_date, visit_time, message))
        flash("Your visit request has been submitted.", "success")
    except ValueError:
        flash("Please choose a valid future date.", "danger")
    return redirect(url_for("property_detail", property_id=property_id))

@app.route("/wishlist")
@login_required
def wishlist():
    items = query_db("""SELECT p.* FROM wishlist w JOIN properties p ON p.property_id=w.property_id
                        WHERE w.user_id=%s ORDER BY w.created_at DESC""", (session["user_id"],))
    return render_template("wishlist.html", properties=items)

@app.route("/wishlist/add/<int:property_id>", methods=["POST"])
@login_required
def add_wishlist(property_id):
    try:
        execute_db("INSERT INTO wishlist (user_id,property_id) VALUES (%s,%s)",
                   (session["user_id"], property_id))
        flash("Property saved to your wishlist.", "success")
    except Exception:
        flash("This property is already in your wishlist.", "info")
    return redirect(url_for("property_detail", property_id=property_id))

@app.route("/wishlist/remove/<int:property_id>", methods=["POST"])
@login_required
def remove_wishlist(property_id):
    execute_db("DELETE FROM wishlist WHERE user_id=%s AND property_id=%s",
               (session["user_id"], property_id))
    flash("Property removed from wishlist.", "success")
    return redirect(url_for("wishlist"))

@app.route("/enquiry", methods=["POST"])
def enquiry():
    name = request.form.get("name", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    message = request.form.get("message", "").strip()
    property_id = request.form.get("property_id") or None
    if not name or not email or not message:
        flash("Please provide your name, email and message.", "danger")
    else:
        execute_db("""INSERT INTO enquiries (user_id,property_id,name,email,phone,message)
                      VALUES (%s,%s,%s,%s,%s,%s)""",
                   (session.get("user_id"), property_id, name, email, phone, message))
        flash("Thank you. Your enquiry has been sent.", "success")
    return redirect(request.referrer or url_for("index"))

@app.route("/admin")
@admin_required
def admin_dashboard():
    stats = {
        "users": query_db("SELECT COUNT(*) AS n FROM users", one=True)["n"],
        "properties": query_db("SELECT COUNT(*) AS n FROM properties", one=True)["n"],
        "bookings": query_db("SELECT COUNT(*) AS n FROM bookings", one=True)["n"],
        "enquiries": query_db("SELECT COUNT(*) AS n FROM enquiries", one=True)["n"]
    }
    props = query_db("SELECT * FROM properties ORDER BY created_at DESC LIMIT 10")
    bookings = query_db("""SELECT b.*, u.full_name, p.title FROM bookings b
                           JOIN users u ON b.user_id=u.user_id
                           JOIN properties p ON b.property_id=p.property_id
                           ORDER BY b.created_at DESC LIMIT 10""")
    return render_template("admin_dashboard.html", stats=stats, properties=props, bookings=bookings)

@app.route("/admin/properties/new", methods=["GET", "POST"])
@admin_required
def add_property():
    if request.method == "POST":
        fields = [request.form.get(k, "").strip() for k in
                  ["title", "description", "property_type", "purpose", "price", "bedrooms",
                   "bathrooms", "area_sqft", "city", "locality", "address", "image_url"]]
        title, description, ptype, purpose, price, beds, baths, area, city, locality, address, image = fields
        try:
            if not title or not city or float(price) <= 0:
                raise ValueError
            execute_db("""INSERT INTO properties
                (title,description,property_type,purpose,price,bedrooms,bathrooms,area_sqft,
                 city,locality,address,image_url,created_by)
                VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
                (title, description, ptype, purpose, price, beds or 0, baths or 0, area or None,
                 city, locality, address, image, session["user_id"]))
            flash("Property added successfully.", "success")
            return redirect(url_for("admin_dashboard"))
        except (ValueError, TypeError):
            flash("Enter a valid title, city and positive price.", "danger")
    return render_template("property_form.html")

@app.route("/admin/properties/<int:property_id>/delete", methods=["POST"])
@admin_required
def delete_property(property_id):
    execute_db("DELETE FROM properties WHERE property_id=%s", (property_id,))
    flash("Property deleted.", "success")
    return redirect(url_for("admin_dashboard"))

@app.route("/admin/bookings/<int:booking_id>/status", methods=["POST"])
@admin_required
def update_booking(booking_id):
    status = request.form.get("status")
    if status not in {"Pending", "Approved", "Rejected", "Completed", "Cancelled"}:
        abort(400)
    execute_db("UPDATE bookings SET status=%s WHERE booking_id=%s", (status, booking_id))
    flash("Booking status updated.", "success")
    return redirect(url_for("admin_dashboard"))

@app.errorhandler(403)
def forbidden(_):
    return render_template("error.html", code=403, message="You do not have permission to view this page."), 403

@app.errorhandler(404)
def not_found(_):
    return render_template("error.html", code=404, message="The page or property could not be found."), 404

if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "true").lower() == "true")
