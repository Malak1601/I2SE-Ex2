"""Features 2 & 3: polls, anonymous comments and the "I'm lost" button."""
import re

import pytest

from app.db import get_db
from app.repositories import (CheckInRepository, CommentRepository, LostSignalRepository,
                              PollRepository, SessionRepository)
from app.services.live_class_service import FeedbackService, LiveClassError, PollService


class Clock:
    def __init__(self):
        self.t = 1_000_000.0

    def __call__(self):
        return self.t


@pytest.fixture
def setup(app):
    """A lecture with Alice checked in from 'phone-a'; 'phone-x' did not check in."""
    with app.app_context():
        conn = get_db()
        sessions, checkins = SessionRepository(conn), CheckInRepository(conn)
        sid = sessions.create("L", "2026-11-26T10:00:00+02:00").id
        checkins.add(sid, 1, "phone-a", "2026-11-26T10:01:00+02:00")
        clock = Clock()
        polls = PollService(PollRepository(conn), sessions, checkins, 120, clock)
        feedback = FeedbackService(CommentRepository(conn), LostSignalRepository(conn),
                                   sessions, checkins, clock)
        yield polls, feedback, sid, clock, sessions


# ----- polls -----------------------------------------------------------------
def test_vote_and_see_the_count(setup):
    polls, _, sid, _, _ = setup
    poll = polls.create(sid, "Clear?", ["Yes", "No"])
    polls.vote(poll.id, poll.options[0].id, "phone-a")
    assert [o.votes for o in polls.get(poll.id).options] == [1, 0]


def test_one_vote_per_phone(setup):
    polls, _, sid, _, _ = setup
    poll = polls.create(sid, "Clear?", ["Yes", "No"])
    polls.vote(poll.id, poll.options[0].id, "phone-a")
    with pytest.raises(LiveClassError, match="already voted"):
        polls.vote(poll.id, poll.options[1].id, "phone-a")


def test_only_checked_in_phones_can_vote(setup):
    polls, _, sid, _, _ = setup
    poll = polls.create(sid, "Clear?", ["Yes", "No"])
    with pytest.raises(LiveClassError, match="Check in first"):
        polls.vote(poll.id, poll.options[0].id, "phone-x")


def test_poll_closes_by_itself_after_two_minutes(setup):
    polls, _, sid, clock, _ = setup
    poll = polls.create(sid, "Clear?", ["Yes", "No"])
    clock.t += 120
    assert not polls.is_open(polls.get(poll.id))
    with pytest.raises(LiveClassError, match="closed"):
        polls.vote(poll.id, poll.options[0].id, "phone-a")


def test_a_new_poll_closes_the_previous_one(setup):
    polls, _, sid, _, _ = setup
    first = polls.create(sid, "First?", ["A", "B"])
    second = polls.create_preset(sid, "pace")
    assert not polls.is_open(polls.get(first.id)) and polls.is_open(second)
    assert polls.current(sid).id == second.id


def test_lecturer_can_close_a_poll_early(setup):
    polls, _, sid, _, _ = setup
    poll = polls.create(sid, "Clear?", ["Yes", "No"])
    polls.close(poll.id)
    assert not polls.is_open(polls.get(poll.id))


def test_vote_must_be_one_of_the_answers(setup):
    polls, _, sid, _, _ = setup
    poll = polls.create(sid, "Clear?", ["Yes", "No"])
    other = polls.create(sid, "Other?", ["X", "Y"])
    with pytest.raises(LiveClassError):
        polls.vote(other.id, poll.options[0].id, "phone-a")  # answer from another poll


@pytest.mark.parametrize("question, options", [
    ("", ["Yes", "No"]),                 # no question
    ("Q?", ["Only one"]),                # too few answers
    ("Q?", ["1", "2", "3", "4", "5"]),   # too many answers
    ("Q?", ["Same", " Same "]),          # duplicate answers
    ("Q" * 201, ["Yes", "No"]),          # too long
])
def test_invalid_polls_are_refused(setup, question, options):
    polls, _, sid, _, _ = setup
    with pytest.raises(LiveClassError):
        polls.create(sid, question, options)


def test_empty_optional_answers_are_ignored(setup):
    polls, _, sid, _, _ = setup
    poll = polls.create(sid, "Q?", ["Yes", "No", "", "  "])
    assert [o.text for o in poll.options] == ["Yes", "No"]


def test_no_polls_after_the_lecture_is_closed(setup):
    polls, _, sid, clock, sessions = setup
    sessions.close(sid, "2026-11-26T12:00:00+02:00")
    with pytest.raises(LiveClassError):
        polls.create(sid, "Q?", ["Yes", "No"])


# ----- comments --------------------------------------------------------------
def test_comment_is_stored_without_the_student(setup):
    _, feedback, sid, _, _ = setup
    feedback.add_comment(sid, "phone-a", "  Can you repeat the last slide?  ")
    [comment] = feedback.comments(sid)
    assert comment.text == "Can you repeat the last slide?"
    assert not hasattr(comment, "device_id") and not hasattr(comment, "student_id")


def test_comments_are_limited_to_one_every_15_seconds(setup):
    _, feedback, sid, clock, _ = setup
    feedback.add_comment(sid, "phone-a", "first")
    with pytest.raises(LiveClassError, match="wait"):
        feedback.add_comment(sid, "phone-a", "second")
    clock.t += 15
    feedback.add_comment(sid, "phone-a", "second")
    assert [c.text for c in feedback.comments(sid)] == ["second", "first"]  # newest first


def test_comments_are_still_accepted_after_the_lecture(setup):
    _, feedback, sid, _, sessions = setup
    sessions.close(sid, "2026-11-26T12:00:00+02:00")
    feedback.add_comment(sid, "phone-a", "Suggestion for next time")  # "offline" feedback


@pytest.mark.parametrize("text", ["", "   ", "x" * 501])
def test_empty_or_huge_comments_are_refused(setup, text):
    _, feedback, sid, _, _ = setup
    with pytest.raises(LiveClassError):
        feedback.add_comment(sid, "phone-a", text)


def test_strangers_cannot_comment(setup):
    _, feedback, sid, _, _ = setup
    with pytest.raises(LiveClassError, match="Check in first"):
        feedback.add_comment(sid, "phone-x", "spam")


# ----- "I'm lost" ------------------------------------------------------------
def test_lost_counts_phones_and_fades_after_5_minutes(setup):
    _, feedback, sid, clock, _ = setup
    feedback.press_lost(sid, "phone-a")
    feedback.press_lost(sid, "phone-a")          # pressing twice still counts once
    assert feedback.lost_count(sid) == 1 and feedback.is_lost(sid, "phone-a")
    clock.t += 300
    assert feedback.lost_count(sid) == 0


def test_student_can_say_they_understand_again(setup):
    _, feedback, sid, _, _ = setup
    feedback.press_lost(sid, "phone-a")
    feedback.clear_lost(sid, "phone-a")
    assert feedback.lost_count(sid) == 0


def test_strangers_cannot_press_lost(setup):
    _, feedback, sid, _, _ = setup
    with pytest.raises(LiveClassError):
        feedback.press_lost(sid, "phone-x")


# ----- through the web pages -------------------------------------------------
def checked_in_phone(app, lecturer):
    """Start a lecture and check Alice in from a new phone. Returns (phone, session id)."""
    from tests.test_routes import alice_option_id, current_token, start_lecture
    sid = start_lecture(lecturer)
    phone = app.test_client()
    page = phone.get(f"/checkin/{sid}?t={current_token(app, sid)}")
    resp = phone.post(f"/checkin/{sid}", data={"student_id": alice_option_id(page.text)})
    assert f"/lecture/{sid}" in resp.text   # the success page links to the class page
    return phone, sid


def test_full_class_flow(app, lecturer):
    phone, sid = checked_in_phone(app, lecturer)
    assert phone.get(f"/lecture/{sid}").status_code == 200

    lecturer.post(f"/lecturer/sessions/{sid}/polls", data={"preset": "understood"})
    poll = phone.get(f"/lecture/{sid}/state").get_json()["poll"]
    assert poll["open"] and "results" not in poll           # no results before it closes
    yes = poll["options"][0]["id"]
    assert phone.post(f"/lecture/{sid}/vote", data={"poll_id": poll["id"], "option_id": yes}).get_json() == {"ok": True}
    again = phone.post(f"/lecture/{sid}/vote", data={"poll_id": poll["id"], "option_id": yes})
    assert again.status_code == 400 and "already voted" in again.get_json()["error"]

    phone.post(f"/lecture/{sid}/comment", data={"text": "<b>Great</b> example!"})
    phone.post(f"/lecture/{sid}/lost", data={"action": "press"})

    status = lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()
    assert status["lost"] == 1
    assert status["comments"][0]["text"] == "<b>Great</b> example!"  # shown as text, not HTML
    assert status["poll"]["total"] == 1 and status["poll"]["options"][0]["votes"] == 1

    lecturer.post(f"/lecturer/polls/{poll['id']}/close")
    closed = phone.get(f"/lecture/{sid}/state").get_json()["poll"]
    assert not closed["open"] and closed["results"]["total"] == 1 and closed["my_vote"] == yes


def test_class_page_needs_a_check_in(app, lecturer):
    _, sid = checked_in_phone(app, lecturer)
    stranger = app.test_client()
    assert stranger.get(f"/lecture/{sid}").status_code == 403
    assert stranger.get(f"/lecture/{sid}/state").status_code == 403
    assert stranger.post(f"/lecture/{sid}/comment", data={"text": "hi"}).status_code == 400


def test_vote_for_a_poll_of_another_lecture_is_refused(app, lecturer):
    phone, sid = checked_in_phone(app, lecturer)
    from tests.test_routes import start_lecture
    other = start_lecture(lecturer, title="Other")
    lecturer.post(f"/lecturer/sessions/{other}/polls", data={"preset": "pace"})
    lecturer.post(f"/lecturer/sessions/{sid}/polls", data={"preset": "pace"})
    other_poll_id = 1  # the first poll created, which belongs to the other lecture
    resp = phone.post(f"/lecture/{sid}/vote", data={"poll_id": other_poll_id, "option_id": 1})
    assert resp.status_code == 400


def test_bad_custom_poll_shows_a_message(app, lecturer):
    _, sid = checked_in_phone(app, lecturer)
    lecturer.post(f"/lecturer/sessions/{sid}/polls", data={"question": "Q?", "option": ["Only one"]})
    assert "2 to 4 answers" in lecturer.get(f"/lecturer/sessions/{sid}").text


def test_students_cannot_create_or_close_polls(app, lecturer):
    phone, sid = checked_in_phone(app, lecturer)
    assert phone.post(f"/lecturer/sessions/{sid}/polls", data={"preset": "pace"}).status_code == 302
    assert lecturer.get(f"/lecturer/sessions/{sid}/status").get_json()["poll"] is None
