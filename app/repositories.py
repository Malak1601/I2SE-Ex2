"""Repositories: the only classes that contain SQL.

Each repository turns database rows into model objects, so the rest of the
app never deals with SQL directly (the "Repository" design pattern).
"""
import sqlite3
from typing import Iterable, Optional

from .models import (MODE_DOOR, CheckIn, ClassSession, Comment, PhotoCheck, Poll, PollOption,
                     Student)


class StudentRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def list_all(self) -> list[Student]:
        rows = self._conn.execute("SELECT id, name FROM students ORDER BY name").fetchall()
        return [Student(r["id"], r["name"]) for r in rows]

    def get(self, student_id: int) -> Optional[Student]:
        r = self._conn.execute("SELECT id, name FROM students WHERE id = ?", (student_id,)).fetchone()
        return Student(r["id"], r["name"]) if r else None

    def count(self) -> int:
        return self._conn.execute("SELECT COUNT(*) FROM students").fetchone()[0]

    def add_many(self, names: Iterable[str]) -> int:
        """Insert names that are not in the table yet. Returns how many were added."""
        before = self.count()
        self._conn.executemany(
            "INSERT OR IGNORE INTO students (name) VALUES (?)", [(n,) for n in names]
        )
        self._conn.commit()
        return self.count() - before


class SessionRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    @staticmethod
    def _to_model(r: sqlite3.Row) -> ClassSession:
        return ClassSession(r["id"], r["title"], r["created_at"], r["closed_at"], r["mode"])

    def create(self, title: str, created_at: str, mode: str = MODE_DOOR) -> ClassSession:
        cur = self._conn.execute(
            "INSERT INTO sessions (title, created_at, mode) VALUES (?, ?, ?)",
            (title, created_at, mode),
        )
        self._conn.commit()
        return ClassSession(cur.lastrowid, title, created_at, None, mode)

    def set_mode(self, session_id: int, mode: str) -> None:
        self._conn.execute("UPDATE sessions SET mode = ? WHERE id = ?", (mode, session_id))
        self._conn.commit()

    def get(self, session_id: int) -> Optional[ClassSession]:
        r = self._conn.execute("SELECT * FROM sessions WHERE id = ?", (session_id,)).fetchone()
        return self._to_model(r) if r else None

    def list_all(self) -> list[ClassSession]:
        rows = self._conn.execute("SELECT * FROM sessions ORDER BY id DESC").fetchall()
        return [self._to_model(r) for r in rows]

    def close(self, session_id: int, closed_at: str) -> None:
        self._conn.execute(
            "UPDATE sessions SET closed_at = ? WHERE id = ? AND closed_at IS NULL",
            (closed_at, session_id),
        )
        self._conn.commit()


class CheckInRepository:
    _SELECT = """
        SELECT c.id, c.session_id, c.student_id, s.name AS student_name,
               c.device_id, c.checked_in_at
        FROM checkins c JOIN students s ON s.id = c.student_id
    """

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    @staticmethod
    def _to_model(r: sqlite3.Row) -> CheckIn:
        return CheckIn(r["id"], r["session_id"], r["student_id"], r["student_name"],
                       r["device_id"], r["checked_in_at"])

    def add(self, session_id: int, student_id: int, device_id: str, checked_in_at: str) -> None:
        """Raises sqlite3.IntegrityError if the student or device already checked in."""
        self._conn.execute(
            "INSERT INTO checkins (session_id, student_id, device_id, checked_in_at)"
            " VALUES (?, ?, ?, ?)",
            (session_id, student_id, device_id, checked_in_at),
        )
        self._conn.commit()

    def list_for_session(self, session_id: int) -> list[CheckIn]:
        rows = self._conn.execute(
            self._SELECT + " WHERE c.session_id = ? ORDER BY c.checked_in_at, c.id", (session_id,)
        ).fetchall()
        return [self._to_model(r) for r in rows]

    def find_by_student(self, session_id: int, student_id: int) -> Optional[CheckIn]:
        r = self._conn.execute(
            self._SELECT + " WHERE c.session_id = ? AND c.student_id = ?", (session_id, student_id)
        ).fetchone()
        return self._to_model(r) if r else None

    def find_by_device(self, session_id: int, device_id: str) -> Optional[CheckIn]:
        r = self._conn.execute(
            self._SELECT + " WHERE c.session_id = ? AND c.device_id = ?", (session_id, device_id)
        ).fetchone()
        return self._to_model(r) if r else None


class TicketRepository:
    """One-time QR tickets for door mode."""

    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def shown_ticket(self, session_id: int) -> Optional[sqlite3.Row]:
        """The ticket currently on the screen (not used and not retired), if any."""
        return self._conn.execute(
            "SELECT token, created_at FROM qr_tickets"
            " WHERE session_id = ? AND used_at IS NULL AND retired_at IS NULL",
            (session_id,),
        ).fetchone()

    def add(self, session_id: int, token: str, created_at: float) -> None:
        # OR IGNORE: if another request created the unused ticket a moment ago,
        # the unique index refuses this one and the caller simply reads that one.
        self._conn.execute(
            "INSERT OR IGNORE INTO qr_tickets (session_id, token, created_at) VALUES (?, ?, ?)",
            (session_id, token, created_at),
        )
        self._conn.commit()

    def used_count(self, session_id: int) -> int:
        """How many codes of this lecture were actually used by a phone."""
        return self._conn.execute(
            "SELECT COUNT(*) FROM qr_tickets WHERE session_id = ? AND used_at IS NOT NULL",
            (session_id,),
        ).fetchone()[0]

    def retire(self, session_id: int, token: str, retired_at: float) -> None:
        """Take a ticket off the screen because nobody scanned it in time. It is NOT used:
        a phone that read it just before can still use it (within the acceptance time)."""
        self._conn.execute(
            "UPDATE qr_tickets SET retired_at = ?"
            " WHERE session_id = ? AND token = ? AND used_at IS NULL AND retired_at IS NULL",
            (retired_at, session_id, token),
        )
        self._conn.commit()

    def redeem(self, session_id: int, token: str, now: float, not_before: float) -> str:
        """Use the ticket. Returns "ok" only for the FIRST phone that scans it in time;
        otherwise "used" (someone was first), "expired" (too old) or "unknown".

        The UPDATE is a single statement, which the database runs atomically: if two
        phones scan at the same moment, only one of them changes the row (rowcount 1);
        the other finds used_at already set and changes nothing (rowcount 0).
        """
        cur = self._conn.execute(
            "UPDATE qr_tickets SET used_at = ?"
            " WHERE session_id = ? AND token = ? AND used_at IS NULL AND created_at > ?",
            (now, session_id, token, not_before),
        )
        self._conn.commit()
        if cur.rowcount == 1:
            return "ok"
        row = self._conn.execute(
            "SELECT used_at FROM qr_tickets WHERE session_id = ? AND token = ?",
            (session_id, token),
        ).fetchone()
        if row is None:
            return "unknown"
        return "used" if row["used_at"] is not None else "expired"


class PhotoCheckRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def add(self, session_id: int, taken_at: str, people_in_photo: int, checked_in: int,
            verdict: str) -> PhotoCheck:
        cur = self._conn.execute(
            "INSERT INTO photo_checks (session_id, taken_at, people_in_photo, checked_in, verdict)"
            " VALUES (?, ?, ?, ?, ?)",
            (session_id, taken_at, people_in_photo, checked_in, verdict),
        )
        self._conn.commit()
        return PhotoCheck(cur.lastrowid, session_id, taken_at, people_in_photo, checked_in, verdict)

    def latest(self, session_id: int) -> Optional[PhotoCheck]:
        r = self._conn.execute(
            "SELECT * FROM photo_checks WHERE session_id = ? ORDER BY id DESC LIMIT 1", (session_id,)
        ).fetchone()
        return PhotoCheck(r["id"], r["session_id"], r["taken_at"], r["people_in_photo"],
                          r["checked_in"], r["verdict"]) if r else None


class PollRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def create(self, session_id: int, question: str, options: list[str], created_at: float,
               closes_at: float) -> int:
        cur = self._conn.execute(
            "INSERT INTO polls (session_id, question, created_at, closes_at) VALUES (?, ?, ?, ?)",
            (session_id, question, created_at, closes_at),
        )
        poll_id = cur.lastrowid
        self._conn.executemany(
            "INSERT INTO poll_options (poll_id, position, text) VALUES (?, ?, ?)",
            [(poll_id, i, text) for i, text in enumerate(options)],
        )
        self._conn.commit()
        return poll_id

    def get(self, poll_id: int) -> Optional[Poll]:
        r = self._conn.execute("SELECT * FROM polls WHERE id = ?", (poll_id,)).fetchone()
        if r is None:
            return None
        options = self._conn.execute(
            """SELECT o.id, o.text, COUNT(v.device_id) AS votes
               FROM poll_options o LEFT JOIN votes v ON v.option_id = o.id
               WHERE o.poll_id = ? GROUP BY o.id ORDER BY o.position""",
            (poll_id,),
        ).fetchall()
        return Poll(r["id"], r["session_id"], r["question"], r["created_at"], r["closes_at"],
                    tuple(PollOption(o["id"], o["text"], o["votes"]) for o in options))

    def latest(self, session_id: int) -> Optional[Poll]:
        r = self._conn.execute(
            "SELECT id FROM polls WHERE session_id = ? ORDER BY id DESC LIMIT 1", (session_id,)
        ).fetchone()
        return self.get(r["id"]) if r else None

    def close_open_polls(self, session_id: int, now: float) -> None:
        self._conn.execute(
            "UPDATE polls SET closes_at = ? WHERE session_id = ? AND closes_at > ?",
            (now, session_id, now),
        )
        self._conn.commit()

    def add_vote(self, poll_id: int, option_id: int, device_id: str) -> None:
        """Raises sqlite3.IntegrityError if this phone already voted in this poll."""
        self._conn.execute(
            "INSERT INTO votes (poll_id, option_id, device_id) VALUES (?, ?, ?)",
            (poll_id, option_id, device_id),
        )
        self._conn.commit()

    def vote_of(self, poll_id: int, device_id: str) -> Optional[int]:
        r = self._conn.execute(
            "SELECT option_id FROM votes WHERE poll_id = ? AND device_id = ?", (poll_id, device_id)
        ).fetchone()
        return r["option_id"] if r else None


class CommentRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def add(self, session_id: int, text: str, created_at: float, device_id: str) -> Comment:
        cur = self._conn.execute(
            "INSERT INTO comments (session_id, text, created_at, device_id) VALUES (?, ?, ?, ?)",
            (session_id, text, created_at, device_id),
        )
        self._conn.commit()
        return Comment(cur.lastrowid, session_id, text, created_at)

    def list_for_session(self, session_id: int, limit: int = 50) -> list[Comment]:
        rows = self._conn.execute(
            "SELECT id, session_id, text, created_at FROM comments WHERE session_id = ?"
            " ORDER BY id DESC LIMIT ?", (session_id, limit),
        ).fetchall()
        return [Comment(r["id"], r["session_id"], r["text"], r["created_at"]) for r in rows]

    def last_time_by_device(self, session_id: int, device_id: str) -> Optional[float]:
        r = self._conn.execute(
            "SELECT MAX(created_at) AS t FROM comments WHERE session_id = ? AND device_id = ?",
            (session_id, device_id),
        ).fetchone()
        return r["t"]


class LostSignalRepository:
    def __init__(self, conn: sqlite3.Connection):
        self._conn = conn

    def press(self, session_id: int, device_id: str, now: float) -> None:
        self._conn.execute(
            "INSERT INTO lost_signals (session_id, device_id, pressed_at) VALUES (?, ?, ?)"
            " ON CONFLICT (session_id, device_id) DO UPDATE SET pressed_at = excluded.pressed_at",
            (session_id, device_id, now),
        )
        self._conn.commit()

    def clear(self, session_id: int, device_id: str) -> None:
        self._conn.execute("DELETE FROM lost_signals WHERE session_id = ? AND device_id = ?",
                           (session_id, device_id))
        self._conn.commit()

    def count_since(self, session_id: int, since: float) -> int:
        return self._conn.execute(
            "SELECT COUNT(*) FROM lost_signals WHERE session_id = ? AND pressed_at > ?",
            (session_id, since),
        ).fetchone()[0]

    def pressed_since(self, session_id: int, device_id: str, since: float) -> bool:
        return self._conn.execute(
            "SELECT 1 FROM lost_signals WHERE session_id = ? AND device_id = ? AND pressed_at > ?",
            (session_id, device_id, since),
        ).fetchone() is not None
