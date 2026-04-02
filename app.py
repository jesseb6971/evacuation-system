from flask import Flask, render_template, request, redirect, session
import sqlite3
from datetime import datetime
import csv

app = Flask(__name__)
import os

app.secret_key = os.environ.get("SECRET_KEY", "dev_fallback_key")

# =========================
# DATABASE SETUP
# =========================
def init_db():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("""
    CREATE TABLE IF NOT EXISTS checkins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        location TEXT,
        status TEXT,
        timestamp TEXT,
        drill_id INTEGER
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS roster (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT,
        location TEXT
    )
    """)

    c.execute("""
    CREATE TABLE IF NOT EXISTS drills (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        start_time TEXT,
        end_time TEXT
    )
    """)

    conn.commit()
    conn.close()

init_db()

# =========================
# LOAD ROSTER
# =========================
def load_roster():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("DELETE FROM roster")

    with open("roster.csv", newline='') as file:
        reader = csv.DictReader(file)
        for row in reader:
            c.execute(
                "INSERT INTO roster (name, location) VALUES (?, ?)",
                (row["Name"], row["Location"])
            )

    conn.commit()
    conn.close()

load_roster()

# =========================
# LOGIN SYSTEM
# =========================
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        if request.form["password"] == "admin123":
            session["logged_in"] = True
            return redirect("/dashboard")
    return render_template("login.html")

# =========================
# CHECK-IN PAGE
# =========================
@app.route("/", methods=["GET", "POST"])
def checkin():
    location = request.args.get("location", "")

    if request.method == "POST":
        name = request.form["name"]
        location = request.form["location"]
        status = request.form["status"]

        conn = sqlite3.connect("database.db")
        c = conn.cursor()

        # get active drill
        c.execute("SELECT id FROM drills WHERE end_time IS NULL")
        drill = c.fetchone()
        drill_id = drill[0] if drill else None

        c.execute("""
        INSERT INTO checkins (name, location, status, timestamp, drill_id)
        VALUES (?, ?, ?, ?, ?)
        """, (name, location, status, datetime.now(), drill_id))

        conn.commit()
        conn.close()

        return "<h2>✅ Checked in successfully</h2>"

    return render_template("checkin.html", location=location)

# =========================
# START / END DRILL
# =========================
@app.route("/start_drill")
def start_drill():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("INSERT INTO drills (start_time) VALUES (?)", (datetime.now(),))
    conn.commit()
    conn.close()

    return redirect("/dashboard")

@app.route("/end_drill")
def end_drill():
    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("UPDATE drills SET end_time=? WHERE end_time IS NULL", (datetime.now(),))
    conn.commit()
    conn.close()

    return redirect("/dashboard")

# =========================
# COMMAND CENTER DASHBOARD
# =========================
@app.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect("/login")

    conn = sqlite3.connect("database.db")
    c = conn.cursor()

    c.execute("SELECT name, location, status FROM checkins")
    checkins = c.fetchall()

    c.execute("SELECT name, location FROM roster")
    roster = c.fetchall()

    conn.close()

    roster_by_loc = {}
    checkins_by_loc = {}
    assistance = []

    for name, loc in roster:
        roster_by_loc.setdefault(loc, []).append(name)

    for name, loc, status in checkins:
        checkins_by_loc.setdefault(loc, []).append(name)
        if status == "Need Assistance":
            assistance.append((name, loc))

    summary = []
    for loc in roster_by_loc:
        total = len(roster_by_loc[loc])
        checked = len(checkins_by_loc.get(loc, []))
        missing = total - checked

        status = "green"
        if missing > 0:
            status = "yellow"
        if any(a[1] == loc for a in assistance):
            status = "red"

        summary.append({
            "location": loc,
            "total": total,
            "checked": checked,
            "missing": missing,
            "status": status
        })

    checked_names = {c[0] for c in checkins}
    missing_people = [r for r in roster if r[0] not in checked_names]

    return render_template(
        "dashboard.html",
        summary=summary,
        assistance=assistance,
        missing=missing_people
    )
