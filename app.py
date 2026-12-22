
import os
import re
import hmac
import sqlite3
from functools import wraps
from datetime import date, datetime
from flask import (
    Flask, render_template, request, redirect,
    url_for, flash, session
)

app = Flask(__name__)
app.secret_key = os.getenv("SECRET_KEY", "vennela-local-demo-secret")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "hospital.db")


def init_db():
    with sqlite3.connect(DATABASE) as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS appointments (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                patient_name TEXT NOT NULL,
                mobile TEXT NOT NULL,
                department TEXT NOT NULL,
                appointment_date TEXT NOT NULL,
                message TEXT,
                status TEXT NOT NULL DEFAULT 'Pending',
                created_at TEXT NOT NULL
            )
        """)


def admin_required(view):
    @wraps(view)
    def wrapped_view(*args, **kwargs):
        if not session.get("admin_logged_in"):
            return redirect(url_for("admin_login"))
        return view(*args, **kwargs)
    return wrapped_view


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/book-appointment", methods=["POST"])
def book_appointment():
    patient_name = request.form.get("patientName", "").strip()
    mobile = request.form.get("patientPhone", "").strip()
    department = request.form.get("patientDepartment", "").strip()
    appointment_date = request.form.get("appointmentDate", "").strip()
    message = request.form.get("patientMessage", "").strip()

    if not patient_name or not mobile or not department or not appointment_date:
        flash("Please fill in all required fields.")
        return redirect(url_for("home") + "#appointment")

    if not re.fullmatch(r"[0-9]{10}", mobile):
        flash("Please enter a valid 10-digit mobile number.")
        return redirect(url_for("home") + "#appointment")

    try:
        selected_date = datetime.strptime(
            appointment_date, "%Y-%m-%d"
        ).date()

        if selected_date < date.today():
            flash("Please select today or a future date.")
            return redirect(url_for("home") + "#appointment")

    except ValueError:
        flash("Please select a valid appointment date.")
        return redirect(url_for("home") + "#appointment")

    with sqlite3.connect(DATABASE) as conn:
        conn.execute("""
            INSERT INTO appointments
            (patient_name, mobile, department, appointment_date, message, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            patient_name,
            mobile,
            department,
            appointment_date,
            message,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

    flash("Your appointment request has been submitted. The hospital will contact you for confirmation.")
    return redirect(url_for("home") + "#appointment")


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin_logged_in"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")

        correct_username = os.getenv("ADMIN_USERNAME", "")
        correct_password = os.getenv("ADMIN_PASSWORD", "")

        if (
            correct_username
            and correct_password
            and hmac.compare_digest(username, correct_username)
            and hmac.compare_digest(password, correct_password)
        ):
            session["admin_logged_in"] = True
            return redirect(url_for("admin_dashboard"))

        flash("Invalid username or password.")

    return render_template("admin_login.html")


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    with sqlite3.connect(DATABASE) as conn:
        conn.row_factory = sqlite3.Row
        appointments = conn.execute("""
            SELECT * FROM appointments
            ORDER BY id DESC
        """).fetchall()

    return render_template(
        "admin_dashboard.html",
        appointments=appointments
    )

@app.route("/admin/appointment/<int:appointment_id>/status", methods=["POST"])
@admin_required
def update_appointment_status(appointment_id):
    status = request.form.get("status", "")

    if status not in ["Confirmed", "Rejected"]:
        flash("Invalid appointment status.")
        return redirect(url_for("admin_dashboard"))

    with sqlite3.connect(DATABASE) as conn:
        cursor = conn.execute(
            "UPDATE appointments SET status = ? WHERE id = ?",
            (status, appointment_id)
        )

        if cursor.rowcount == 0:
            flash("Appointment not found.")

    flash("Appointment status updated successfully.")
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


@app.route("/healthz")
def health():
    return {"status": "ok"}


init_db()

if __name__ == "__main__":
    app.run(debug=True)
