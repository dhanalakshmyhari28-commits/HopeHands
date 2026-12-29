import csv
import io
from datetime import date, timedelta
from flask import Blueprint, request, render_template, redirect, url_for, Response, abort

# key: (title, [(column, label, type)])
M = {
    "donors": (
        "Donor Details",
        [
            ("name", "Name", "text"),
            ("email", "Email", "email"),
            ("phone", "Phone", "tel"),
            ("address", "Address", "text"),
        ],
    ),
    "donations": (
        "Donation History",
        [
            ("donor_id", "Donor", "donors"),
            ("amount", "Amount (Rs)", "number"),
            ("date", "Date", "date"),
            ("cause", "Cause", ["Education", "Food Support", "Community Care"]),
            ("mode", "Payment Mode", ["Cash", "UPI", "Bank Transfer", "Cheque"]),
        ],
    ),
    "events": (
        "Event Management",
        [
            ("title", "Title", "text"),
            ("date", "Date", "date"),
            ("venue", "Venue", "text"),
            ("description", "Description", "text"),
        ],
    ),
    "volunteers": (
        "Volunteers",
        [
            ("name", "Name", "text"),
            ("email", "Email", "email"),
            ("phone", "Phone", "tel"),
        ],
    ),
    "attendance": (
        "Volunteer Attendance",
        [
            ("event_id", "Event", "events"),
            ("volunteer_id", "Volunteer", "volunteers"),
            ("status", "Status", ["Present", "Absent"]),
        ],
    ),
    "feedback": (
        "Feedback",
        [
            ("name", "Name", "text"),
            ("email", "Email", "email"),
            ("rating", "Rating (1-5)", ["5", "4", "3", "2", "1"]),
            ("comments", "Comments", "text"),
            ("status", "Status", ["New", "Reviewed"]),
        ],
    ),
}

SQL = {
    "donations": (
        "SELECT t.*, d.name donor_id_name "
        "FROM donations t JOIN donors d ON d.id=t.donor_id"
    ),
    "attendance": (
        "SELECT t.*, e.title||' ('||e.date||')' event_id_name, v.name volunteer_id_name "
        "FROM attendance t JOIN events e ON e.id=t.event_id "
        "JOIN volunteers v ON v.id=t.volunteer_id"
    ),
}


def register(app, get_db, admin_required):
    def query(sql, args=()):
        conn = get_db()
        rows = conn.execute(sql, args).fetchall()
        conn.commit()
        conn.close()
        return rows

    # Create module tables if they do not exist
    for key, (_, fields) in M.items():
        cols = ",".join(f"{f[0]} TEXT NOT NULL" for f in fields)
        extra = ", UNIQUE(event_id,volunteer_id)" if key == "attendance" else ""
        query(
            f"CREATE TABLE IF NOT EXISTS {key} "
            f"(id INTEGER PRIMARY KEY AUTOINCREMENT,{cols}{extra})"
        )

    # Seed realistic sample data ONLY when tables are empty (safe on restart)
    def seed_sample_data():
        today = date.today()
        if query("SELECT COUNT(*) FROM donors")[0][0] == 0:
            sample_donors = [
                ("Ananya Krishnan", "ananya.k@example.com", "9876543210", "Chennai, TN"),
                ("Karthik Subramanian", "karthik.s@example.com", "9840123456", "Coimbatore, TN"),
                ("Priya Nair", "priya.nair@example.com", "9789012345", "Madurai, TN"),
            ]
            for row in sample_donors:
                query(
                    "INSERT INTO donors (name, email, phone, address) VALUES (?, ?, ?, ?)",
                    row,
                )

        if query("SELECT COUNT(*) FROM donations")[0][0] == 0:
            sample_donations = [
                ("1", "5000", (today - timedelta(days=14)).isoformat(), "Education", "UPI"),
                ("2", "3500", (today - timedelta(days=7)).isoformat(), "Food Support", "Bank Transfer"),
                ("3", "2000", (today - timedelta(days=2)).isoformat(), "Community Care", "Cash"),
                ("1", "1500", today.isoformat(), "Education", "UPI"),
            ]
            for row in sample_donations:
                query(
                    "INSERT INTO donations (donor_id, amount, date, cause, mode) VALUES (?, ?, ?, ?, ?)",
                    row,
                )

        if query("SELECT COUNT(*) FROM events")[0][0] == 0:
            sample_events = [
                (
                    "Weekend Food Drive",
                    (today + timedelta(days=10)).isoformat(),
                    "Community Hall, Anna Nagar",
                    "Distributing nutritious meal kits and fresh produce to 150 local families.",
                ),
                (
                    "Books & Stationery Camp",
                    (today + timedelta(days=22)).isoformat(),
                    "Government Primary School",
                    "Providing notebooks, school bags, and mentoring sessions for students.",
                ),
                (
                    "Health & Hygiene Awareness",
                    (today + timedelta(days=35)).isoformat(),
                    "HopeHands Outreach Center",
                    "Free basic checkups and hygiene kit distribution with local volunteers.",
                ),
            ]
            for row in sample_events:
                query(
                    "INSERT INTO events (title, date, venue, description) VALUES (?, ?, ?, ?)",
                    row,
                )

        if query("SELECT COUNT(*) FROM volunteers")[0][0] == 0:
            sample_volunteers = [
                ("Deepak Raj", "deepak.r@example.com", "9001122334"),
                ("Meena Lakshmi", "meena.l@example.com", "9002233445"),
                ("Arjun Vijay", "arjun.v@example.com", "9003344556"),
            ]
            for row in sample_volunteers:
                query(
                    "INSERT INTO volunteers (name, email, phone) VALUES (?, ?, ?)",
                    row,
                )

        if query("SELECT COUNT(*) FROM attendance")[0][0] == 0:
            sample_attendance = [
                ("1", "1", "Present"),
                ("1", "2", "Present"),
                ("1", "3", "Absent"),
                ("2", "1", "Present"),
                ("2", "3", "Present"),
            ]
            for row in sample_attendance:
                query(
                    "INSERT OR IGNORE INTO attendance (event_id, volunteer_id, status) VALUES (?, ?, ?)",
                    row,
                )

        if query("SELECT COUNT(*) FROM feedback")[0][0] == 0:
            sample_feedback = [
                ("Suresh Babu", "suresh.b@example.com", "5", "Wonderful initiative! The food drive was very well organized.", "Reviewed"),
                ("Kavya Menon", "kavya.m@example.com", "4", "Great team and transparent communication through Reference IDs.", "New"),
            ]
            for row in sample_feedback:
                query(
                    "INSERT INTO feedback (name, email, rating, comments, status) VALUES (?, ?, ?, ?, ?)",
                    row,
                )

    seed_sample_data()

    def rows_for(key):
        rows = [
            dict(r)
            for r in query(
                SQL.get(key, f"SELECT t.* FROM {key} t") + " ORDER BY t.id DESC"
            )
        ]
        q, start, end, donor = (
            request.args.get(x, "").strip() for x in ("q", "from", "to", "donor")
        )
        return [
            r
            for r in rows
            if q.lower()
            in " ".join(
                str(v)
                for k, v in r.items()
                if k != "id" and not k.endswith("_id")
            ).lower()
            and (not start or r.get("date", "") >= start)
            and (not end or r.get("date", "") <= end)
            and (not donor or str(r.get("donor_id")) == donor)
        ]

    def check(key, data):
        for col, label, kind in M[key][1]:
            v = data[col]
            if not v:
                return f"{label} is required."
            if isinstance(kind, list) and v not in kind:
                return f"Choose a valid {label}."
            if (
                isinstance(kind, str)
                and kind in M
                and not (
                    v.isdecimal()
                    and query(f"SELECT 1 FROM {kind} WHERE id=?", (v,))
                )
            ):
                return f"Choose a valid {label}."
        try:
            if "amount" in data and not 0 < float(data["amount"]) < 1e12:
                return "Amount must be more than 0."
            if "date" in data:
                date.fromisoformat(data["date"])
        except ValueError:
            return "Enter a valid amount and date."
        return None

    def save(key, data, row_id=None):
        cols = list(data)
        if row_id:
            query(
                f"UPDATE OR REPLACE {key} SET {','.join(c+'=?' for c in cols)} WHERE id=?",
                [*data.values(), row_id],
            )
        else:
            query(
                f"INSERT OR REPLACE INTO {key} ({','.join(cols)}) VALUES ({','.join('?'*len(cols))})",
                list(data.values()),
            )

    @app.route("/admin/m/<key>", methods=["GET", "POST"])
    @admin_required
    def manage(key):
        if key not in M:
            abort(404)
        title, fields = M[key]
        error, edit = request.args.get("error"), {}
        row_id = request.args.get("edit")
        if row_id:
            found = query(f"SELECT * FROM {key} WHERE id=?", (row_id,))
            edit = dict(found[0]) if found else {}
        if request.method == "POST":
            data = {f[0]: request.form.get(f[0], "").strip() for f in fields}
            error = check(key, data)
            if not error:
                save(key, data, row_id)
                return redirect(url_for("manage", key=key))
            edit = data
        options = {
            k: [
                (str(r["id"]), r["n"])
                for r in query(
                    f"SELECT id, {'title' if k=='events' else 'name'} n FROM {k}"
                )
            ]
            for _, _, k in fields
            if isinstance(k, str) and k in M
        }
        rows = rows_for(key)
        total = (
            sum(float(r["amount"]) for r in rows) if key == "donations" else None
        )
        return render_template(
            "manage.html",
            key=key,
            title=title,
            fields=fields,
            rows=rows,
            edit=edit,
            options=options,
            total=total,
            error=error,
            M=M,
        )

    @app.route("/admin/m/<key>/delete/<int:row_id>", methods=["POST"])
    @admin_required
    def delete(key, row_id):
        if key not in M:
            abort(404)
        for child, (_, fields) in M.items():
            for col, _, kind in fields:
                if kind == key and query(
                    f"SELECT 1 FROM {child} WHERE {col}=?", (row_id,)
                ):
                    return redirect(
                        url_for(
                            "manage",
                            key=key,
                            error=f"Cannot delete: it is used in {M[child][0]}.",
                        )
                    )
        query(f"DELETE FROM {key} WHERE id=?", (row_id,))
        return redirect(url_for("manage", key=key))

    @app.route("/admin/reports")
    @admin_required
    def reports():
        one = lambda s: query(s)[0][0]
        summary = {
            "Messages": one("SELECT COUNT(*) FROM messages"),
            "Pending Replies": one(
                "SELECT COUNT(*) FROM messages WHERE status='Pending'"
            ),
            "Total Donations (Rs)": f"{one('SELECT COALESCE(SUM(CAST(amount AS REAL)),0) FROM donations'):,.2f}",
            "Events": one("SELECT COUNT(*) FROM events"),
            "Volunteers": one("SELECT COUNT(*) FROM volunteers"),
            "Average Rating": one(
                "SELECT COALESCE(ROUND(AVG(CAST(rating AS REAL)),1),0) FROM feedback"
            ),
        }
        tables = {
            "Donations by Cause": query(
                "SELECT cause, COUNT(*) donations, ROUND(SUM(CAST(amount AS REAL)),2) total "
                "FROM donations GROUP BY cause ORDER BY total DESC"
            ),
            "Attendance by Volunteer": query(
                "SELECT v.name, SUM(a.status='Present') present, COUNT(*) marked, "
                "ROUND(100.0*SUM(a.status='Present')/COUNT(*),1) percentage "
                "FROM attendance a JOIN volunteers v ON v.id=a.volunteer_id GROUP BY v.id"
            ),
            "Feedback by Rating": query(
                "SELECT rating, COUNT(*) total FROM feedback GROUP BY rating ORDER BY rating DESC"
            ),
        }
        return render_template(
            "reports.html", summary=summary, tables=tables, M=M
        )

    @app.route("/admin/export/<key>")
    @admin_required
    def export(key):
        if key not in M:
            abort(404)
        fields, out = M[key][1], io.StringIO()
        w = csv.writer(out)
        w.writerow([f[1] for f in fields])
        for r in rows_for(key):
            values = [str(r.get(f[0] + "_name", r[f[0]])) for f in fields]
            w.writerow(
                ["'" + v if v.startswith(("=", "+", "-", "@")) else v for v in values]
            )
        return Response(
            "\ufeff" + out.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": f"attachment; filename={key}.csv"},
        )

    @app.route("/feedback", methods=["POST"])
    def feedback():
        data = {
            c: request.form.get(c, "").strip()
            for c in ("name", "email", "rating", "comments")
        }
        data["status"] = "New"
        ok = not check("feedback", data)
        if ok:
            save("feedback", data)
        return redirect(
            url_for("home", feedback="ok" if ok else "error", _anchor="feedback")
        )

    @app.context_processor
    def events():
        return {
            "upcoming": query(
                "SELECT * FROM events WHERE date>=? ORDER BY date LIMIT 6",
                (date.today().isoformat(),),
            )
        }
