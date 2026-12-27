"""Tests of the current user endpoint and of the login it requires."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from httpx2 import Response
from pydantic import SecretStr
from pytest_mock import MockerFixture
from sqlalchemy.orm import Session, sessionmaker

from backend.config import Settings
from backend.main import create_app
from backend.models import User
from backend.services.tokens import create_access_token

FAKE_KEY = "fake-key-" * 4


def log_in(client: TestClient, username: str, password: str) -> str:
    """Log in and return the access token."""
    response = client.post("/api/auth/login", json={"username": username, "password": password})
    return response.json()["access_token"]


def read_me(client: TestClient, token: str) -> Response:
    """Ask for the current user with a token."""
    return client.get("/api/users/me", headers={"Authorization": f"Bearer {token}"})


def assert_not_authenticated(response: Response) -> None:
    """Check that the answer is the 401 of a route that requires a login."""
    assert response.status_code == 401
    assert response.json() == {"detail": "Not authenticated"}
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_current_user_is_the_logged_in_one(
    client: TestClient, create_user: Callable[..., User], user_password: str
) -> None:
    # Arrange
    create_user(username="Bob")
    alice = create_user(username="Alice")
    token = log_in(client, "Alice", user_password)

    # Act
    response = read_me(client, token)

    # Assert
    assert response.status_code == 200
    assert response.json() == {"id": alice.id, "username": "Alice"}


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic QWxpY2U6Qmx1ZXRyYWluIQ=="},
        {"Authorization": "Bearer not-a-token"},
    ],
    ids=["no header", "another scheme", "malformed token"],
)
def test_current_user_gives_401_when_token_is_missing_or_malformed(
    headers: dict[str, str], client: TestClient
) -> None:
    # Act
    response = client.get("/api/users/me", headers=headers)

    # Assert
    assert_not_authenticated(response)


def test_current_user_gives_401_when_token_is_signed_with_another_key(
    client: TestClient, create_user: Callable[..., User]
) -> None:
    # Arrange
    token = create_access_token(create_user().id, FAKE_KEY.encode())

    # Act
    response = read_me(client, token)

    # Assert
    assert_not_authenticated(response)


def test_current_user_gives_401_when_user_no_longer_exists(
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    user = create_user()
    token = log_in(client, user.username, user_password)
    with session_factory() as session:
        session.delete(user)
        session.commit()

    # Act
    response = read_me(client, token)

    # Assert
    assert_not_authenticated(response)


def test_token_of_a_deleted_user_gives_401_when_another_user_has_registered(
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    user = create_user()
    token = log_in(client, user.username, user_password)
    with session_factory() as session:
        session.delete(user)
        session.commit()
    create_user()

    # Act
    response = read_me(client, token)

    # Assert
    assert_not_authenticated(response)


def test_token_works_until_just_before_seven_days(
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
    mocker: MockerFixture,
) -> None:
    # Arrange
    user = create_user()
    login_time = datetime.now(UTC) - timedelta(days=7) + timedelta(minutes=1)
    mocker.patch("backend.services.tokens.datetime").now.return_value = login_time
    token = log_in(client, user.username, user_password)

    # Act
    response = read_me(client, token)

    # Assert
    assert response.status_code == 200


def test_token_gives_401_when_seven_days_have_passed(
    client: TestClient,
    create_user: Callable[..., User],
    user_password: str,
    mocker: MockerFixture,
) -> None:
    # Arrange
    user = create_user()
    login_time = datetime.now(UTC) - timedelta(days=7, minutes=1)
    mocker.patch("backend.services.tokens.datetime").now.return_value = login_time
    token = log_in(client, user.username, user_password)

    # Act
    response = read_me(client, token)

    # Assert
    assert_not_authenticated(response)


@pytest.mark.parametrize(
    ("secret_key", "expected_status"),
    [("", 401), (FAKE_KEY, 200)],
    ids=["no key", "same key"],
)
def test_token_of_another_app_is_accepted_only_when_both_have_the_same_key(
    secret_key: str,
    expected_status: int,
    database_url: str,
    tmp_path: Path,
    create_user: Callable[..., User],
    user_password: str,
) -> None:
    # Arrange
    user = create_user()
    settings = Settings(
        database_url=database_url,
        frontend_dir=tmp_path / "no-build",
        load_seed_data=False,
        secret_key=SecretStr(secret_key),
    )

    # Act
    with TestClient(create_app(settings)) as first, TestClient(create_app(settings)) as second:
        token = log_in(first, user.username, user_password)
        own_response = read_me(first, token)
        other_response = read_me(second, token)

    # Assert
    assert own_response.status_code == 200
    assert other_response.status_code == expected_status
