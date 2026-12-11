"""STANDALONE TEST SERVER for the Sales Portal module.

You only need this file while building and testing your module alone.
After the team merges, the main app already has login/logout, so you only keep:

    from sales_portal import sales_bp
    app.register_blueprint(sales_bp)
"""
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from mysql.connector import Error
from werkzeug.security import check_password_hash

from sales_portal import sales_bp
from sales_portal.db import db_cursor

load_dotenv()

app = Flask(__name__)
app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-this-secret-before-deployment"),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("COOKIE_SECURE", "false").lower() == "true",
    PERMANENT_SESSION_LIFETIME=60 * 60 * 8,
    SALES_LOGIN_ENDPOINT="login_page",      # where the portal sends signed-out visitors
)
app.register_blueprint(sales_bp)


@app.route("/")
def index():
    return redirect(url_for("sales.dashboard") if session.get("user_id") else url_for("login_page"))


@app.route("/login")
def login_page():
    return render_template("dev_login.html")


@app.post("/api/login")
def login():
    data = request.get_json(silent=True) or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    if not email or not password:
        return jsonify({"error": "Email and password are required."}), 400
    try:
        with db_cursor() as cur:
            cur.execute("SELECT id, full_name, role, password_hash FROM users WHERE email = %s", (email,))
            user = cur.fetchone()
    except Error:
        return jsonify({"error": "Could not connect to the database. Check your .env settings."}), 500
    if not user or not check_password_hash(user["password_hash"], password):
        return jsonify({"error": "Incorrect email or password."}), 401
    session.clear()
    session.permanent = True
    session["user_id"] = user["id"]
    session["user_name"] = user["full_name"]
    session["role"] = user["role"]          # <-- the one extra line the auth module must add
    return jsonify({"message": "Login successful.", "redirect": url_for("sales.dashboard")})


@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify({"message": "Logged out.", "redirect": url_for("login_page")})


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "true").lower() == "true")
