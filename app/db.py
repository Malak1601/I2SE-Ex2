"""SQLite connection handling.

Flask handles each HTTP request separately. We open one database connection
per request (stored in `g`, Flask's per-request storage) and close it when the
request ends.
"""
import sqlite3
from pathlib import Path

import click
from flask import Flask, current_app, g
from flask.cli import with_appcontext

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

    # One-time tickets: a ticket replaced on the screen is "retired", not "used", so a phone
    # that read it a few seconds earlier can still use it (found in the field test).
    ticket_columns = {row["name"] for row in conn.execute("PRAGMA table_info(qr_tickets)")}
    if "retired_at" not in ticket_columns:
        conn.execute("ALTER TABLE qr_tickets ADD COLUMN retired_at REAL")
    conn.execute("DROP INDEX IF EXISTS one_unused_ticket_per_session")
    # At most ONE ticket on the screen per lecture (a database rule, safe when requests race).
    conn.execute("CREATE UNIQUE INDEX IF NOT EXISTS one_shown_ticket_per_session"
                 " ON qr_tickets (session_id) WHERE used_at IS NULL AND retired_at IS NULL")


def init_app(app: Flask) -> None:
    app.teardown_appcontext(close_db)
    app.cli.add_command(import_students_command)
    app.cli.add_command(check_ai_command)
    app.cli.add_command(build_class_profile_command)


@click.command("check-ai")
@with_appcontext
def check_ai_command() -> None:
    """Check that the OpenAI key and model work (one tiny, almost free request)."""
    from .services.llm import LLMUnavailable
    llm = current_app.extensions["llm"]
    if llm.name == "none":
        raise click.ClickException("No OPENAI_API_KEY found. Put it in the .env file (see .env.example).")
    try:
        answer = llm.complete_json("Reply in JSON.", 'Return {"ok": true}.')
    except LLMUnavailable as e:
        raise click.ClickException(str(e))
    click.echo(f"{llm.name} works: {answer}")


@click.command("import-students")
@with_appcontext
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


@click.command("build-class-profile")
@with_appcontext
@click.argument("links_file")
def build_class_profile_command(links_file: str) -> None:
    """Download and measure every GitHub repository linked in a file (e.g. the form export).

    Run once per assignment. Reviews are then compared with these submissions.
    """
    from concurrent.futures import ThreadPoolExecutor

    from .services.homework_service import (HomeworkError, RepoAnalyzer, RepoFetcher,
                                            find_repo_links)
    from .services.homework_service import ClassProfile

    init_db()
    with open(links_file, encoding="utf-8-sig", errors="replace") as f:
        refs = find_repo_links(f.read())
    if not refs:
        raise click.ClickException("No GitHub repository links found in that file.")
    click.echo(f"Found {len(refs)} repositories. Downloading (read in memory, never run)...")
    fetcher, analyzer = RepoFetcher(), RepoAnalyzer()

    def measure(ref):
        try:
            stats, sketch, _ = analyzer.analyze(fetcher.fetch(ref))
            return ref, stats, sketch, None
        except HomeworkError as e:
            return ref, None, None, str(e)

    profile = ClassProfile(get_db())
    ok = 0
    with ThreadPoolExecutor(max_workers=6) as pool:   # downloads in parallel; saving stays here
        for ref, stats, sketch, error in pool.map(measure, refs):
            profile.save(ref, stats, sketch, error)
            ok += error is None
            click.echo(f"  {'ok ' if error is None else 'ERR'} {ref.url}" + (f"  ({error})" if error else ""))
    # Saved reviews were compared with the old class profile: drop them so the next
    # review of each repository uses the new comparison.
    get_db().execute("DELETE FROM homework_reviews")
    get_db().commit()
    click.echo(f"Done: {ok} measured, {len(refs) - ok} failed. Saved reviews cleared.")