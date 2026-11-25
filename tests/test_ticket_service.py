"""Door mode: one-time QR tickets."""
import pytest

from app.db import get_db
from app.repositories import SessionRepository, TicketRepository
from app.services.ticket_service import OneTimeTicketService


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
    """(ticket service, id of a lecture) on the test database."""
    with app.app_context():
        conn = get_db()
        session_id = SessionRepository(conn).create("L", "2026-11-24T10:00:00+02:00").id
        yield OneTimeTicketService(TicketRepository(conn), max_age_seconds=20, clock=clock), session_id


def test_screen_keeps_showing_the_same_code_until_it_is_used(setup):
    tickets, sid = setup
    assert tickets.current_token(sid) == tickets.current_token(sid)


def test_a_code_works_only_once(setup):
    tickets, sid = setup
    token = tickets.current_token(sid)
    assert tickets.redeem(sid, token) is True
    assert tickets.redeem(sid, token) is False  # the friend who got a photo of it


def test_a_new_code_appears_after_a_scan(setup):
    tickets, sid = setup
    first = tickets.current_token(sid)
    tickets.redeem(sid, first)
    second = tickets.current_token(sid)
    assert second != first
    assert tickets.redeem(sid, second) is True


def test_unscanned_code_is_replaced_when_too_old(setup, clock):
    tickets, sid = setup
    old = tickets.current_token(sid)
    clock.t += 20
    assert tickets.redeem(sid, old) is False   # a photo of an idle screen stops working
    assert tickets.current_token(sid) != old


def test_code_is_valid_just_before_it_expires(setup, clock):
    tickets, sid = setup
    token = tickets.current_token(sid)
    clock.t += 19
    assert tickets.redeem(sid, token) is True


def test_code_is_bound_to_its_lecture(app, setup):
    tickets, sid = setup
    other = SessionRepository(get_db()).create("Other", "2026-11-24T10:00:00+02:00").id
    assert tickets.redeem(other, tickets.current_token(sid)) is False


@pytest.mark.parametrize("bad", ["", "made-up-code"])
def test_unknown_codes_are_rejected(setup, bad):
    tickets, sid = setup
    tickets.current_token(sid)
    assert tickets.redeem(sid, bad) is False


def test_only_one_unused_code_per_lecture(app, setup):
    """Even if two screens ask at once, the database keeps a single code on display."""
    tickets, sid = setup
    tickets.current_token(sid)
    TicketRepository(get_db()).add(sid, "second-code", 1_000_000.0)  # refused by the unique index
    count = get_db().execute(
        "SELECT COUNT(*) FROM qr_tickets WHERE session_id = ? AND used_at IS NULL", (sid,)
    ).fetchone()[0]
    assert count == 1


def test_max_age_must_be_positive(app):
    with app.app_context(), pytest.raises(ValueError):
        OneTimeTicketService(TicketRepository(get_db()), max_age_seconds=0)
