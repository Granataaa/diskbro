"""Tests of the Rating model on a temporary SQLite database."""

from datetime import UTC, datetime

import pytest
from sqlalchemy import inspect, null
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.db.session import create_db_engine
from backend.models import Rating


def save_rating(session_factory: sessionmaker[Session], rating: Rating) -> None:
    """Save the rating in a session of its own, so that only the database can refuse it."""
    with session_factory() as session:
        session.add(rating)
        session.commit()


# hand-written
def test_rating_save_fails_when_user_has_already_rated_the_album(
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    rated_at = datetime(2026, 1, 15, 12, 30, tzinfo=UTC)
    save_rating(session_factory, Rating(album_id=1, user_id=2, score=4.0, rated_at=rated_at))
    duplicate = Rating(album_id=1, user_id=2, score=2.5, rated_at=rated_at)

    # Act
    with pytest.raises(IntegrityError) as error:
        save_rating(session_factory, duplicate)

    # Assert
    assert "UNIQUE constraint failed: ratings.album_id, ratings.user_id" in str(error.value.orig)


@pytest.mark.parametrize("field", ["album_id", "user_id", "score", "rated_at"])
def test_rating_save_fails_when_required_field_is_missing(
    field: str, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    fields = {
        "album_id": 1,
        "user_id": 2,
        "score": 4.0,
        "rated_at": datetime(2026, 1, 15, 12, 30, tzinfo=UTC),
        # Not left out: SQLAlchemy would add a warning for the two columns of the primary key.
        field: null(),
    }
    rating = Rating(**fields)

    # Act
    with pytest.raises(IntegrityError) as error:
        save_rating(session_factory, rating)

    # Assert
    assert f"NOT NULL constraint failed: ratings.{field}" in str(error.value.orig)


@pytest.mark.usefixtures("client")
def test_rating_table_exists_when_app_has_started(database_url: str) -> None:
    # Arrange
    engine = create_db_engine(database_url)

    # Act
    table_names = inspect(engine).get_table_names()
    engine.dispose()

    # Assert
    assert "ratings" in table_names
