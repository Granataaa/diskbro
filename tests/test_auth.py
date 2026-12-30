"""Tests of the register and login endpoints."""

import logging
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import ValidationError
from pytest_mock import MockerFixture
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from backend.models import User
from backend.schemas.auth import LoginRequest
from backend.services.login_limiter import MAX_FAILURES, WINDOW_SECONDS

PASSWORD = "Bluetrain!"

# Raw text, because the test client cannot write these values. The last five would be valid without
# the extra field.
UNWRITABLE_BODIES = [
    '{"username": NaN, "password": "Bluetrain!"}',
    '{"username": 1e400, "password": "Bluetrain!"}',
    '{"username": -Infinity, "password": "Bluetrain!"}',
    '{"username": ["x", NaN], "password": "Bluetrain!"}',
    '{"username": "alice", "password": NaN}',
    '{"x": NaN}',
    "NaN",
    "[NaN]",
    r'{"username": "\ud800", "password": "Bluetrain!"}',
    r'{"username": "alice", "password": "Bluetrain!\ud800"}',
    r'"\ud800"',
    '{"username": "alice", "password": "Bluetrain!", "x": NaN}',
    '{"username": "alice", "password": "Bluetrain!", "x": {"y": [-1e400]}}',
    r'{"username": "alice", "password": "Bluetrain!", "x": "\ud800"}',
    r'{"username": "alice", "password": "Bluetrain!", "x": [{"y": "\udfb5"}]}',
    r'{"username": "alice", "password": "Bluetrain!", "\ud800": 1}',
]

# The body itself is one more level. The first would be valid without the extra field. The second
# has fewer levels than the 3,000 that the JSON parser reads on Windows.
TOO_DEEP_BODIES = [
    pytest.param(
        '{"username": "alice", "password": "Bluetrain!", "x": '
        + '[1, {"y": ' * 50
        + "1"
        + "}]" * 50
        + "}",
        id="101 levels in an unused field",
    ),
    pytest.param(
        '{"username": "alice", "x": ' + "[" * 1999 + "]" * 1999 + "}",
        id="2000 levels and no password",
    ),
]


def register(client: TestClient, username: str = "Alice", password: str = PASSWORD) -> Response:
    """Send a registration."""
    return client.post("/api/auth/register", json={"username": username, "password": password})


def log_in(client: TestClient, username: str, password: str) -> Response:
    """Send a login."""
    return client.post("/api/auth/login", json={"username": username, "password": password})


def send_text(client: TestClient, action: str, body: str) -> Response:
    """Send raw text as the JSON body of a registration or a login."""
    return client.post(
        f"/api/auth/{action}", headers={"Content-Type": "application/json"}, content=body
    )


def count_users(session_factory: sessionmaker[Session]) -> int:
    """Count the users in the database."""
    with session_factory() as session:
        return session.scalars(select(func.count()).select_from(User)).one()


def read_password_hash(session_factory: sessionmaker[Session]) -> str:
    """Return the password hash of the only user in the database."""
    with session_factory() as session:
        return session.scalars(select(User.password_hash)).one()


def test_register_returns_the_new_user_without_password(client: TestClient) -> None:
    # Act
    response = register(client, "Alice")

    # Assert
    assert response.status_code == 201
    user = response.json()
    assert isinstance(user.pop("id"), int)
    assert user == {"username": "Alice"}


def test_register_gives_409_when_username_differs_only_in_case(client: TestClient) -> None:
    # Arrange
    register(client, "Alice")

    # Act
    response = register(client, "alice")

    # Assert
    assert response.status_code == 409
    assert response.json() == {"detail": "Username already taken"}


def test_register_saves_an_argon2_hash(
    client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    # Act
    register(client, password=PASSWORD)

    # Assert
    password_hash = read_password_hash(session_factory)
    assert password_hash.startswith("$argon2")
    assert PASSWORD not in password_hash


def test_register_saves_what_the_hashing_returns(
    client: TestClient, session_factory: sessionmaker[Session], mocker: MockerFixture
) -> None:
    # Arrange
    hash_password = mocker.patch(
        "backend.services.auth.hash_password", return_value="hash-from-mock"
    )

    # Act
    register(client, password=PASSWORD)

    # Assert
    hash_password.assert_called_once_with(PASSWORD)
    assert read_password_hash(session_factory) == "hash-from-mock"


@pytest.mark.parametrize("username", ["abc", "a" * 30, "Miles_Davis-59", "nan"])
def test_register_accepts_valid_username(username: str, client: TestClient) -> None:
    # Act
    response = register(client, username=username)

    # Assert
    assert response.status_code == 201
    assert response.json()["username"] == username


@pytest.mark.parametrize(
    "username",
    ["ab", "a" * 31, "alice rossi", "josé", "alice@mail.com", " alice", "alice\n"],
)
def test_register_gives_422_when_username_breaks_a_rule(username: str, client: TestClient) -> None:
    # Act
    response = register(client, username=username)

    # Assert
    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", "username"]]


@pytest.mark.parametrize(
    "password",
    [
        "Bluetrain!",
        "Blue-tr8",
        "B!" + "a" * 62,
        "Élan vital!",
        "B🎵" + "a" * 62,
    ],
    ids=["common", "8 characters", "64 characters", "accented capital", "64 with an emoji"],
)
def test_register_accepts_valid_password(password: str, client: TestClient) -> None:
    # Act
    response = register(client, password=password)

    # Assert
    assert response.status_code == 201


@pytest.mark.parametrize(
    ("password", "error_type"),
    [
        ("bluetrain!", "password_no_capital_letter"),
        ("Bluetrain1", "password_no_special_character"),
        ("Blue Train", "password_no_special_character"),
        ("Bluetrain\u00e9", "password_no_special_character"),
        ("Bluetraine\u0301", "password_no_special_character"),
        ("Blue!", "string_too_short"),
        ("Bluetr!", "string_too_short"),
        ("B!" + "a" * 63, "string_too_long"),
    ],
    ids=[
        "no capital letter",
        "digit",
        "space",
        "accented letter",
        "letter and separate accent",
        "5 characters",
        "7 characters",
        "65 characters",
    ],
)
def test_register_gives_422_when_password_breaks_a_rule(
    password: str, error_type: str, client: TestClient
) -> None:
    # Act
    response = register(client, password=password)

    # Assert
    assert response.status_code == 422
    errors = response.json()["detail"]
    assert [(error["loc"], error["type"]) for error in errors] == [
        (["body", "password"], error_type)
    ]


@pytest.mark.parametrize("body", UNWRITABLE_BODIES)
def test_register_gives_422_and_saves_nothing_when_body_has_a_value_json_cannot_repeat(
    body: str, client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    # Act
    response = send_text(client, "register", body)

    # Assert
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert count_users(session_factory) == 0


@pytest.mark.parametrize("body", TOO_DEEP_BODIES)
def test_register_gives_422_and_saves_nothing_when_body_has_more_than_100_levels(
    body: str, client: TestClient, session_factory: sessionmaker[Session]
) -> None:
    # Act
    response = send_text(client, "register", body)

    # Assert
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)
    assert count_users(session_factory) == 0


@pytest.mark.parametrize(
    "value",
    [b'"\xff"', b"1" * 4301, b"[" * 100_000 + b"]" * 100_000],
    ids=["not utf-8", "integer of 4301 digits", "too many nested levels"],
)
def test_register_gives_400_when_json_body_cannot_be_read(value: bytes, client: TestClient) -> None:
    # Act
    response = client.post(
        "/api/auth/register",
        headers={"Content-Type": "application/json"},
        content=b'{"username": "alice", "password": "Bluetrain!", "x": ' + value + b"}",
    )

    # Assert
    assert response.status_code == 400
    assert response.json() == {"detail": "There was an error parsing the body"}


def test_register_accepts_an_integer_of_4300_digits_in_an_unused_field(client: TestClient) -> None:
    # Act
    response = send_text(
        client,
        "register",
        '{"username": "alice", "password": "Bluetrain!", "x": ' + "1" * 4300 + "}",
    )

    # Assert
    assert response.status_code == 201


def test_register_gives_422_when_body_is_not_valid_json(client: TestClient) -> None:
    # Act
    response = send_text(client, "register", '{"username": "alice"')

    # Assert
    assert response.status_code == 422
    assert response.json()["detail"][0]["type"] == "json_invalid"


def test_login_returns_a_token_when_registered_username_is_typed_in_another_case(
    client: TestClient,
) -> None:
    # Arrange
    register(client, "Alice", PASSWORD)

    # Act
    response = log_in(client, "ALICE", PASSWORD)

    # Assert
    assert response.status_code == 200
    body = response.json()
    assert body.pop("access_token")
    assert body == {"token_type": "bearer"}


@pytest.mark.parametrize(
    ("registered", "typed"),
    [("Caf\u00e9-noir", "Cafe\u0301-noir"), ("Cafe\u0301-noir", "Caf\u00e9-noir")],
    ids=["registered as one character", "registered as letter and accent"],
)
def test_login_works_when_accent_is_encoded_in_another_way(
    registered: str, typed: str, client: TestClient
) -> None:
    # Arrange
    register(client, "Alice", registered)

    # Act
    response = log_in(client, "Alice", typed)

    # Assert
    assert response.status_code == 200


def test_login_works_when_the_registered_emoji_was_sent_as_a_surrogate_pair(
    client: TestClient,
) -> None:
    # Act
    registered = send_text(
        client, "register", r'{"username": "Alice", "password": "Bluetrain\ud83c\udfb5"}'
    )
    logged_in = log_in(client, "Alice", "Bluetrain🎵")

    # Assert
    assert registered.status_code == 201
    assert logged_in.status_code == 200


def test_login_works_for_a_user_of_the_factory(
    client: TestClient, create_user: Callable[..., User], user_password: str
) -> None:
    # Arrange
    user = create_user()

    # Act
    response = log_in(client, user.username, user_password)

    # Assert
    assert response.status_code == 200


@pytest.mark.parametrize(
    ("username", "password"),
    [("Bob", PASSWORD), ("Alice", "Wrongtrain!"), ("Alice", "abc")],
    ids=["unknown username", "wrong password", "3-character password"],
)
def test_login_gives_the_same_401_when_credentials_are_wrong(
    username: str, password: str, client: TestClient, create_user: Callable[..., User]
) -> None:
    # Arrange
    create_user(username="Alice")

    # Act
    response = log_in(client, username, password)

    # Assert
    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid username or password"}


@pytest.mark.parametrize(
    "body",
    [
        {"username": "Alice"},
        {"password": PASSWORD},
        {"username": 1, "password": PASSWORD},
        {"username": "Alice", "password": None},
    ],
    ids=["no password", "no username", "username not text", "password not text"],
)
def test_login_gives_422_when_a_field_is_missing_or_not_text(
    body: dict[str, object], client: TestClient
) -> None:
    # Act
    response = client.post("/api/auth/login", json=body)

    # Assert
    assert response.status_code == 422


@pytest.mark.parametrize("body", UNWRITABLE_BODIES)
def test_login_gives_422_when_body_has_a_value_json_cannot_repeat(
    body: str, client: TestClient, create_user: Callable[..., User]
) -> None:
    # Arrange
    create_user(username="alice")

    # Act
    response = send_text(client, "login", body)

    # Assert
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


@pytest.mark.parametrize("body", TOO_DEEP_BODIES)
def test_login_gives_422_when_body_has_more_than_100_levels(
    body: str, client: TestClient, create_user: Callable[..., User]
) -> None:
    # Arrange
    create_user(username="alice")

    # Act
    response = send_text(client, "login", body)

    # Assert
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_login_works_when_body_has_100_levels(
    client: TestClient, create_user: Callable[..., User], user_password: str
) -> None:
    # Arrange
    create_user(username="alice")
    nested = "[" * 99 + "]" * 99
    body = f'{{"username": "alice", "password": "{user_password}", "x": {nested}}}'

    # Act
    response = send_text(client, "login", body)

    # Assert
    assert response.status_code == 200


# Without HTTP, because the JSON parser stops at a depth that depends on the system, just above the
# one where json.dumps fails.
def test_login_request_is_refused_when_body_is_too_deep_for_json_dumps() -> None:
    # Arrange
    nested: list[object] = []
    for _ in range(100_000):
        nested = [nested]
    body = {"username": "alice", "password": PASSWORD, "x": nested}

    # Act
    with pytest.raises(ValidationError) as error:
        LoginRequest.model_validate(body)

    # Assert
    assert error.value.errors()[0]["type"] == "model_type"


def test_login_gives_422_when_body_is_a_form(client: TestClient) -> None:
    # Act
    response = client.post("/api/auth/login", data={"username": "Alice", "password": PASSWORD})

    # Assert
    assert response.status_code == 422


@pytest.mark.parametrize("body", [b"\xff", b"\xed\xa0\x80"], ids=["not utf-8", "raw surrogate"])
def test_login_gives_422_when_body_is_neither_json_nor_text(
    body: bytes, client: TestClient
) -> None:
    # Act
    response = client.post("/api/auth/login", headers={"Content-Type": "text/plain"}, content=body)

    # Assert
    assert response.status_code == 422
    assert isinstance(response.json()["detail"], list)


def test_login_does_not_count_a_body_refused_with_422(
    client: TestClient, create_user: Callable[..., User], user_password: str
) -> None:
    # Arrange
    create_user(username="alice")
    body = r'{"username": "alice", "password": "Wrongtrain!\ud800"}'

    # Act
    refused = [send_text(client, "login", body) for _ in range(MAX_FAILURES)]
    allowed = log_in(client, "alice", user_password)

    # Assert
    assert [response.status_code for response in refused] == [422] * 10
    assert allowed.status_code == 200


def test_login_gives_429_until_the_window_ends_when_ten_logins_have_failed(
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
    mocker: MockerFixture,
) -> None:
    # Arrange
    clock = mocker.patch("backend.services.login_limiter.monotonic", return_value=1000.0)
    user = create_user()
    failures = [log_in(client, user.username, "Wrongtrain!") for _ in range(MAX_FAILURES)]

    # Act
    refused = log_in(client, user.username, user_password)
    clock.return_value += WINDOW_SECONDS
    allowed = log_in(client, user.username, user_password)

    # Assert
    assert [response.status_code for response in failures] == [401] * 10
    assert refused.status_code == 429
    assert refused.json() == {"detail": "Too many failed logins"}
    assert refused.headers["Retry-After"] == "300"
    assert allowed.status_code == 200


def test_login_resets_the_failures_when_it_succeeds(
    client: TestClient, create_user: Callable[..., User], user_password: str
) -> None:
    # Arrange
    user = create_user()
    for _ in range(MAX_FAILURES - 1):
        log_in(client, user.username, "Wrongtrain!")

    # Act
    success = log_in(client, user.username, user_password)
    failures = [log_in(client, user.username, "Wrongtrain!") for _ in range(MAX_FAILURES)]

    # Assert
    assert success.status_code == 200
    assert [response.status_code for response in failures] == [401] * 10


def test_login_always_gives_401_when_username_is_unknown(client: TestClient) -> None:
    # Act
    responses = [log_in(client, "Bob", PASSWORD) for _ in range(MAX_FAILURES + 1)]

    # Assert
    assert [response.status_code for response in responses] == [401] * 11


def test_passwords_and_hashes_are_not_logged(
    client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    # Arrange
    caplog.set_level(logging.DEBUG)

    # Act
    responses = [register(client), register(client), log_in(client, "Alice", PASSWORD)]

    # Assert
    assert [response.status_code for response in responses] == [201, 409, 200]
    assert PASSWORD not in caplog.text
    assert "argon2" not in caplog.text
