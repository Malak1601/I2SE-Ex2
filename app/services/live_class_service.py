"""Features 2 & 3: the live channel between the class and the lecturer.

- PollService     (feature 3): on-the-spot polls, one at a time, closing by themselves.
- FeedbackService (feature 2): anonymous comments/suggestions and the "I'm lost" button.

Shared rule: only a phone that checked in to the lecture can take part. So people
outside the room cannot vote or post, and every phone has one voice.

KISS choices (the lecturer asked for simple tools and warned against wasting class time
on phones): one poll at a time; a poll closes by itself after 2 minutes; the class sees
the results only after it closes (so early votes don't sway the others); comments are
always anonymous, which makes shy students more willing to ask.
"""
import sqlite3
import time
from typing import Callable

from ..models import Comment, Poll
from ..repositories import (CheckInRepository, CommentRepository, LostSignalRepository,
                            PollRepository, SessionRepository)


class LiveClassError(Exception):
    """An action was refused. The message is safe to show to the user."""


class _Participants:
    """Who may take part: phones that checked in to this lecture."""

    def __init__(self, sessions: SessionRepository, checkins: CheckInRepository):
        self._sessions = sessions
        self._checkins = checkins

    def require(self, session_id: int, device_id: str, must_be_open: bool = True) -> None:
        session = self._sessions.get(session_id)
        if session is None:
            raise LiveClassError("This lecture does not exist.")
        if must_be_open and not session.is_open:
            raise LiveClassError("This lecture is closed.")
        if self._checkins.find_by_device(session_id, device_id) is None:
            raise LiveClassError("Check in first (scan the QR code), then you can take part.")


# ----- feature 3: polls ------------------------------------------------------
PRESETS = {
    "understood": ("Did you understand this part?", ["Yes", "Partly", "No"]),
    "pace": ("How is the pace?", ["Too slow", "Just right", "Too fast"]),
    "move_on": ("Can we move on?", ["Yes", "Not yet"]),
}


class PollService:
    MAX_QUESTION = 200
    MAX_OPTION = 60

    def __init__(self, polls: PollRepository, sessions: SessionRepository,
                 checkins: CheckInRepository, duration_seconds: int = 120,
                 clock: Callable[[], float] = time.time):
        self._polls = polls
        self._sessions = sessions
        self._participants = _Participants(sessions, checkins)
        self.duration_seconds = duration_seconds
        self._clock = clock

    def create(self, session_id: int, question: str, options: list[str]) -> Poll:
        question = " ".join(question.split())
        options = [" ".join(o.split()) for o in options]
        options = [o for o in options if o]
        if not question:
            raise LiveClassError("Write a question.")
        if len(question) > self.MAX_QUESTION or any(len(o) > self.MAX_OPTION for o in options):
            raise LiveClassError("The question or an answer is too long.")
        if not 2 <= len(options) <= 4:
            raise LiveClassError("A poll needs 2 to 4 answers.")
        if len(set(options)) != len(options):
            raise LiveClassError("Two answers are the same.")
        session = self._sessions.get(session_id)
        if session is None or not session.is_open:
            raise LiveClassError("Polls can only run during an open lecture.")
        now = self._clock()
        self._polls.close_open_polls(session_id, now)  # only one poll at a time
        poll_id = self._polls.create(session_id, question, options, now, now + self.duration_seconds)
        return self._polls.get(poll_id)

    def create_preset(self, session_id: int, preset: str) -> Poll:
        if preset not in PRESETS:
            raise LiveClassError("Unknown quick poll.")
        question, options = PRESETS[preset]
        return self.create(session_id, question, options)

    def close(self, poll_id: int) -> None:
        poll = self._polls.get(poll_id)
        if poll is not None:
            self._polls.close_open_polls(poll.session_id, self._clock())

    def current(self, session_id: int) -> Poll | None:
        """The open poll, or else the most recent one (to show its results)."""
        return self._polls.latest(session_id)

    def get(self, poll_id: int) -> Poll | None:
        return self._polls.get(poll_id)

    def is_open(self, poll: Poll) -> bool:
        return poll.is_open(self._clock())

    def seconds_left(self, poll: Poll) -> int:
        return max(0, round(poll.closes_at - self._clock()))

    def vote(self, poll_id: int, option_id: int, device_id: str) -> None:
        poll = self._polls.get(poll_id)
        if poll is None:
            raise LiveClassError("This poll does not exist.")
        self._participants.require(poll.session_id, device_id)
        if not poll.is_open(self._clock()):
            raise LiveClassError("This poll is closed.")
        if option_id not in {o.id for o in poll.options}:
            raise LiveClassError("Choose one of the answers.")
        try:
            self._polls.add_vote(poll_id, option_id, device_id)
        except sqlite3.IntegrityError:
            raise LiveClassError("You already voted in this poll.") from None

    def vote_of(self, poll_id: int, device_id: str) -> int | None:
        return self._polls.vote_of(poll_id, device_id)


# ----- feature 2: comments and "I'm lost" ------------------------------------
class FeedbackService:
    MAX_COMMENT = 500
    COMMENT_GAP_SECONDS = 15   # one comment per phone every 15 s (stops spam/flooding)
    LOST_WINDOW_SECONDS = 300  # "I'm lost" counts for 5 minutes, then fades out

    def __init__(self, comments: CommentRepository, lost: LostSignalRepository,
                 sessions: SessionRepository, checkins: CheckInRepository,
                 clock: Callable[[], float] = time.time):
        self._comments = comments
        self._lost = lost
        self._participants = _Participants(sessions, checkins)
        self._clock = clock

    def can_take_part(self, session_id: int, device_id: str) -> bool:
        try:
            self._participants.require(session_id, device_id, must_be_open=False)
            return True
        except LiveClassError:
            return False

    def add_comment(self, session_id: int, device_id: str, text: str) -> Comment:
        # Comments are also accepted after the lecture ("offline"), as long as the phone
        # was checked in to it.
        self._participants.require(session_id, device_id, must_be_open=False)
        text = text.strip()
        if not text:
            raise LiveClassError("Write something first.")
        if len(text) > self.MAX_COMMENT:
            raise LiveClassError(f"Please keep it under {self.MAX_COMMENT} characters.")
        now = self._clock()
        last = self._comments.last_time_by_device(session_id, device_id)
        if last is not None and now - last < self.COMMENT_GAP_SECONDS:
            raise LiveClassError("Please wait a few seconds before sending another comment.")
        return self._comments.add(session_id, text, now, device_id)

    def comments(self, session_id: int, limit: int = 50) -> list[Comment]:
        return self._comments.list_for_session(session_id, limit)

    def press_lost(self, session_id: int, device_id: str) -> None:
        self._participants.require(session_id, device_id)
        self._lost.press(session_id, device_id, self._clock())

    def clear_lost(self, session_id: int, device_id: str) -> None:
        """The student understands again ("I'm OK now")."""
        self._lost.clear(session_id, device_id)

    def is_lost(self, session_id: int, device_id: str) -> bool:
        return self._lost.pressed_since(session_id, device_id,
                                        self._clock() - self.LOST_WINDOW_SECONDS)

    def lost_count(self, session_id: int) -> int:
        return self._lost.count_since(session_id, self._clock() - self.LOST_WINDOW_SECONDS)
