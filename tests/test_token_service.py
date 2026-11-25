import pytest

from app.services.token_service import QRTokenService


class FakeClock:
    """A clock we can move forward by hand."""
    def __init__(self, t: float = 1_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


@pytest.fixture
def clock():
    return FakeClock()


@pytest.fixture
def tokens(clock):
    return QRTokenService("secret", rotation_seconds=30, clock=clock)


def test_current_token_is_valid(tokens):
    assert tokens.is_valid(1, tokens.current_token(1))


def test_token_from_previous_window_is_still_valid(tokens, clock):
    token = tokens.current_token(1)
    clock.t += 30
    assert tokens.is_valid(1, token)


def test_token_expires_after_two_windows(tokens, clock):
    token = tokens.current_token(1)
    clock.t += 60
    assert not tokens.is_valid(1, token)


def test_token_changes_every_window(tokens, clock):
    first = tokens.current_token(1)
    clock.t += 30
    assert tokens.current_token(1) != first


def test_token_is_bound_to_its_session(tokens):
    assert not tokens.is_valid(2, tokens.current_token(1))


def test_token_depends_on_secret(clock):
    a = QRTokenService("secret-a", clock=clock)
    b = QRTokenService("secret-b", clock=clock)
    assert not b.is_valid(1, a.current_token(1))


@pytest.mark.parametrize("bad", ["", "0" * 16, "not-a-token"])
def test_garbage_tokens_are_rejected(tokens, bad):
    assert not tokens.is_valid(1, bad)


def test_rotation_must_be_positive():
    with pytest.raises(ValueError):
        QRTokenService("s", rotation_seconds=0)
