"""Student pages: scan the QR code -> choose your name -> checked in.

Flow:
1. GET  /checkin/<id>?t=<token>  The QR code opens this. If the token is valid,
   the student gets a "pass" (stored in their session cookie) valid for a few
   minutes, so they have time to find their name even after the QR changes.
   - One-time QR mode ("door"): the token is a one-time ticket; opening it uses it up.
   - Projector mode: the token is a rotating code that changes every few seconds.
2. POST /checkin/<id>            Checks the pass and records the check-in.

Each phone gets a random `device_id` cookie, so one phone cannot check in
several friends.
"""
import time
import uuid

from flask import Blueprint, current_app, g, jsonify, render_template, request, session, url_for

from ..models import ClassSession
from ..services import (attendance_service, feedback_service, poll_service, ticket_service,
                        token_service)
from ..services.attendance_service import CheckInError
from ..services.live_class_service import LiveClassError

bp = Blueprint("student", __name__)

DEVICE_COOKIE = "device_id"
ONE_YEAR = 365 * 24 * 3600


def _device_id() -> tuple[str, bool]:
    """Return (device_id, is_new). Computed once per request and remembered in `g`."""
    if "device" not in g:
        existing = request.cookies.get(DEVICE_COOKIE, "")
        if len(existing) == 32 and existing.isalnum():
            g.device = (existing, False)
        else:
            g.device = (uuid.uuid4().hex, True)
    return g.device


def _render(template: str, status: int = 200, **context):
    """Render a page and make sure the phone keeps its device cookie."""
    device_id, is_new = _device_id()
    resp = current_app.make_response((render_template(template, **context), status))
    if is_new:
        # Secure (https only) when the request is https, or the app runs on an https address
        # behind a tunnel (the tunnel talks to us over plain http on this computer).
        secure = request.is_secure or current_app.config.get("SESSION_COOKIE_SECURE", False)
        resp.set_cookie(DEVICE_COOKIE, device_id, max_age=ONE_YEAR, httponly=True,
                        samesite="Lax", secure=secure)
    return resp


def _has_valid_pass(session_id: int) -> bool:
    p = session.get("checkin_pass")
    max_age = current_app.config["CHECKIN_PASS_SECONDS"]
    return bool(p) and p.get("sid") == session_id and time.time() - p.get("at", 0) <= max_age


def _check_token(class_session: ClassSession, token: str) -> str:
    """"ok", or why the code was refused: "used", "expired" or "unknown"."""
    if class_session.is_door_mode:
        return ticket_service().redeem(class_session.id, token)
    return "ok" if token_service().is_valid(class_session.id, token) else "expired"


def _expired_page(reason: str = "expired"):
    if reason == "used":
        title = "Code already used"
        message = ("Someone already used this code (each code works once). "
                   "Scan the new code on the screen.")
    else:
        title = "QR code expired"
        message = "This code is no longer valid. Scan the code on the screen now."
    return _render("student/message.html", 403, title=title, message=message)


@bp.get("/checkin/<int:session_id>")
def checkin(session_id: int):
    service = attendance_service()
    class_session = service.get_session(session_id)
    if class_session is None:
        return _render("student/message.html", 404, title="Not found",
                       message="This lecture does not exist.")
    if not class_session.is_open:
        return _render("student/message.html", 403, title="Closed",
                       message="Check-in for this lecture is closed.")

    # A phone that already holds a pass (e.g. the student refreshed the page) does not
    # need a new code. This also keeps a refresh from using up the next one-time ticket.
    if not _has_valid_pass(session_id):
        result = _check_token(class_session, request.args.get("t", ""))
        if result != "ok":
            return _expired_page(result)
        session["checkin_pass"] = {"sid": session_id, "at": time.time()}

    return _render("student/checkin.html", class_session=class_session,
                   students=service.list_students())


@bp.post("/checkin/<int:session_id>")
def submit(session_id: int):
    if not _has_valid_pass(session_id):
        return _expired_page()

    try:
        student_id = int(request.form.get("student_id", ""))
    except ValueError:
        student_id = -1

    device_id, _ = _device_id()
    try:
        record = attendance_service().check_in(session_id, student_id, device_id)
    except CheckInError as e:
        return _render("student/message.html", 409, title="Not checked in", message=str(e))

    session.pop("checkin_pass", None)  # one pass = one check-in
    return _render("student/message.html", title="You're checked in ✔",
                   student_name=record.student_name,
                   message=f"Checked in at {record.checked_in_at[11:16]}.", success=True,
                   link_url=url_for("student.class_page", session_id=session_id),
                   link_text="Open the class page (polls, questions)")


# ----- the class page: polls, comments, "I'm lost" (features 2 & 3) ---------
@bp.get("/lecture/<int:session_id>")
def class_page(session_id: int):
    class_session = attendance_service().get_session(session_id)
    device_id, _ = _device_id()
    if class_session is None or not feedback_service().can_take_part(session_id, device_id):
        return _render("student/message.html", 403, title="Check in first",
                       message="Scan the QR code on the screen to check in, then you can take part.")
    return _render("student/class.html", class_session=class_session)


def _poll_state(session_id: int, device_id: str) -> dict | None:
    polls = poll_service()
    poll = polls.current(session_id)
    if poll is None:
        return None
    is_open = polls.is_open(poll)
    state = {
        "id": poll.id,
        "question": poll.question,
        "open": is_open,
        "seconds_left": polls.seconds_left(poll),
        "my_vote": polls.vote_of(poll.id, device_id),
        "options": [{"id": o.id, "text": o.text} for o in poll.options],
    }
    if not is_open:  # results only after the poll closes, so early votes don't sway others
        state["results"] = {"total": poll.total_votes,
                            "votes": {o.id: o.votes for o in poll.options}}
    return state


@bp.get("/lecture/<int:session_id>/state")
def class_state(session_id: int):
    """Polled every few seconds by the class page."""
    device_id, _ = _device_id()
    feedback = feedback_service()
    if not feedback.can_take_part(session_id, device_id):
        return jsonify(error="Check in first."), 403
    class_session = attendance_service().get_session(session_id)
    return jsonify(open=class_session.is_open,
                   lost=feedback.is_lost(session_id, device_id),
                   poll=_poll_state(session_id, device_id))


def _action(fn):
    """Run a student action and answer in JSON: {ok: true} or {error: "..."}."""
    try:
        fn()
    except LiveClassError as e:
        return jsonify(error=str(e)), 400
    return jsonify(ok=True)


def _int_field(name: str) -> int:
    try:
        return int(request.form.get(name, ""))
    except ValueError:
        return -1


@bp.post("/lecture/<int:session_id>/vote")
def vote(session_id: int):
    device_id, _ = _device_id()
    poll_id = _int_field("poll_id")
    poll = poll_service().get(poll_id)
    if poll is None or poll.session_id != session_id:
        return jsonify(error="This poll does not exist."), 400
    return _action(lambda: poll_service().vote(poll_id, _int_field("option_id"), device_id))


@bp.post("/lecture/<int:session_id>/comment")
def comment(session_id: int):
    device_id, _ = _device_id()
    return _action(lambda: feedback_service().add_comment(
        session_id, device_id, request.form.get("text", "")))


@bp.post("/lecture/<int:session_id>/lost")
def lost(session_id: int):
    device_id, _ = _device_id()
    feedback = feedback_service()
    if request.form.get("action") == "clear":
        return _action(lambda: feedback.clear_lost(session_id, device_id))
    return _action(lambda: feedback.press_lost(session_id, device_id))


# ----- homework review (feature 5) -------------------------------------------
@bp.route("/homework", methods=["GET", "POST"])
def homework():
    """Students paste their repository link and get a review compared with the class.

    The comparison is anonymous: a student never sees which other submission is similar.
    """
    from ..services import homework_reviews
    from ..services.homework_service import HomeworkError
    review, error, link = None, None, ""
    if request.method == "POST":
        link = request.form.get("link", "")[:300]
        device_id, _ = _device_id()
        try:
            review = homework_reviews().review(link, requester=device_id)
        except HomeworkError as e:
            error = str(e)
    return _render("student/homework.html", review=review, error=error, link=link,
                   lecturer_view=False)
