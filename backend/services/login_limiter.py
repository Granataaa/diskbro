"""Limit on the failed logins of each user, kept in memory."""

from math import ceil
from threading import Lock
from time import monotonic

MAX_FAILURES = 10
WINDOW_SECONDS = 5 * 60


class LoginLimiter:
    """Counts the login attempts of each user in a window that starts with the first one."""

    def __init__(self) -> None:
        """Start with no attempts."""
        # For each user id: when the window ends, and the attempts made in it.
        self._windows: dict[int, tuple[float, int]] = {}
        # The routes run in several threads.
        self._lock = Lock()

    def start_attempt(self, user_id: int) -> int | None:
        """Count an attempt, or return the seconds to wait when the user has none left.

        Call it before checking the password: if only failures were counted, after the check, many
        requests sent together would all pass this limit before the first one is counted.
        """
        with self._lock:
            now = monotonic()
            window_end, attempts = self._windows.get(user_id, (now, 0))
            if now >= window_end:
                window_end, attempts = now + WINDOW_SECONDS, 0
            if attempts >= MAX_FAILURES:
                return ceil(window_end - now)
            self._windows[user_id] = (window_end, attempts + 1)
            return None

    def reset(self, user_id: int) -> None:
        """Forget the attempts of a user, after a successful login."""
        with self._lock:
            self._windows.pop(user_id, None)
