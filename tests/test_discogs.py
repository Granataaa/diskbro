"""Tests of the Discogs client, with fake answers and no real waits."""

import logging
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import httpx2
import pytest
from pytest_mock import MockerFixture

from backend.discogs import (
    DiscogsClient,
    DiscogsError,
    DiscogsNotFoundError,
    DiscogsRateLimitError,
    DiscogsResponseError,
    DiscogsTokenMissingError,
    DiscogsTokenRefusedError,
    DiscogsUnavailableError,
)

FAKE_TOKEN = "fake-token-123"
REMAINING = "X-Discogs-Ratelimit-Remaining"


@pytest.fixture(autouse=True)
def discogs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, mocker: MockerFixture) -> MagicMock:
    """Fake Discogs: replaces the network, with a fake token and no `.env`."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("DISKBRO_DISCOGS_TOKEN", FAKE_TOKEN)
    return mocker.patch.object(httpx2.HTTPTransport, "handle_request")


@pytest.fixture(autouse=True)
def sleep(mocker: MockerFixture) -> MagicMock:
    """Fake `time.sleep`, so that no test really waits."""
    return mocker.patch("backend.discogs.time.sleep")


@pytest.mark.parametrize(
    ("filters", "expected_params"),
    [
        (
            {"genre": "Jazz", "year": 1959, "artist": "Miles Davis", "title": "Kind of Blue"},
            {
                "genre": "Jazz",
                "year": "1959",
                "artist": "Miles Davis",
                "release_title": "Kind of Blue",
            },
        ),
        ({"genre": "Jazz"}, {"genre": "Jazz"}),
        ({"year": 1959}, {"year": "1959"}),
        ({"artist": "Miles Davis"}, {"artist": "Miles Davis"}),
        ({"title": "Kind of Blue"}, {"release_title": "Kind of Blue"}),
    ],
)
def test_search_sends_only_the_given_filters(
    discogs: MagicMock, filters: dict[str, Any], expected_params: dict[str, str]
) -> None:
    # Arrange
    discogs.side_effect = [httpx2.Response(200, json={"results": []})]

    # Act
    DiscogsClient().search_masters(**filters)

    # Assert
    url = discogs.call_args.args[0].url
    assert url.host == "api.discogs.com"
    assert url.path == "/database/search"
    assert dict(url.params) == {
        **expected_params,
        "type": "master",
        "page": "1",
        "per_page": "100",
    }


def test_search_returns_the_requested_page_with_the_totals(discogs: MagicMock) -> None:
    # Arrange
    answer = {
        "pagination": {"page": 2, "pages": 100, "per_page": 100, "items": 12345},
        "results": [{"id": 5460, "title": "Miles Davis - Kind Of Blue", "year": "1959"}],
    }
    discogs.side_effect = [httpx2.Response(200, json=answer)]

    # Act
    found = DiscogsClient().search_masters(genre="Jazz", page=2)

    # Assert
    assert found == answer
    assert discogs.call_count == 1
    assert discogs.call_args.args[0].url.params["page"] == "2"


@pytest.mark.parametrize(
    ("method", "path"), [("read_master", "/masters/42"), ("read_release", "/releases/42")]
)
def test_read_calls_the_address_of_the_id(discogs: MagicMock, method: str, path: str) -> None:
    # Arrange
    discogs.side_effect = [httpx2.Response(200, json={"id": 42})]

    # Act
    data = getattr(DiscogsClient(), method)(42)

    # Assert
    assert data == {"id": 42}
    assert discogs.call_args.args[0].method == "GET"
    assert str(discogs.call_args.args[0].url) == f"https://api.discogs.com{path}"


def test_release_comes_back_unchanged_when_values_are_unusual(discogs: MagicMock) -> None:
    # Arrange
    release = {"genres": ["Unknown Genre"], "tracklist": [{"title": "So What", "duration": ""}]}
    discogs.side_effect = [httpx2.Response(200, json=release)]

    # Act
    data = DiscogsClient().read_release(1)

    # Assert
    assert data == release


@pytest.mark.parametrize("token", [FAKE_TOKEN, f"{FAKE_TOKEN} ", f"{FAKE_TOKEN}\n"])
def test_request_identifies_the_user_and_the_app(
    discogs: MagicMock, monkeypatch: pytest.MonkeyPatch, token: str
) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_DISCOGS_TOKEN", token)
    discogs.side_effect = [httpx2.Response(200, json={})]

    # Act
    DiscogsClient().search_masters(artist="Miles Davis")

    # Assert
    request = discogs.call_args.args[0]
    assert request.headers["Authorization"] == f"Discogs token={FAKE_TOKEN}"
    assert request.headers["User-Agent"].startswith("diskbro/")
    assert FAKE_TOKEN not in str(request.url)


def test_token_is_read_from_env_file(
    discogs: MagicMock, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    monkeypatch.delenv("DISKBRO_DISCOGS_TOKEN")
    (tmp_path / ".env").write_text(
        "DISKBRO_DATABASE_URL=sqlite:///./other.db\nDISKBRO_DISCOGS_TOKEN=token-from-file\n"
    )
    discogs.side_effect = [httpx2.Response(200, json={})]

    # Act
    DiscogsClient().read_master(1)

    # Assert
    assert discogs.call_args.args[0].headers["Authorization"] == "Discogs token=token-from-file"


@pytest.mark.parametrize("token", [None, "", "   ", "fake\ntoken", "fake-tokèn"])
def test_client_raises_token_missing_when_token_is_unusable(
    discogs: MagicMock,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
    token: str | None,
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    monkeypatch.delenv("DISKBRO_DISCOGS_TOKEN")
    if token is not None:
        monkeypatch.setenv("DISKBRO_DISCOGS_TOKEN", token)

    # Act
    with pytest.raises(DiscogsTokenMissingError) as caught:
        DiscogsClient()

    # Assert
    assert "DISKBRO_DISCOGS_TOKEN" in str(caught.value)
    if token and token.strip():
        assert token not in str(caught.value)
        assert token not in caplog.text
    discogs.assert_not_called()


@pytest.mark.parametrize(
    ("remaining", "expected_waits"), [("0", [60]), ("1", [60]), ("2", []), ("many", [])]
)
def test_next_request_waits_only_when_no_requests_are_left(
    discogs: MagicMock, sleep: MagicMock, remaining: str, expected_waits: list[int]
) -> None:
    # Arrange
    discogs.side_effect = [
        httpx2.Response(200, json={}, headers={REMAINING: remaining}),
        httpx2.Response(200, json={}),
        httpx2.Response(200, json={}),
    ]
    client = DiscogsClient()

    # Act
    client.read_master(1)
    waits_after_first_call = sleep.call_count
    client.read_master(2)
    client.read_master(3)

    # Assert
    assert waits_after_first_call == 0
    assert [call.args[0] for call in sleep.call_args_list] == expected_waits


@pytest.mark.parametrize(
    ("last_answer", "error_type"),
    [
        (httpx2.Response(404, headers={REMAINING: "1"}), DiscogsNotFoundError),
        (
            httpx2.Response(
                200,
                headers={REMAINING: "1", "Content-Encoding": "gzip"},
                content=iter([b"abc"]),
            ),
            DiscogsResponseError,
        ),
    ],
    ids=["not-found", "broken-body"],
)
def test_next_request_waits_when_a_failed_one_used_up_the_limit(
    discogs: MagicMock,
    sleep: MagicMock,
    last_answer: httpx2.Response,
    error_type: type[DiscogsError],
) -> None:
    # Arrange
    discogs.side_effect = [last_answer, httpx2.Response(200, json={})]
    client = DiscogsClient()

    # Act
    with pytest.raises(error_type):
        client.read_master(1)
    waits_after_first_call = sleep.call_count
    client.read_master(2)

    # Assert
    assert waits_after_first_call == 0
    sleep.assert_called_once_with(60)


@pytest.mark.parametrize(
    ("failure", "expected_wait", "expected_reason"),
    [
        (httpx2.Response(429), 60, "429"),
        (httpx2.Response(429, headers={"Retry-After": "5"}), 5, "429"),
        (httpx2.Response(429, headers={"Retry-After": "90", REMAINING: "0"}), 90, "429"),
        (httpx2.Response(429, headers={"Retry-After": "5", REMAINING: "0"}), 60, "rate limit"),
        (
            httpx2.Response(429, headers={"Retry-After": "Tue, 22 Dec 2026 12:00:00 GMT"}),
            60,
            "429",
        ),
        (httpx2.Response(503, headers={REMAINING: "1"}), 60, "rate limit"),
        (httpx2.Response(503), 5, "503"),
        (httpx2.ConnectError("failed"), 5, "ConnectError"),
        (httpx2.ReadTimeout("failed"), 5, "ReadTimeout"),
        (httpx2.RemoteProtocolError("failed"), 5, "RemoteProtocolError"),
        (
            httpx2.Response(
                429,
                headers={"Retry-After": "90", "Content-Encoding": "gzip"},
                content=iter([b"abc"]),
            ),
            90,
            "429",
        ),
        (
            httpx2.Response(503, headers={"Content-Encoding": "gzip"}, content=iter([b"abc"])),
            5,
            "503",
        ),
    ],
    ids=[
        "429",
        "429-retry-after",
        "429-long-retry-after",
        "429-short-retry-after-and-none-left",
        "429-retry-after-date",
        "503-none-left",
        "503",
        "connect-error",
        "read-timeout",
        "remote-protocol-error",
        "429-broken-body",
        "503-broken-body",
    ],
)
def test_request_is_sent_again_after_one_logged_wait_when_it_fails_once(
    discogs: MagicMock,
    sleep: MagicMock,
    mocker: MockerFixture,
    caplog: pytest.LogCaptureFixture,
    failure: httpx2.Response | Exception,
    expected_wait: int,
    expected_reason: str,
) -> None:
    # Arrange
    discogs.side_effect = [failure, httpx2.Response(200, json={"id": 1})]
    calls = mocker.Mock()
    calls.attach_mock(discogs, "request")
    calls.attach_mock(sleep, "sleep")

    # Act
    data = DiscogsClient().read_master(1)

    # Assert
    assert data == {"id": 1}
    assert [call[0] for call in calls.mock_calls] == ["request", "sleep", "request"]
    sleep.assert_called_once_with(expected_wait)
    messages = [r.getMessage() for r in caplog.records if r.name == "backend.discogs"]
    assert len(messages) == 1
    assert f"{expected_wait} seconds" in messages[0]
    assert expected_reason in messages[0]


@pytest.mark.parametrize(
    ("failures", "error_type", "expected_texts"),
    [
        ([httpx2.Response(429) for _ in range(4)], DiscogsRateLimitError, ["rate limit"]),
        (
            [httpx2.Response(503, json={"message": "Try later."}) for _ in range(4)],
            DiscogsUnavailableError,
            ["503", "Try later."],
        ),
        ([httpx2.ConnectError("failed")] * 4, DiscogsUnavailableError, ["ConnectError"]),
        ([httpx2.ReadTimeout("failed")] * 4, DiscogsUnavailableError, ["ReadTimeout"]),
        (
            [httpx2.RemoteProtocolError("failed")] * 4,
            DiscogsUnavailableError,
            ["RemoteProtocolError"],
        ),
        (
            [
                httpx2.Response(503),
                httpx2.ConnectError("failed"),
                httpx2.Response(503),
                httpx2.Response(429),
            ],
            DiscogsRateLimitError,
            ["rate limit"],
        ),
    ],
    ids=["429", "503", "connect-error", "read-timeout", "remote-protocol-error", "mixed"],
)
def test_request_raises_the_last_error_when_every_retry_fails(
    discogs: MagicMock,
    sleep: MagicMock,
    caplog: pytest.LogCaptureFixture,
    failures: list[httpx2.Response | Exception],
    error_type: type[DiscogsError],
    expected_texts: list[str],
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    discogs.side_effect = failures

    # Act
    with pytest.raises(error_type) as caught:
        DiscogsClient().read_master(1)

    # Assert
    assert discogs.call_count == 4
    assert sleep.call_count == 3
    for text in expected_texts:
        assert text in str(caught.value)
    assert FAKE_TOKEN not in str(caught.value)
    assert FAKE_TOKEN not in caplog.text


def test_request_raises_token_refused_without_retry_when_answer_is_401(
    discogs: MagicMock, sleep: MagicMock, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    discogs.side_effect = [httpx2.Response(401, json={"message": "Invalid consumer token."})]

    # Act
    with pytest.raises(DiscogsTokenRefusedError) as caught:
        DiscogsClient().read_master(1)

    # Assert
    assert discogs.call_count == 1
    sleep.assert_not_called()
    assert "401" in str(caught.value)
    assert "Invalid consumer token." in str(caught.value)
    assert FAKE_TOKEN not in str(caught.value)
    assert FAKE_TOKEN not in caplog.text


@pytest.mark.parametrize(
    ("method", "arguments", "message"),
    [
        ("read_master", {"master_id": 1}, "That master release does not exist."),
        ("read_release", {"release_id": 1}, "That release does not exist."),
        ("search_masters", {"page": 50}, "Page 50 is outside of valid range [1, 1]."),
    ],
)
def test_request_raises_not_found_without_retry_when_answer_is_404(
    discogs: MagicMock,
    sleep: MagicMock,
    caplog: pytest.LogCaptureFixture,
    method: str,
    arguments: dict[str, int],
    message: str,
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    discogs.side_effect = [httpx2.Response(404, json={"message": message})]

    # Act
    with pytest.raises(DiscogsNotFoundError) as caught:
        getattr(DiscogsClient(), method)(**arguments)

    # Assert
    assert discogs.call_count == 1
    sleep.assert_not_called()
    assert "404" in str(caught.value)
    assert message in str(caught.value)
    assert FAKE_TOKEN not in str(caught.value)
    assert FAKE_TOKEN not in caplog.text


@pytest.mark.parametrize(
    ("answer", "expected_texts"),
    [
        (httpx2.Response(400, json={"message": "Bad year."}), ["400", "Bad year."]),
        (httpx2.Response(302, headers={"Location": "https://example.com/"}), ["302"]),
        (httpx2.Response(200, html="<p>Maintenance</p>"), ["200"]),
        (httpx2.Response(200, json=[1, 2]), ["200"]),
        (
            httpx2.Response(200, headers={"Content-Encoding": "gzip"}, content=iter([b"abc"])),
            ["200"],
        ),
    ],
    ids=["bad-request", "redirect", "html", "json-list", "broken-body"],
)
def test_request_raises_response_error_without_retry_when_answer_is_unexpected(
    discogs: MagicMock,
    sleep: MagicMock,
    caplog: pytest.LogCaptureFixture,
    answer: httpx2.Response,
    expected_texts: list[str],
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)
    discogs.side_effect = [answer]

    # Act
    with pytest.raises(DiscogsResponseError) as caught:
        DiscogsClient().read_master(1)

    # Assert
    assert discogs.call_count == 1
    sleep.assert_not_called()
    for text in expected_texts:
        assert text in str(caught.value)
    assert "None" not in str(caught.value)
    assert FAKE_TOKEN not in str(caught.value)
    assert FAKE_TOKEN not in caplog.text
