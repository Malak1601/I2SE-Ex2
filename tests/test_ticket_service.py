"""One-time QR mode: one-time QR tickets."""
import sqlite3

import pytest

from app.db import get_db, init_db
from app.repositories import SessionRepository, TicketRepository
from app.services.ticket_service import OneTimeTicketService as T


class FakeClock:
    def __init__(self, t: float = 1_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def setup(app, clock):
    """(ticket service, id of a lecture) on the test database: shown 20 s, accepted 60 s."""
    with app.app_context():
        conn = get_db()
        session_id = SessionRepository(conn).create("L", "2026-11-24T10:00:00+02:00").id
        yield T(TicketRepository(conn), show_seconds=20, accept_seconds=60, clock=clock), session_id


def test_screen_keeps_showing_the_same_code_until_it_is_used(setup):
    tickets, sid = setup
    assert tickets.current_token(sid) == tickets.current_token(sid)


def test_a_code_works_only_once(setup):
    tickets, sid = setup
    token = tickets.current_token(sid)
    assert tickets.redeem(sid, token) == T.OK
    assert tickets.redeem(sid, token) == T.USED      # the friend who got a photo of it


def test_a_new_code_appears_after_a_scan(setup):
    tickets, sid = setup
    first = tickets.current_token(sid)
    tickets.redeem(sid, first)
    second = tickets.current_token(sid)
    assert second != first
    assert tickets.redeem(sid, second) == T.OK


def test_unscanned_code_is_replaced_on_screen_after_20_seconds(setup, clock):
    tickets, sid = setup
    old = tickets.current_token(sid)
    clock.t += 20
    assert tickets.current_token(sid) != old


def test_slow_phone_can_still_use_a_code_that_just_left_the_screen(setup, clock):
    """Found in the field test: a real phone needs several seconds (camera, tap, browser,
    internet). The code it read may already be replaced on the screen; it is still accepted."""
    tickets, sid = setup
    read_by_phone = tickets.current_token(sid)
    clock.t += 25
    tickets.current_token(sid)                       # the screen moved on to a new code
    assert tickets.redeem(sid, read_by_phone) == T.OK


def test_code_is_accepted_up_to_60_seconds_then_expired(setup, clock):
    tickets, sid = setup
    first = tickets.current_token(sid)
    clock.t += 59
    assert tickets.redeem(sid, first) == T.OK         # 59 s after it appeared: still fine
    second = tickets.current_token(sid)               # appears now
    clock.t += 60
    assert tickets.redeem(sid, second) == T.EXPIRED   # a photo of an idle screen, too late


def test_a_retired_code_is_still_one_time(setup, clock):
    tickets, sid = setup
    token = tickets.current_token(sid)
    clock.t += 25
    tickets.current_token(sid)
    assert tickets.redeem(sid, token) == T.OK
    assert tickets.redeem(sid, token) == T.USED


def test_code_is_bound_to_its_lecture(app, setup):
    tickets, sid = setup
    other = SessionRepository(get_db()).create("Other", "2026-11-24T10:00:00+02:00").id
    assert tickets.redeem(other, tickets.current_token(sid)) == T.UNKNOWN


@pytest.mark.parametrize("bad", ["", "made-up-code"])
def test_unknown_codes_are_rejected(setup, bad):
    tickets, sid = setup
    tickets.current_token(sid)
    assert tickets.redeem(sid, bad) == T.UNKNOWN


def test_only_one_code_on_the_screen_per_lecture(app, setup):
    """Even if two screens ask at once, the database keeps a single code on display."""
    tickets, sid = setup
    tickets.current_token(sid)
    TicketRepository(get_db()).add(sid, "second-code", 1_000_000.0)  # refused by the unique index
    count = get_db().execute(
        "SELECT COUNT(*) FROM qr_tickets"
        " WHERE session_id = ? AND used_at IS NULL AND retired_at IS NULL", (sid,)
    ).fetchone()[0]
    assert count == 1


@pytest.mark.parametrize("show, accept", [(0, 60), (30, 20)])
def test_invalid_times_are_refused(app, show, accept):
    with app.app_context(), pytest.raises(ValueError):
        T(TicketRepository(get_db()), show_seconds=show, accept_seconds=accept)


def test_old_database_is_upgraded(app, tmp_path):
    """A database made before the fix (no retired_at column, old index) keeps working."""
    path = tmp_path / "old.sqlite3"
    conn = sqlite3.connect(path)
    conn.executescript("""
        CREATE TABLE sessions (id INTEGER PRIMARY KEY, title TEXT, created_at TEXT, closed_at TEXT);
        CREATE TABLE qr_tickets (id INTEGER PRIMARY KEY AUTOINCREMENT, session_id INTEGER,
            token TEXT UNIQUE, created_at REAL, used_at REAL);
        CREATE UNIQUE INDEX one_unused_ticket_per_session ON qr_tickets (session_id) WHERE used_at IS NULL;
        INSERT INTO qr_tickets (session_id, token, created_at, used_at) VALUES (1, 'old', 1.0, 2.0);
    """)
    conn.close()
    app.config["DATABASE"] = str(path)
    with app.app_context():
        init_db()
        db = get_db()
        columns = {r["name"] for r in db.execute("PRAGMA table_info(qr_tickets)")}
        indexes = {r["name"] for r in db.execute("PRAGMA index_list(qr_tickets)")}
    assert "retired_at" in columns
    assert "one_shown_ticket_per_session" in indexes and "one_unused_ticket_per_session" not in indexes
