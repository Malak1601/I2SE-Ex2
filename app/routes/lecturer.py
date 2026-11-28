"""Lecturer pages: login, create a lecture, live QR + counter, export."""
import base64
import hmac
from functools import wraps

import qrcode
import qrcode.image.svg
from flask import (Blueprint, Response, abort, current_app, flash, jsonify, redirect,
                   render_template, request, session, url_for)

from ..models import MODE_DOOR, MODES, ClassSession
from ..services import (attendance_service, feedback_service, headcount_service, photo_checks,
                        poll_service, ticket_service, token_service)
from ..services.attendance_service import now_iso
from ..services.export_service import AttendanceExporter
from ..services.headcount_service import DetectorUnavailable, PhotoError, compare
from ..services.live_class_service import PRESETS, LiveClassError

bp = Blueprint("lecturer", __name__, url_prefix="/lecturer")


def lecturer_required(view):
    """Decorator: send anyone who has not entered the PIN to the login page."""
    @wraps(view)
    def wrapper(*args, **kwargs):
        if not session.get("is_lecturer"):
            return redirect(url_for("lecturer.login", next=request.path))
        return view(*args, **kwargs)
    return wrapper


def _get_session_or_404(session_id: int):
    class_session = attendance_service().get_session(session_id)
    if class_session is None:
        abort(404)
    return class_session


def _checkin_url(class_session: ClassSession) -> str:
    """Full URL that goes inside the QR code.

    One-time QR mode ("door"): a one-time ticket (changes after every scan).
    Rotating QR mode ("projector"): a rotating token (changes every few seconds).
    """
    if class_session.is_door_mode:
        token = ticket_service().current_token(class_session.id)
    else:
        token = token_service().current_token(class_session.id)
    base = current_app.config["PUBLIC_BASE_URL"] or request.host_url
    return base.rstrip("/") + url_for("student.checkin", session_id=class_session.id, t=token)


# ----- login ---------------------------------------------------------------
@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        pin = request.form.get("pin", "")
        if hmac.compare_digest(pin, current_app.config["LECTURER_PIN"]):
            session["is_lecturer"] = True
            next_url = request.args.get("next", "")
            # Only follow local paths, never an outside website.
            if not next_url.startswith("/") or next_url.startswith("//"):
                next_url = url_for("lecturer.dashboard")
            return redirect(next_url)
        flash("Wrong PIN.")
    return render_template("lecturer/login.html")


@bp.post("/logout")
def logout():
    session.pop("is_lecturer", None)
    return redirect(url_for("lecturer.login"))


# ----- sessions ------------------------------------------------------------
@bp.get("/")
@lecturer_required
def dashboard():
    service = attendance_service()
    return render_template("lecturer/dashboard.html", sessions=service.list_sessions(),
                           student_count=len(service.class_students()),
                           rotation_seconds=current_app.config["QR_ROTATION_SECONDS"])


@bp.post("/sessions")
@lecturer_required
def create_session():
    mode = request.form.get("mode", MODE_DOOR)
    if mode not in MODES:
        abort(400)
    new = attendance_service().start_session(request.form.get("title", ""), mode)
    return redirect(url_for("lecturer.live", session_id=new.id))


@bp.get("/sessions/<int:session_id>")
@lecturer_required
def live(session_id: int):
    class_session = _get_session_or_404(session_id)
    return render_template("lecturer/live.html", class_session=class_session,
                           latest_check=photo_checks().latest(session_id), presets=PRESETS,
                           rotation_seconds=current_app.config["QR_ROTATION_SECONDS"],
                           ticket_seconds=current_app.config["DOOR_TICKET_SECONDS"])


@bp.post("/sessions/<int:session_id>/mode")
@lecturer_required
def set_mode(session_id: int):
    """Switch one-time QR <-> rotating QR (e.g. a few volunteers first, then everyone)."""
    _get_session_or_404(session_id)
    mode = request.form.get("mode", "")
    if mode not in MODES:
        abort(400)
    attendance_service().set_mode(session_id, mode)
    return redirect(url_for("lecturer.live", session_id=session_id))


@bp.post("/sessions/<int:session_id>/close")
@lecturer_required
def close(session_id: int):
    _get_session_or_404(session_id)
    attendance_service().close_session(session_id)
    return redirect(url_for("lecturer.live", session_id=session_id))


@bp.get("/sessions/<int:session_id>/qr.svg")
@lecturer_required
def qr(session_id: int):
    class_session = _get_session_or_404(session_id)
    resp = Response(_qr_svg(_checkin_url(class_session)), mimetype="image/svg+xml")
    resp.headers["Cache-Control"] = "no-store"  # the code changes, never cache it
    return resp


def _qr_svg(url: str) -> str:
    return qrcode.make(url, image_factory=qrcode.image.svg.SvgPathImage).to_string(encoding="unicode")


@bp.get("/sessions/<int:session_id>/status")
@lecturer_required
def status(session_id: int):
    """JSON polled by the live page (every 0.5 s with the one-time QR, else every 2 s).

    When the check-in URL differs from the one the page already shows (`?known=`), the new QR
    picture is included, so the page needs one round trip instead of two (found in the field
    test: through the internet tunnel each round trip costs ~0.2 s).
    """
    class_session = _get_session_or_404(session_id)
    service = attendance_service()
    checkins = service.checkins(session_id)
    checkin_url = _checkin_url(class_session) if class_session.is_open else None
    new_qr = _qr_svg(checkin_url) if checkin_url and request.args.get("known") != checkin_url else None
    return jsonify(
        qr_svg=new_qr,
        scans=ticket_service().scans(session_id) if class_session.is_door_mode else None,
        open=class_session.is_open,
        mode=class_session.mode,
        present=len(checkins),
        total=len(service.class_students()),
        checkins=[{"name": c.student_name, "time": c.checked_in_at[11:19]} for c in checkins],
        checkin_url=checkin_url,
        seconds_until_rotation=round(token_service().seconds_until_rotation(), 1),
        lost=feedback_service().lost_count(session_id),
        comments=[{"text": c.text, "time": _clock_time(c.created_at)}
                  for c in feedback_service().comments(session_id)],
        poll=_poll_summary(session_id),
    )


def _clock_time(unix_time: float) -> str:
    from datetime import datetime
    return datetime.fromtimestamp(unix_time).strftime("%H:%M")


def _poll_summary(session_id: int) -> dict | None:
    """The lecturer sees the votes live (students only after the poll closes)."""
    polls = poll_service()
    poll = polls.current(session_id)
    if poll is None:
        return None
    return {"id": poll.id, "question": poll.question, "open": polls.is_open(poll),
            "seconds_left": polls.seconds_left(poll), "total": poll.total_votes,
            "options": [{"text": o.text, "votes": o.votes} for o in poll.options]}


# ----- export --------------------------------------------------------------
def _download(data: bytes, filename: str, mimetype: str) -> Response:
    return Response(data, mimetype=mimetype,
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})


@bp.get("/sessions/<int:session_id>/attendance.csv")
@lecturer_required
def export_csv(session_id: int):
    _get_session_or_404(session_id)
    data = AttendanceExporter().to_csv(attendance_service().report(session_id))
    return _download(data, f"attendance_session_{session_id}.csv", "text/csv")


@bp.get("/sessions/<int:session_id>/attendance.xlsx")
@lecturer_required
def export_xlsx(session_id: int):
    class_session = _get_session_or_404(session_id)
    data = AttendanceExporter().to_xlsx(class_session, attendance_service().report(session_id))
    return _download(data, f"attendance_session_{session_id}.xlsx",
                     "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")


# ----- photo check -----------------------------------------------------------
@bp.post("/sessions/<int:session_id>/photo")
@lecturer_required
def photo_check(session_id: int):
    """Count the people in a class photo and compare with the check-ins.

    The photo is processed in memory only: it is shown back once with the boxes
    drawn on it, and never saved. Only the two numbers are stored.
    """
    class_session = _get_session_or_404(session_id)
    upload = request.files.get("photo")
    try:
        result = headcount_service().count(upload.read() if upload else b"")
    except (PhotoError, DetectorUnavailable) as e:
        flash(str(e))
        return redirect(url_for("lecturer.live", session_id=session_id))

    checked_in = len(attendance_service().checkins(session_id))
    comparison = compare(result.count, checked_in,
                         current_app.config["PHOTO_TOLERANCE_PERCENT"])
    photo_checks().add(session_id, now_iso(), result.count, checked_in, comparison.verdict)
    return render_template(
        "lecturer/photo_result.html", class_session=class_session, result=result,
        comparison=comparison,
        image_data=base64.b64encode(result.annotated_jpeg).decode("ascii"),
    )


@bp.app_errorhandler(413)
def upload_too_large(_error):
    # Any upload can hit this (a class photo or a lecture transcript), so the message is general.
    return render_template("student/message.html", title="File too large",
                           message="The file is too large. Please upload a file under 20 MB."), 413


# ----- polls (feature 3) -----------------------------------------------------
@bp.post("/sessions/<int:session_id>/polls")
@lecturer_required
def create_poll(session_id: int):
    _get_session_or_404(session_id)
    polls = poll_service()
    try:
        if request.form.get("preset"):
            polls.create_preset(session_id, request.form["preset"])
        else:
            polls.create(session_id, request.form.get("question", ""),
                         request.form.getlist("option"))
    except LiveClassError as e:
        flash(str(e))
    return redirect(url_for("lecturer.live", session_id=session_id) + "#pulse")


@bp.post("/polls/<int:poll_id>/close")
@lecturer_required
def close_poll(poll_id: int):
    polls = poll_service()
    poll = polls.get(poll_id)
    if poll is None:
        abort(404)
    polls.close(poll_id)
    return redirect(url_for("lecturer.live", session_id=poll.session_id) + "#pulse")


# ----- lecture reports (feature 4) -------------------------------------------
@bp.route("/reports", methods=["GET", "POST"])
@lecturer_required
def reports():
    from ..services import lecture_reports
    from ..services.lecture_report_service import TranscriptError
    service = lecture_reports()
    if request.method == "POST":
        upload = request.files.get("transcript")
        try:
            report_id = service.create(request.form.get("title", ""),
                                       upload.filename if upload else "",
                                       upload.read() if upload else b"")
        except TranscriptError as e:
            flash(str(e))
            return redirect(url_for("lecturer.reports"))
        return redirect(url_for("lecturer.report", report_id=report_id))
    return render_template("lecturer/reports.html", reports=service.list(),
                           ai_name=current_app.extensions["llm"].name)


@bp.get("/reports/<int:report_id>")
@lecturer_required
def report(report_id: int):
    from ..services import lecture_reports
    found = lecture_reports().get(report_id)
    if found is None:
        abort(404)
    return render_template("lecturer/report.html", report=found)


# ----- homework review (feature 5) -------------------------------------------
@bp.route("/homework", methods=["GET", "POST"])
@lecturer_required
def homework():
    """The lecturer's view: review any link, see the class profile and similar submissions."""
    from ..services import homework_reviews
    from ..services.homework_service import HomeworkError
    service = homework_reviews()
    review, error, link = None, None, ""
    if request.method == "POST":
        link = request.form.get("link", "")[:300]
        try:
            review = service.review(link, requester="lecturer")
        except HomeworkError as e:
            error = str(e)
    return render_template("lecturer/homework.html", review=review, error=error, link=link,
                           lecturer_view=True, class_size=service.profile.size(),
                           failed=service.profile.failed(),
                           pairs=service.profile.similar_pairs(0.5))
