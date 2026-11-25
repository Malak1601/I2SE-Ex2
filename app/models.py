"""Domain objects: plain data classes with no database or web code inside."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Student:
    id: int
    name: str


# Check-in modes. The stored values keep their original names ("door", "projector");
# on screen they are called "One-time QR" and "Rotating QR".
MODE_DOOR = "door"            # one-time QR: changes after every scan (projector or door screen)
MODE_PROJECTOR = "projector"  # rotating QR: changes every few seconds, everyone scans at once
MODES = (MODE_DOOR, MODE_PROJECTOR)


@dataclass(frozen=True)
class ClassSession:
    """One lecture. Students can check in only while it is open."""
    id: int
    title: str
    created_at: str
    closed_at: Optional[str] = None
    mode: str = MODE_DOOR

    @property
    def is_open(self) -> bool:
        return self.closed_at is None

    @property
    def is_door_mode(self) -> bool:
        return self.mode == MODE_DOOR


@dataclass(frozen=True)
class CheckIn:
    id: int
    session_id: int
    student_id: int
    student_name: str
    device_id: str
    checked_in_at: str


@dataclass(frozen=True)
class AttendanceRow:
    """One line of the attendance report: a student and (maybe) their check-in time."""
    student: Student
    checked_in_at: Optional[str] = None

    @property
    def present(self) -> bool:
        return self.checked_in_at is not None


@dataclass(frozen=True)
class PhotoCheck:
    """A class photo was counted: people seen vs. students checked in at that moment."""
    id: int
    session_id: int
    taken_at: str
    people_in_photo: int
    checked_in: int
    verdict: str  # 'ok', 'more_checkins' or 'fewer_checkins' (see headcount_service.compare)


@dataclass(frozen=True)
class PollOption:
    id: int
    text: str
    votes: int = 0


@dataclass(frozen=True)
class Poll:
    id: int
    session_id: int
    question: str
    created_at: float
    closes_at: float
    options: tuple[PollOption, ...] = ()

    def is_open(self, now: float) -> bool:
        return now < self.closes_at

    @property
    def total_votes(self) -> int:
        return sum(o.votes for o in self.options)


@dataclass(frozen=True)
class Comment:
    id: int
    session_id: int
    text: str
    created_at: float
