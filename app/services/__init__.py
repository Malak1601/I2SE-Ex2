"""Helpers that build service objects for the current request.

Routes call these instead of creating repositories themselves, so the
"wiring" lives in one place.
"""
from flask import current_app

from ..config import extra_student_names
from ..db import get_db
from ..repositories import (CheckInRepository, CommentRepository, LostSignalRepository,
                            PhotoCheckRepository, PollRepository, SessionRepository,
                            StudentRepository, TicketRepository)
from .attendance_service import AttendanceService
from .headcount_service import HeadcountService
from .live_class_service import FeedbackService, PollService
from .ticket_service import OneTimeTicketService
from .token_service import QRTokenService


def attendance_service() -> AttendanceService:
    conn = get_db()
    return AttendanceService(StudentRepository(conn), SessionRepository(conn),
                             CheckInRepository(conn),
                             demo_names=extra_student_names(current_app.config["EXTRA_STUDENTS"]))


def token_service() -> QRTokenService:
    cfg = current_app.config
    return QRTokenService(cfg["SECRET_KEY"], cfg["QR_ROTATION_SECONDS"])


def ticket_service() -> OneTimeTicketService:
    cfg = current_app.config
    return OneTimeTicketService(TicketRepository(get_db()), cfg["DOOR_TICKET_SECONDS"],
                                cfg["DOOR_TICKET_ACCEPT_SECONDS"])


def headcount_service() -> HeadcountService:
    # The detector is created once per app (see create_app) so the model loads only once.
    return HeadcountService(current_app.extensions["people_detector"])


def photo_checks() -> PhotoCheckRepository:
    return PhotoCheckRepository(get_db())


def poll_service() -> PollService:
    conn = get_db()
    return PollService(PollRepository(conn), SessionRepository(conn), CheckInRepository(conn),
                       current_app.config["POLL_SECONDS"])


def feedback_service() -> FeedbackService:
    conn = get_db()
    return FeedbackService(CommentRepository(conn), LostSignalRepository(conn),
                           SessionRepository(conn), CheckInRepository(conn))


def lecture_reports():
    from .lecture_report_service import LectureReportService
    return LectureReportService(get_db(), current_app.extensions["llm"])


def homework_reviews():
    from .homework_service import HomeworkReviewService
    return HomeworkReviewService(get_db(), current_app.extensions["llm"])
