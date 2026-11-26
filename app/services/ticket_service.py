"""One-time QR mode (stored as mode "door"): one-time QR tickets.

Idea: the QR code on the screen (projector, or a tablet at the door) works for
exactly ONE scan. The moment a student scans it, it is used up and the screen
shows a new one. A photo of a used code is useless; a photo of a fresh code works only for
the first person, within seconds, and the next student in class sees "already used".
(No QR scheme makes sharing impossible; the photo check covers the rest.)

Rules:
- There is always at most one unused ticket per lecture (the one on the screen).
- A ticket is redeemed by the first phone that opens it; every later attempt fails.
- A ticket nobody scans is replaced after `max_age_seconds`, so a photo of a
  code that sat unused on the screen also stops working quickly.

Unlike the projector mode (QRTokenService), tickets must be stored in the
database, because "has this code already been used?" is something we have to remember.
"""
import secrets
import time
from typing import Callable

from ..repositories import TicketRepository


class OneTimeTicketService:
    def __init__(self, tickets: TicketRepository, max_age_seconds: int = 20,
                 clock: Callable[[], float] = time.time):
        if max_age_seconds <= 0:
            raise ValueError("max_age_seconds must be positive")
        self._tickets = tickets
        self.max_age_seconds = max_age_seconds
        self._clock = clock

    def current_token(self, session_id: int) -> str:
        """The code the screen should show right now (created if needed)."""
        now = self._clock()
        row = self._tickets.unused_ticket(session_id)
        if row is not None and now - row["created_at"] < self.max_age_seconds:
            return row["token"]
        if row is not None:  # nobody scanned it in time: replace it
            self._tickets.retire(session_id, row["token"], now)
        # 12 random bytes -> 16 URL-safe characters, impossible to guess
        self._tickets.add(session_id, secrets.token_urlsafe(12), now)
        return self._tickets.unused_ticket(session_id)["token"]

    def redeem(self, session_id: int, token: str) -> bool:
        """Use up the ticket. True only for the first, in-time scan."""
        if not token:
            return False
        now = self._clock()
        return self._tickets.redeem(session_id, token, now,
                                    not_before=now - self.max_age_seconds)
