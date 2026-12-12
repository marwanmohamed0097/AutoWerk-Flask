import hmac
import os
import re
from datetime import datetime, timezone
from functools import wraps

from dotenv import load_dotenv
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from flask_wtf.csrf import CSRFProtect

from database import get_db, init_app
from workshop import FAQS, SERVICES, TOPICS, get_workshop


load_dotenv()
csrf = CSRFProtect()


def is_valid_contact(value):
    if len(value) > 200:
        return False

    if "@" in value:
        return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", value))

    digits = sum(character.isdigit() for character in value)
    return bool(re.fullmatch(r"[0-9 +()./-]+", value)) and 6 <= digits <= 15


def create_app(test_config=None):
    app = Flask(__name__, instance_relative_config=True)
    app.config.from_mapping(
        SECRET_KEY=os.getenv("FLASK_SECRET_KEY", ""),
        ADMIN_PASSWORD=os.getenv("ADMIN_PASSWORD", ""),
        DATABASE=os.path.join(app.instance_path, "autowerk.sqlite"),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "0") == "1",
        MAX_CONTENT_LENGTH=32 * 1024,
    )

    if test_config:
        app.config.update(test_config)

    if not app.config["SECRET_KEY"] or app.config["SECRET_KEY"].startswith("replace-"):
        raise RuntimeError("FLASK_SECRET_KEY is missing or still has its example value.")

    if not app.config["ADMIN_PASSWORD"] or app.config["ADMIN_PASSWORD"].startswith("replace-"):
        raise RuntimeError("ADMIN_PASSWORD is missing or still has its example value.")

    os.makedirs(app.instance_path, exist_ok=True)
    init_app(app)
    csrf.init_app(app)

    @app.context_processor
    def add_shared_template_data():
        return {"workshop": get_workshop(), "current_year": datetime.now().year}

    @app.route("/", methods=["GET", "POST"])
    def home():
        form_data = {}
        errors = []

        if request.method == "POST":
            form_data = {
                "name": request.form.get("name", "").strip(),
                "contact": request.form.get("contact", "").strip(),
                "topic": request.form.get("topic", "").strip(),
                "message": request.form.get("message", "").strip(),
                "vehicle": request.form.get("vehicle", "").strip(),
                "preferred_date": request.form.get("preferred_date", "").strip(),
            }
            consent = request.form.get("privacy_consent") == "on"

            if not 2 <= len(form_data["name"]) <= 100:
                errors.append("Bitte geben Sie Ihren Namen ein (2 bis 100 Zeichen).")
            if not is_valid_contact(form_data["contact"]):
                errors.append("Bitte geben Sie eine gültige E-Mail-Adresse oder Telefonnummer ein.")
            if form_data["topic"] not in TOPICS:
                errors.append("Bitte wählen Sie ein Thema aus.")
            if not 10 <= len(form_data["message"]) <= 3000:
                errors.append("Ihre Nachricht muss zwischen 10 und 3000 Zeichen lang sein.")
            if len(form_data["vehicle"]) > 100:
                errors.append("Fahrzeugangaben dürfen höchstens 100 Zeichen lang sein.")
            if form_data["preferred_date"]:
                try:
                    selected_date = datetime.strptime(
                        form_data["preferred_date"], "%Y-%m-%d"
                    ).date()
                except ValueError:
                    errors.append("Bitte geben Sie ein gültiges Wunschdatum ein.")
                else:
                    if selected_date < datetime.now(timezone.utc).date():
                        errors.append("Das Wunschdatum darf nicht in der Vergangenheit liegen.")
            if not consent:
                errors.append("Bitte bestätigen Sie die Datenschutzhinweise.")

            if not errors:
                db = get_db()
                db.execute(
                    """
                    INSERT INTO inquiries (name, contact, topic, message, created_at, status, vehicle, preferred_date)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        form_data["name"],
                        form_data["contact"],
                        form_data["topic"],
                        form_data["message"],
                        datetime.now(timezone.utc).isoformat(timespec="seconds"),
                        "Neu",
                        form_data["vehicle"],
                        form_data["preferred_date"] or None,
                    ),
                )
                db.commit()
                flash(
                    "Vielen Dank! Ihre Anfrage wurde gespeichert. Die Werkstatt meldet sich bei Ihnen.",
                    "success",
                )
                return redirect(url_for("home", _anchor="kontakt"))

        return render_template(
            "index.html",
            services=SERVICES,
            faqs=FAQS,
            topics=TOPICS,
            form_data=form_data,
            errors=errors,
        )

    @app.route("/impressum")
    def impressum():
        return render_template("impressum.html")

    @app.route("/datenschutz")
    def datenschutz():
        return render_template("datenschutz.html")

    def admin_required(view):
        @wraps(view)
        def wrapped_view(**kwargs):
            if not session.get("admin_logged_in"):
                return redirect(url_for("admin_login", next=request.path))
            return view(**kwargs)

        return wrapped_view

    @app.route("/admin/login", methods=["GET", "POST"])
    def admin_login():
        if session.get("admin_logged_in"):
            return redirect(url_for("admin_dashboard"))

        if request.method == "POST":
            supplied_password = request.form.get("password", "")
            if hmac.compare_digest(supplied_password, app.config["ADMIN_PASSWORD"]):
                session.clear()
                session["admin_logged_in"] = True
                next_path = request.args.get("next", "")
                if next_path.startswith("/admin/") and not next_path.startswith("//"):
                    return redirect(next_path)
                return redirect(url_for("admin_dashboard"))

            flash("Das Passwort stimmt nicht.", "error")

        return render_template("admin/login.html")

    @app.route("/admin")
    @admin_required
    def admin_dashboard():
        search_term = request.args.get("q", "").strip()
        status_filter = request.args.get("status", "")

        if status_filter not in {"", "Neu", "Bearbeitet"}:
            status_filter = ""

        conditions = []
        parameters = []

        if search_term:
            wildcard = f"%{search_term}%"
            conditions.append(
                "(name LIKE ? OR contact LIKE ? OR topic LIKE ? "
                "OR vehicle LIKE ? OR message LIKE ?)"
            )
            parameters.extend([wildcard] * 5)

        if status_filter:
            conditions.append("status = ?")
            parameters.append(status_filter)

        query = """
            SELECT id, name, contact, topic, message, created_at, status, vehicle, preferred_date
            FROM inquiries
        """
        if conditions:
            query += " WHERE " + " AND ".join(conditions)
        query += " ORDER BY id DESC"

        inquiries = get_db().execute(query, parameters).fetchall()
        return render_template(
            "admin/dashboard.html",
            inquiries=inquiries,
            search_term=search_term,
            status_filter=status_filter,
        )

    @app.route("/admin/anfrage/<int:inquiry_id>/status", methods=["POST"])
    @admin_required
    def update_inquiry_status(inquiry_id):
        new_status = request.form.get("status", "")
        if new_status not in {"Neu", "Bearbeitet"}:
            abort(400)

        db = get_db()
        result = db.execute(
            "UPDATE inquiries SET status = ? WHERE id = ?",
            (new_status, inquiry_id),
        )
        db.commit()

        if result.rowcount == 0:
            abort(404)

        flash("Der Status wurde aktualisiert.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/anfrage/<int:inquiry_id>/loeschen", methods=["POST"])
    @admin_required
    def delete_inquiry(inquiry_id):
        db = get_db()
        result = db.execute("DELETE FROM inquiries WHERE id = ?", (inquiry_id,))
        db.commit()

        if result.rowcount == 0:
            abort(404)

        flash("Die Anfrage wurde gelöscht.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/logout", methods=["POST"])
    @admin_required
    def admin_logout():
        session.clear()
        flash("Sie wurden abgemeldet.", "success")
        return redirect(url_for("admin_login"))

    @app.errorhandler(413)
    def request_too_large(_error):
        return "Die übermittelte Anfrage ist zu groß.", 413

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "0") == "1")
