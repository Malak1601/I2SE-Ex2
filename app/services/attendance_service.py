"""Attendance business rules.

This class decides *what is allowed* (e.g. no double check-ins, no check-ins
to a closed session). It knows nothing about HTTP or HTML, so it can be unit
tested on its own.
"""
import sqlite3
from datetime import datetime
from typing import Callable, Iterable

from ..models import MODE_DOOR, MODES, AttendanceRow, CheckIn, ClassSession
from ..repositories import CheckInRepository, SessionRepository, StudentRepository


def now_iso() -> str:
    """Current local time, e.g. '2026-11-24T10:05:12+02:00'."""
    return datetime.now().astimezone().isoformat(timespec="seconds")


class CheckInError(Exception):
    """A check-in was refused. The message is safe to show to the student."""


class AttendanceService:
    def __init__(self, students: StudentRepository, sessions: SessionRepository,
                 checkins: CheckInRepository, clock: Callable[[], str] = now_iso,
                 demo_names: Iterable[str] = ()):
        self._students = students
        self._sessions = sessions
        self._checkins = checkins
        self._clock = clock
        # Demo entries such as "Lecturer (demo)": anyone may check in with them, but they are
        # not students, so they are left out of the class size and the attendance file.
        self._demo_names = frozenset(demo_names)

    # ----- sessions -------------------------------------------------------
    def start_session(self, title: str, mode: str = MODE_DOOR) -> ClassSession:
        if mode not in MODES:
            raise ValueError(f"Unknown check-in mode: {mode!r}")
        title = title.strip() or f"Lecture {self._clock()[:10]}"
        return self._sessions.create(title, self._clock(), mode)

    def set_mode(self, session_id: int, mode: str) -> None:
        """Switch between door mode and projector mode during a lecture."""
        if mode not in MODES:
            raise ValueError(f"Unknown check-in mode: {mode!r}")
        self._sessions.set_mode(session_id, mode)

    def close_session(self, session_id: int) -> None:
        self._sessions.close(session_id, self._clock())

    def get_session(self, session_id: int) -> ClassSession | None:
        return self._sessions.get(session_id)

    def list_sessions(self) -> list[ClassSession]:
        return self._sessions.list_all()

    def list_students(self):
        """Everyone who can check in (the class list plus the demo entries)."""
        return self._students.list_all()

    def class_students(self):
        """The real students only (without the demo entries)."""
        return [s for s in self._students.list_all() if s.name not in self._demo_names]

    # ----- check-in -------------------------------------------------------
    def check_in(self, session_id: int, student_id: int, device_id: str) -> CheckIn:
        session = self._sessions.get(session_id)
        if session is None:
            raise CheckInError("This lecture does not exist.")
        if not session.is_open:
            raise CheckInError("Check-in for this lecture is closed.")

        student = self._students.get(student_id)
        if student is None:
            raise CheckInError("Please choose your name from the list.")

        existing = self._checkins.find_by_device(session_id, device_id)
        if existing is not None:
            raise CheckInError(f"This phone was already used to check in {existing.student_name}.")
        if self._checkins.find_by_student(session_id, student_id) is not None:
            raise CheckInError(f"{student.name} is already checked in.")

        try:
            self._checkins.add(session_id, student_id, device_id, self._clock())
        except sqlite3.IntegrityError:
            # Two requests arrived at the same moment; the database's UNIQUE rule caught it.
            raise CheckInError("You are already checked in.") from None
        return self._checkins.find_by_student(session_id, student_id)

    # ----- reporting ------------------------------------------------------
    def checkins(self, session_id: int) -> list[CheckIn]:
        return self._checkins.list_for_session(session_id)

    def report(self, session_id: int) -> list[AttendanceRow]:
        """Every student in the class (present or absent), sorted by name; no demo entries."""
        times = {c.student_id: c.checked_in_at for c in self._checkins.list_for_session(session_id)}
        return [AttendanceRow(s, times.get(s.id)) for s in self.class_students()]
