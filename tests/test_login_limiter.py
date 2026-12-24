"""Tests of the limit on failed logins, with a fake clock."""

from unittest.mock import MagicMock

import pytest
from pytest_mock import MockerFixture

from backend.services.login_limiter import MAX_FAILURES, WINDOW_SECONDS, LoginLimiter

START = 1000.0
USER_ID = 1


@pytest.fixture
def clock(mocker: MockerFixture) -> MagicMock:
    """Fake clock: set its `return_value` to move the time."""
    return mocker.patch("backend.services.login_limiter.monotonic", return_value=START)


@pytest.fixture
def limiter() -> LoginLimiter:
    """Limiter with no attempts."""
    return LoginLimiter()


def use_all_attempts(limiter: LoginLimiter) -> list[int | None]:
    """Make every attempt that the user has, and return the answers."""
    return [limiter.start_attempt(USER_ID) for _ in range(MAX_FAILURES)]


@pytest.mark.usefixtures("clock")
def test_limiter_refuses_only_the_attempt_after_the_tenth(limiter: LoginLimiter) -> None:
    # Act
    first_ten = use_all_attempts(limiter)
    eleventh = limiter.start_attempt(USER_ID)

    # Assert
    assert first_ten == [None] * 10
    assert eleventh == 300


@pytest.mark.parametrize(
    ("elapsed", "expected_seconds"), [(100, 200), (100.5, 200), (WINDOW_SECONDS - 0.1, 1)]
)
def test_limiter_returns_seconds_left_rounded_up_when_refusing(
    elapsed: float, expected_seconds: int, limiter: LoginLimiter, clock: MagicMock
) -> None:
    # Arrange
    use_all_attempts(limiter)
    clock.return_value = START + elapsed

    # Act
    seconds = limiter.start_attempt(USER_ID)

    # Assert
    assert seconds == expected_seconds


def test_limiter_starts_new_window_when_five_minutes_have_passed_since_first_attempt(
    limiter: LoginLimiter, clock: MagicMock
) -> None:
    # Arrange
    limiter.start_attempt(USER_ID)
    clock.return_value = START + WINDOW_SECONDS - 1
    for _ in range(MAX_FAILURES - 1):
        limiter.start_attempt(USER_ID)
    refused = limiter.start_attempt(USER_ID)
    clock.return_value = START + WINDOW_SECONDS

    # Act
    answers = use_all_attempts(limiter)
    refused_again = limiter.start_attempt(USER_ID)

    # Assert
    assert refused == 1
    assert answers == [None] * 10
    assert refused_again == WINDOW_SECONDS


@pytest.mark.usefixtures("clock")
def test_limiter_allows_ten_new_attempts_when_reset(limiter: LoginLimiter) -> None:
    # Arrange
    use_all_attempts(limiter)

    # Act
    limiter.reset(USER_ID)

    # Assert
    assert use_all_attempts(limiter) == [None] * 10


@pytest.mark.usefixtures("clock")
def test_limiter_allows_a_user_when_another_has_no_attempts_left(limiter: LoginLimiter) -> None:
    # Arrange
    use_all_attempts(limiter)

    # Act
    answer = limiter.start_attempt(USER_ID + 1)

    # Assert
    assert answer is None
