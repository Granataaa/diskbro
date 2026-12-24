"""Tests of the register and login endpoints."""

import logging
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pytest_mock import MockerFixture
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from backend.models import User
from backend.services.login_limiter import MAX_FAILURES, WINDOW_SECONDS

PASSWORD = "Bluetrain!"


def register(client: TestClient, username: str = "Alice", password: str = PASSWORD) -> Response:
    """Send a registration."""
    return client.post("/api/auth/register", json={"username": username, "password": password})


def log_in(client: TestClient, username: str, password: str) -> Response:
    """Send a login."""
    return client.post("/api/auth/login", json={"username": username, "password": password})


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


@pytest.mark.parametrize("username", ["abc", "a" * 30, "Miles_Davis-59"])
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
