from flask import Flask, render_template, request, jsonify, session, redirect, url_for
import sqlite3
import secrets
import os
import smtplib
from email.message import EmailMessage
from functools import wraps
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

app.secret_key = os.environ.get(
    "SECRET_KEY",
    "hopehands-local-dev-key"
)

DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "hopehands.db")

MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
MAIL_USE_TLS = os.environ.get("MAIL_USE_TLS", "True").lower() in ("true", "1", "yes")
MAIL_USERNAME = os.environ.get("MAIL_USERNAME", "")
MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD", "")


# EMAIL FUNCTION
def send_email(to_email, subject, body):
    if not MAIL_USERNAME or not MAIL_PASSWORD:
        print("Email settings are missing.")
        return False

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = MAIL_USERNAME
        msg["To"] = to_email
        msg.set_content(body)

        print("Connecting to SMTP server...")

        with smtplib.SMTP(MAIL_SERVER, MAIL_PORT, timeout=30) as server:
            server.ehlo()
            if MAIL_USE_TLS:
                server.starttls()
                server.ehlo()
            server.login(MAIL_USERNAME, MAIL_PASSWORD)
            server.send_message(msg)

        print("Email sent successfully!")
        return True

    except Exception as error:
        print("Email error:", repr(error))
        return False


# DATABASE CONNECTION
def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


# CREATE DATABASE
def create_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            message TEXT NOT NULL,
            reference TEXT,
            reply TEXT DEFAULT '',
            status TEXT DEFAULT 'Pending',
            email_status TEXT DEFAULT 'Pending'
        )
    """)

    existing = {
        row["name"]
        for row in conn.execute("PRAGMA table_info(messages)").fetchall()
    }

    columns = {
        "reference": "TEXT",
        "reply": "TEXT DEFAULT ''",
        "status": "TEXT DEFAULT 'Pending'",
        "email_status": "TEXT DEFAULT 'Pending'",
    }

    for column_name, definition in columns.items():
        if column_name not in existing:
            conn.execute(
                f"ALTER TABLE messages ADD COLUMN {column_name} {definition}"
            )

    conn.commit()
    conn.close()


# ADMIN LOGIN PROTECTION
def admin_required(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("admin_login"))
        return function(*args, **kwargs)
    return wrapper


# HOME PAGE
@app.route("/")
def home():
    conn = get_db()
    stats = {
        "volunteers": conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0],
        "donors": conn.execute("SELECT COUNT(*) FROM donors").fetchone()[0],
        "events": conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        "total_donations": conn.execute(
            "SELECT COALESCE(SUM(CAST(amount AS REAL)), 0) FROM donations"
        ).fetchone()[0],
        "avg_rating": conn.execute(
            "SELECT COALESCE(ROUND(AVG(CAST(rating AS REAL)), 1), 0) FROM feedback"
        ).fetchone()[0],
    }
    conn.close()
    return render_template("index.html", stats=stats)


# PUBLIC STATS API
@app.route("/api/stats")
def api_stats():
    conn = get_db()
    data = {
        "messages": conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        "donors": conn.execute("SELECT COUNT(*) FROM donors").fetchone()[0],
        "volunteers": conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0],
        "events": conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        "total_donations": round(
            conn.execute(
                "SELECT COALESCE(SUM(CAST(amount AS REAL)), 0) FROM donations"
            ).fetchone()[0],
            2,
        ),
        "avg_rating": conn.execute(
            "SELECT COALESCE(ROUND(AVG(CAST(rating AS REAL)), 1), 0) FROM feedback"
        ).fetchone()[0],
    }
    conn.close()
    return jsonify({"success": True, "stats": data})


# CONTACT FORM
@app.route("/contact", methods=["POST"])
def contact():
    data = request.get_json(silent=True) or request.form

    name = data.get("name", "").strip()
    email = data.get("email", "").strip()
    message = data.get("message", "").strip()

    if not name or not email or not message:
        return jsonify({
            "success": False,
            "message": "Please fill in all fields."
        }), 400

    if "@" not in email or "." not in email.split("@")[-1]:
        return jsonify({
            "success": False,
            "message": "Please enter a valid email address."
        }), 400

    reference = "HH" + secrets.token_hex(4).upper()

    conn = get_db()
    conn.execute("""
        INSERT INTO messages
        (name, email, message, reference, reply, status, email_status)
        VALUES (?, ?, ?, ?, '', 'Pending', 'Pending')
    """, (name, email, message, reference))
    conn.commit()
    conn.close()

    email_sent = send_email(
        email,
        "HopeHands - Message Confirmation",
        f"""Hello {name},

Thank you for contacting HopeHands!

Your message has been received successfully.

Your Reference ID is: {reference}

We will review your message and get back to you soon.

Regards,
HopeHands Team
"""
    )

    email_status = "Sent" if email_sent else "Saved (Email Offline)"
    conn = get_db()
    conn.execute(
        "UPDATE messages SET email_status = ? WHERE reference = ?",
        (email_status, reference),
    )
    conn.commit()
    conn.close()

    if email_sent:
        response_message = "Message received! A confirmation email has been sent."
    else:
        response_message = (
            "Message saved successfully! (Confirmation email could not be sent right now.)"
        )

    return jsonify({
        "success": True,
        "message": response_message,
        "reference": reference,
        "email_sent": email_sent,
        "email_status": email_status,
    })


# CHECK ADMIN REPLY
@app.route("/check-reply", methods=["POST"])
def check_reply():
    data = request.get_json(silent=True) or request.form

    email = data.get("email", "").strip()
    reference = data.get("reference", "").strip().upper()

    if not email or not reference:
        return jsonify({
            "success": False,
            "message": "Please enter both your email address and Reference ID."
        }), 400

    conn = get_db()
    result = conn.execute("""
        SELECT name, reply, status FROM messages
        WHERE LOWER(email) = LOWER(?) AND UPPER(reference) = ?
    """, (email, reference)).fetchone()
    conn.close()

    if result is None:
        return jsonify({
            "success": False,
            "status": "Not Found",
            "message": "No matching message found. Please check your email and Reference ID."
        })

    if not result["reply"]:
        return jsonify({
            "success": True,
            "status": "Pending",
            "message": "Your message is received. Admin has not replied yet."
        })

    return jsonify({
        "success": True,
        "status": "Replied",
        "name": result["name"],
        "reply": result["reply"],
    })


# ADMIN LOGIN
@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("admin"):
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        correct_username = os.environ.get("ADMIN_USERNAME", "admin")
        correct_password = os.environ.get("ADMIN_PASSWORD", "HopeHands@2026")

        if username == correct_username and password == correct_password:
            session.clear()
            session["admin"] = True
            return redirect(url_for("admin_dashboard"))

        return render_template(
            "admin_login.html",
            error="Invalid username or password."
        )

    return render_template("admin_login.html")


# ADMIN DASHBOARD
@app.route("/admin")
@admin_required
def admin_dashboard():
    conn = get_db()
    messages = conn.execute(
        "SELECT * FROM messages ORDER BY id DESC"
    ).fetchall()

    summary = {
        "Messages": conn.execute("SELECT COUNT(*) FROM messages").fetchone()[0],
        "Pending Replies": conn.execute(
            "SELECT COUNT(*) FROM messages WHERE status='Pending'"
        ).fetchone()[0],
        "Total Donations": f"Rs {conn.execute('SELECT COALESCE(SUM(CAST(amount AS REAL)),0) FROM donations').fetchone()[0]:,.0f}",
        "Events": conn.execute("SELECT COUNT(*) FROM events").fetchone()[0],
        "Volunteers": conn.execute("SELECT COUNT(*) FROM volunteers").fetchone()[0],
        "Avg Rating": f"{conn.execute('SELECT COALESCE(ROUND(AVG(CAST(rating AS REAL)),1),0) FROM feedback').fetchone()[0]} / 5",
    }
    conn.close()

    return render_template(
        "admin.html",
        messages=messages,
        summary=summary,
        M=modules.M,
    )


# ADMIN SEND REPLY
@app.route("/admin/reply", methods=["POST"])
@admin_required
def admin_reply():
    reference = request.form.get("reference", "").strip()
    reply = request.form.get("reply", "").strip()

    if not reference or not reply:
        return "Reference and reply are required.", 400

    conn = get_db()
    result = conn.execute(
        "SELECT name, email FROM messages WHERE reference = ?",
        (reference,),
    ).fetchone()

    if result is None:
        conn.close()
        return "Message not found.", 404

    conn.execute("""
        UPDATE messages
        SET reply = ?, status = 'Replied'
        WHERE reference = ?
    """, (reply, reference))
    conn.commit()
    conn.close()

    email_sent = send_email(
        result["email"],
        "HopeHands - Admin Response",
        f"""Hello {result["name"]},

Thank you for contacting HopeHands.

Our response:

{reply}

Your Reference ID: {reference}

Regards,
HopeHands Team
"""
    )

    if email_sent:
        print("Admin reply email delivered successfully.")
    else:
        print("Admin reply saved, but email delivery failed.")

    return redirect(url_for("admin_dashboard"))


# ADMIN LOGOUT
@app.route("/admin/logout")
@admin_required
def admin_logout():
    session.clear()
    return redirect(url_for("admin_login"))


# INITIALIZE DATABASE & REGISTER MODULES
create_database()

import modules
modules.register(app, get_db, admin_required)

if __name__ == "__main__":
    app.run(debug=True)
