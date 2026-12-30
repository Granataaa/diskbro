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
def test_rating_rejects_duplicate_entry_when_same_user_rates_same_album(
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    first = Rating(
        album_id=10,
        user_id=20,
        score=3.5,
        rated_at=datetime(2026, 3, 1, 18, 0, tzinfo=UTC),
    )
    second = Rating(
        album_id=10,
        user_id=20,
        score=5.0,
        rated_at=datetime(2026, 3, 2, 18, 0, tzinfo=UTC),
    )
    save_rating(session_factory, first)

    # Act
    with pytest.raises(IntegrityError) as exc_info:
        save_rating(session_factory, second)

    # Assert
    assert "UNIQUE constraint failed: ratings.album_id, ratings.user_id" in str(exc_info.value.orig)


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
