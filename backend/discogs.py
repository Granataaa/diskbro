"""Client for the Discogs API that stays under its rate limit by itself."""

import logging
import time
from typing import Any

import httpx2

from backend.config import DiscogsSettings

BASE_URL = "https://api.discogs.com"
USER_AGENT = "diskbro/0.1.0 +https://github.com/Granataaa/diskbro"
TIMEOUT_SECONDS = 30
RESULTS_PER_PAGE = 100
MAX_RETRIES = 3
RATE_LIMIT_WAIT_SECONDS = 60
TEMPORARY_PROBLEM_WAIT_SECONDS = 5

# Not their parent TransportError: it includes mistakes on our side, which a retry cannot fix.
CONNECTION_PROBLEMS = (
    httpx2.NetworkError,
    httpx2.ProxyError,
    httpx2.RemoteProtocolError,
    httpx2.TimeoutException,
)

logger = logging.getLogger(__name__)


class DiscogsError(Exception):
    """Base of every error raised by the Discogs client."""


class DiscogsTokenMissingError(DiscogsError):
    """There is no usable token in the settings."""


class DiscogsTokenRefusedError(DiscogsError):
    """Discogs refused the token."""


class DiscogsNotFoundError(DiscogsError):
    """The master, release or search page does not exist."""


class DiscogsRateLimitError(DiscogsError):
    """The rate limit was still reached after the last retry."""


class DiscogsUnavailableError(DiscogsError):
    """A server or connection problem was still there after the last retry."""


class DiscogsResponseError(DiscogsError):
    """Discogs sent a response that the client does not expect."""


class DiscogsClient:
    """Reads masters and releases from Discogs.

    Use one instance for a whole run: it remembers when it has to wait before the next request.
    """

    def __init__(self) -> None:
        """Read the token from the settings and prepare the HTTP client."""
        token = DiscogsSettings().discogs_token.get_secret_value()
        # A line break or a non-ASCII letter makes httpx2 raise an error that is not a DiscogsError,
        # and for a line break that error shows the whole token.
        if not (token and token.isascii() and token.isprintable()):
            raise DiscogsTokenMissingError(
                "DISKBRO_DISCOGS_TOKEN is missing, empty or has characters that a token cannot have"
            )
        self._http = httpx2.Client(
            base_url=BASE_URL,
            timeout=TIMEOUT_SECONDS,
            headers={"Authorization": f"Discogs token={token}", "User-Agent": USER_AGENT},
        )
        self._wait_seconds = 0
        self._wait_reason = ""

    def search_masters(
        self,
        *,
        genre: str | None = None,
        year: int | None = None,
        artist: str | None = None,
        title: str | None = None,
        page: int = 1,
    ) -> dict[str, Any]:
        """Return one page of the masters that match every given filter.

        The masters are in `results`. The totals are in `pagination`: `pages` and `items`, the
        number of results. Discogs lets nobody read past the first 10,000 results.
        """
        filters = {"genre": genre, "year": year, "artist": artist, "release_title": title}
        params: dict[str, str | int] = {
            name: value for name, value in filters.items() if value is not None
        }
        params |= {"type": "master", "page": page, "per_page": RESULTS_PER_PAGE}
        return self._get("/database/search", params)

    def read_master(self, master_id: int) -> dict[str, Any]:
        """Return one master; `main_release` is the id of its main edition."""
        return self._get(f"/masters/{master_id}")

    def read_release(self, release_id: int) -> dict[str, Any]:
        """Return one release."""
        return self._get(f"/releases/{release_id}")

    def _get(self, path: str, params: dict[str, str | int] | None = None) -> dict[str, Any]:
        """Send a request, and send it again after a rate limit or a temporary problem."""
        for _ in range(MAX_RETRIES):
            try:
                return self._send(path, params)
            except DiscogsRateLimitError:
                continue  # its wait is already planned
            except DiscogsUnavailableError as error:
                self._plan_wait(TEMPORARY_PROBLEM_WAIT_SECONDS, str(error))
        return self._send(path, params)

    def _send(self, path: str, params: dict[str, str | int] | None) -> dict[str, Any]:
        """Do the planned wait, send one request and return its JSON object."""
        self._do_planned_wait()
        try:
            with self._http.stream("GET", path, params=params) as response:
                # Before reading the body, so that it also counts when the body is broken.
                self._plan_wait_if_limit_is_used_up(response)
                response.read()
        except CONNECTION_PROBLEMS as error:
            raise DiscogsUnavailableError(
                f"Connection problem with Discogs: {type(error).__name__}"
            ) from error
        except httpx2.DecodingError as error:
            # A failed status still decides the error, so that a 429 or a 5xx is sent again.
            if not response.is_success:
                raise self._to_error(response, None) from error
            raise DiscogsResponseError(
                f"Discogs answered {response.status_code} with a body that cannot be decompressed"
            ) from error

        body = _read_json_object(response)
        if response.is_success and body is not None:
            return body
        raise self._to_error(response, body)

    def _to_error(self, response: httpx2.Response, body: dict[str, Any] | None) -> DiscogsError:
        """Return the error for a failed response, and plan the wait that a 429 needs."""
        status = response.status_code
        text = f"Discogs answered {status}"
        if body is not None and body.get("message"):
            text += f": {body['message']}"

        if status == httpx2.codes.TOO_MANY_REQUESTS:
            text = f"Discogs rate limit reached ({text})"
            retry_after = _read_whole_number(response, "Retry-After")
            self._plan_wait(RATE_LIMIT_WAIT_SECONDS if retry_after is None else retry_after, text)
            return DiscogsRateLimitError(text)
        if status == httpx2.codes.UNAUTHORIZED:
            return DiscogsTokenRefusedError(text)
        if status == httpx2.codes.NOT_FOUND:
            return DiscogsNotFoundError(text)
        if response.is_server_error:
            return DiscogsUnavailableError(text)
        if response.is_success:
            text += " with a body that is not a JSON object"
        return DiscogsResponseError(text)

    def _plan_wait_if_limit_is_used_up(self, response: httpx2.Response) -> None:
        """Plan a wait when the response says that no requests are left."""
        remaining = _read_whole_number(response, "X-Discogs-Ratelimit-Remaining")
        # Discogs does not count the request being answered, so 1 already means none left.
        if remaining is not None and remaining <= 1:
            self._plan_wait(RATE_LIMIT_WAIT_SECONDS, "no requests left in the Discogs rate limit")

    def _plan_wait(self, seconds: int, reason: str) -> None:
        """Plan a wait before the next request, unless a longer one is already planned."""
        if seconds > self._wait_seconds:
            self._wait_seconds = seconds
            self._wait_reason = reason

    def _do_planned_wait(self) -> None:
        """Wait if a wait is planned, and log it."""
        if self._wait_seconds:
            logger.warning("Waiting %d seconds: %s", self._wait_seconds, self._wait_reason)
            time.sleep(self._wait_seconds)
            self._wait_seconds = 0


def _read_json_object(response: httpx2.Response) -> dict[str, Any] | None:
    """Return the body of a response, or None when it is not a JSON object."""
    try:
        body = response.json()
    except ValueError:
        return None
    return body if isinstance(body, dict) else None


def _read_whole_number(response: httpx2.Response, header: str) -> int | None:
    """Return the value of a header, or None when it is missing or not a whole number."""
    value = response.headers.get(header, "")
    return int(value) if value.isdecimal() else None
