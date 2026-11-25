"""SQLite connection handling.

Flask handles each HTTP request separately. We open one database connection
per request (stored in `g`, Flask's per-request storage) and close it when the
request ends.
"""
import sqlite3
from pathlib import Path

import click
from flask import Flask, current_app, g

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def get_db() -> sqlite3.Connection:
    if "db" not in g:
        path = current_app.config["DATABASE"]
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        # timeout: wait up to 10 s if another request is writing at the same moment
        conn = sqlite3.connect(path, timeout=10)
        conn.row_factory = sqlite3.Row  # rows behave like dicts: row["name"]
        conn.execute("PRAGMA foreign_keys = ON")
        g.db = conn
    return g.db


def close_db(_error=None) -> None:
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()


def init_db() -> None:
    """Create the tables (if missing)."""
    conn = get_db()
    # WAL mode lets many students read while one check-in is being written.
    conn.execute("PRAGMA journal_mode = WAL")
    conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
    _upgrade_old_database(conn)
    conn.commit()


def _upgrade_old_database(conn: sqlite3.Connection) -> None:
    """Databases created before door mode existed have no `mode` column: add it.

    ("CREATE TABLE IF NOT EXISTS" never changes a table that already exists.)
    """
    columns = {row["name"] for row in conn.execute("PRAGMA table_info(sessions)")}
    if "mode" not in columns:
        conn.execute("ALTER TABLE sessions ADD COLUMN mode TEXT NOT NULL DEFAULT 'projector'")


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)
    app.cli.add_command(import_students_command)


@click.command("import-students")
@click.argument("path")
def import_students_command(path: str) -> None:
    """Add students from a class list (.xlsx or .csv). Names already in the database are skipped."""
    from .class_list import ClassListError, ClassListReader
    from .repositories import StudentRepository

    init_db()
    try:
        names = ClassListReader().read(path)
    except (ClassListError, OSError) as e:
        raise click.ClickException(str(e))
    added = StudentRepository(get_db()).add_many(names)
    click.echo(f"Read {len(names)} name(s), added {added} new student(s).")
