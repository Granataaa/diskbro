"""Tests of the User model and its queries on a temporary SQLite database."""

import pytest
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.db.session import create_db_engine
from backend.models import User
from backend.repositories.user import add_user, find_user_by_username, get_user


def save_user(session_factory: sessionmaker[Session], user: User) -> None:
    """Save the user in a session of its own, so that tests read it in a new one."""
    with session_factory() as session:
        add_user(session, user)
        session.commit()


def test_user_keeps_username_spelling_when_saved(session_factory: sessionmaker[Session]) -> None:
    # Arrange
    user = User(username="Alice", password_hash="fake-hash")

    # Act
    save_user(session_factory, user)

    # Assert
    with session_factory() as session:
        saved = get_user(session, user.id)
    assert saved is not None
    assert saved.username == "Alice"
    assert saved.password_hash == "fake-hash"


@pytest.mark.parametrize("field", ["username", "password_hash"])
def test_user_save_fails_when_required_field_is_missing(
    field: str, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    fields = {"username": "Alice", "password_hash": "fake-hash"}
    del fields[field]
    user = User(**fields)

    # Act
    with pytest.raises(IntegrityError) as error:
        save_user(session_factory, user)

    # Assert
    assert f"users.{field}" in str(error.value.orig)


def test_user_save_fails_without_showing_the_hash_when_username_differs_only_in_case(
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    save_user(session_factory, User(username="Alice", password_hash="fake-hash"))
    duplicate = User(username="alice", password_hash="other-fake-hash")

    # Act
    with pytest.raises(IntegrityError) as error:
        save_user(session_factory, duplicate)

    # Assert
    assert "users.username" in str(error.value.orig)
    assert "other-fake-hash" not in str(error.value)


@pytest.mark.parametrize("username", ["Alice", "alice", "ALICE"])
def test_find_user_by_username_ignores_case(
    username: str, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    user = User(username="Alice", password_hash="fake-hash")
    save_user(session_factory, user)

    # Act
    with session_factory() as session:
        found = find_user_by_username(session, username)

    # Assert
    assert found is not None
    assert found.id == user.id


def test_user_queries_return_none_when_user_does_not_exist(
    session_factory: sessionmaker[Session],
) -> None:
    # Act
    with session_factory() as session:
        by_id = get_user(session, 1)
        by_username = find_user_by_username(session, "Alice")

    # Assert
    assert by_id is None
    assert by_username is None


@pytest.mark.usefixtures("client")
def test_user_table_exists_when_app_has_started(database_url: str) -> None:
    # Arrange
    engine = create_db_engine(database_url)

    # Act
    table_names = inspect(engine).get_table_names()
    engine.dispose()

    # Assert
    assert "users" in table_names
