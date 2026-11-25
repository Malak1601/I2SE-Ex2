"""Rotating QR tokens.

The QR code on the projector contains a token that changes every
`rotation_seconds`. A photo of the QR sent to an absent friend stops working
within a minute, so students have to actually be in the room to check in.

How it works: time is split into numbered windows (window = now // 30).
token = HMAC(secret, "session_id:window"). The server needs to store nothing:
it recomputes the expected token and compares. The previous window's token is
also accepted, so a student who scans just before the code changes is not
rejected.
"""
import hashlib
import hmac
import time
from typing import Callable


class QRTokenService:
    TOKEN_LENGTH = 16  # hex characters (64 bits): plenty for a 1-minute lifetime

    def __init__(self, secret: str, rotation_seconds: int = 30,
                 clock: Callable[[], float] = time.time):
        if rotation_seconds <= 0:
            raise ValueError("rotation_seconds must be positive")
        self._secret = secret.encode("utf-8")
        self.rotation_seconds = rotation_seconds
        self._clock = clock  # injectable so tests can control time

    def _window(self) -> int:
        return int(self._clock() // self.rotation_seconds)

    def _sign(self, session_id: int, window: int) -> str:
        message = f"{session_id}:{window}".encode("utf-8")
        return hmac.new(self._secret, message, hashlib.sha256).hexdigest()[: self.TOKEN_LENGTH]

    def current_token(self, session_id: int) -> str:
        return self._sign(session_id, self._window())

    def seconds_until_rotation(self) -> float:
        return self.rotation_seconds - (self._clock() % self.rotation_seconds)

    def is_valid(self, session_id: int, token: str) -> bool:
        if not token:
            return False
        window = self._window()
        # compare_digest takes the same time whether the match fails early or late,
        # so an attacker cannot guess the token character by character from timing.
        return any(
            hmac.compare_digest(token, self._sign(session_id, w)) for w in (window, window - 1)
        )
