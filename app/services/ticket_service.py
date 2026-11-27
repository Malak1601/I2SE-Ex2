"""One-time QR mode (stored as mode "door"): one-time QR tickets.

Idea: the QR code on the screen (projector, or a tablet at the door) works for
exactly ONE scan. The moment a student scans it, it is used up and the screen
shows a new one. A photo of a used code is useless; a photo of a fresh code works only for
the first person, within seconds, and the next student in class sees "already used".
(No QR scheme makes sharing impossible; the photo check covers the rest.)

Rules:
- There is always at most one unused ticket per lecture (the one on the screen).
- A ticket is redeemed by the first phone that opens it; every later attempt fails.
- A ticket nobody scans is replaced on the screen after `show_seconds` (20 s) and is accepted
  for at most `accept_seconds` (60 s) after it appeared (see the class docstring).

Unlike the projector mode (QRTokenService), tickets must be stored in the
database, because "has this code already been used?" is something we have to remember.
"""
import secrets
import time
from typing import Callable

from ..repositories import TicketRepository


class OneTimeTicketService:
    """Two times (both found necessary in the field test with a real phone):

    - `show_seconds` (20 s): an unscanned code is replaced ON THE SCREEN, so a photo of an
      idle screen loses its value quickly.
    - `accept_seconds` (60 s): a code is still ACCEPTED this long after it appeared, if nobody
      used it. A real phone needs several seconds (camera, tap, browser, internet); with a
      single 20 s limit, a scan made just before the code changed was refused.
    """
    OK, USED, EXPIRED, UNKNOWN = "ok", "used", "expired", "unknown"

    def __init__(self, tickets: TicketRepository, show_seconds: int = 20, accept_seconds: int = 60,
                 clock: Callable[[], float] = time.time):
        if show_seconds <= 0 or accept_seconds < show_seconds:
            raise ValueError("need 0 < show_seconds <= accept_seconds")
        self._tickets = tickets
        self.show_seconds = show_seconds
        self.accept_seconds = accept_seconds
        self._clock = clock

    def current_token(self, session_id: int) -> str:
        """The code the screen should show right now (created if needed)."""
        now = self._clock()
        row = self._tickets.shown_ticket(session_id)
        if row is not None and now - row["created_at"] < self.show_seconds:
            return row["token"]
        if row is not None:  # nobody scanned it in time: take it off the screen
            self._tickets.retire(session_id, row["token"], now)
        # 12 random bytes -> 16 URL-safe characters, impossible to guess
        self._tickets.add(session_id, secrets.token_urlsafe(12), now)
        return self._tickets.shown_ticket(session_id)["token"]

    def scans(self, session_id: int) -> int:
        """How many codes phones actually used. The screen compares this number between
        checks, so it says "Code used" only after a real scan, not when an idle code is
        simply replaced (field test: the message appeared every 20 s with nobody scanning)."""
        return self._tickets.used_count(session_id)

    def redeem(self, session_id: int, token: str) -> str:
        """Use up the ticket: "ok" only for the first scan within `accept_seconds`;
        otherwise "used", "expired" or "unknown" (so the phone can show the right message)."""
        if not token:
            return self.UNKNOWN
        now = self._clock()
        return self._tickets.redeem(session_id, token, now, not_before=now - self.accept_seconds)
