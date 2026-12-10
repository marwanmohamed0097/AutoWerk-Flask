import sqlite3

from flask import current_app, g


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(current_app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
    return g.db


def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS inquiries (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            contact TEXT NOT NULL,
            topic TEXT NOT NULL,
            message TEXT NOT NULL,
            created_at TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Neu',
            vehicle TEXT NOT NULL DEFAULT '',
            preferred_date TEXT
        );
        """
    )

    columns = {
        row["name"] for row in db.execute("PRAGMA table_info(inquiries)").fetchall()
    }

    if "vehicle" not in columns:
        db.execute(
            "ALTER TABLE inquiries ADD COLUMN vehicle TEXT NOT NULL DEFAULT ''"
        )

    if "preferred_date" not in columns:
        db.execute(
            "ALTER TABLE inquiries ADD COLUMN preferred_date TEXT"
        )

    db.commit()


def init_app(app):
    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()
