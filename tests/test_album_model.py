"""Tests of the Album model on a temporary SQLite database."""

from collections.abc import Iterator

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from backend.db.session import create_db_engine, create_session_factory
from backend.models import Album, Track, create_tables


@pytest.fixture
def session_factory(database_url: str) -> Iterator[sessionmaker[Session]]:
    """Session factory of a temporary database with every table created."""
    engine = create_db_engine(database_url)
    create_tables(engine)
    yield create_session_factory(engine)
    engine.dispose()


def save_albums(session_factory: sessionmaker[Session], *albums: Album) -> None:
    """Save the albums in a session of their own, so that tests read them in a new one."""
    with session_factory() as session:
        session.add_all(albums)
        session.commit()


def test_album_reads_back_every_field_when_all_are_given(
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    tracklist: list[Track] = [
        {"position": "A1", "title": "So What", "duration": "9:22"},
        {"position": "A2", "title": "Freddie Freeloader", "duration": None},
    ]
    album = Album(
        title="Kind of Blue",
        artist="Miles Davis",
        year=1959,
        genres=["Jazz", "Blues"],
        label="Columbia",
        cover_url="https://example.com/kind-of-blue.jpg",
        tracklist=tracklist,
        discogs_id=123,
    )

    # Act
    save_albums(session_factory, album)

    # Assert
    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
    assert isinstance(saved.id, int)
    assert saved.title == "Kind of Blue"
    assert saved.artist == "Miles Davis"
    assert saved.year == 1959
    assert saved.genres == ["Jazz", "Blues"]
    assert saved.label == "Columbia"
    assert saved.cover_url == "https://example.com/kind-of-blue.jpg"
    assert saved.tracklist == [
        {"position": "A1", "title": "So What", "duration": "9:22"},
        {"position": "A2", "title": "Freddie Freeloader", "duration": None},
    ]
    assert saved.discogs_id == 123


def test_album_optional_fields_are_empty_when_not_given(
    session_factory: sessionmaker[Session],
) -> None:
    # Act
    save_albums(session_factory, Album(title="Kind of Blue", artist="Miles Davis"))

    # Assert
    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
    assert isinstance(saved.id, int)
    assert saved.year is None
    assert saved.label is None
    assert saved.cover_url is None
    assert saved.discogs_id is None
    assert saved.genres == []
    assert saved.tracklist == []


@pytest.mark.parametrize("field", ["title", "artist"])
def test_album_save_fails_when_required_field_is_missing(
    field: str, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    fields = {"title": "Kind of Blue", "artist": "Miles Davis"}
    del fields[field]
    album = Album(**fields)

    # Act
    with pytest.raises(IntegrityError) as error:
        save_albums(session_factory, album)

    # Assert
    assert f"albums.{field}" in str(error.value.orig)


@pytest.mark.parametrize("field", ["genres", "tracklist"])
def test_album_list_field_is_saved_empty_when_null(
    field: str, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    album = Album(title="Kind of Blue", artist="Miles Davis", **{field: None})

    # Act
    save_albums(session_factory, album)

    # Assert
    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
    assert getattr(saved, field) == []


@pytest.mark.parametrize("field", ["genres", "tracklist"])
def test_album_update_fails_when_list_field_is_set_to_null(
    field: str, session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    save_albums(session_factory, Album(title="Kind of Blue", artist="Miles Davis"))

    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
        setattr(saved, field, None)

        # Act
        with pytest.raises(IntegrityError) as error:
            session.commit()

    # Assert
    assert f"albums.{field}" in str(error.value.orig)


def test_album_tracks_keep_their_saved_order(session_factory: sessionmaker[Session]) -> None:
    # Arrange
    tracklist: list[Track] = [
        {"position": "B1", "title": "Blue in Green", "duration": "5:37"},
        {"position": "A2", "title": "So What", "duration": "9:22"},
        {"position": "A1", "title": "All Blues", "duration": "11:33"},
    ]
    album = Album(title="Kind of Blue", artist="Miles Davis", tracklist=tracklist)

    # Act
    save_albums(session_factory, album)

    # Assert
    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
    assert [track["position"] for track in saved.tracklist] == ["B1", "A2", "A1"]


def test_album_genres_keep_their_saved_order(session_factory: sessionmaker[Session]) -> None:
    # Arrange
    album = Album(title="Kind of Blue", artist="Miles Davis", genres=["Rock", "Blues", "Jazz"])

    # Act
    save_albums(session_factory, album)

    # Assert
    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
    assert saved.genres == ["Rock", "Blues", "Jazz"]


def test_album_save_fails_when_discogs_id_is_taken(
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    save_albums(session_factory, Album(title="Kind of Blue", artist="Miles Davis", discogs_id=123))
    duplicate = Album(title="Blue Train", artist="John Coltrane", discogs_id=123)

    # Act
    with pytest.raises(IntegrityError) as error:
        save_albums(session_factory, duplicate)

    # Assert
    assert "albums.discogs_id" in str(error.value.orig)


def test_albums_are_saved_when_discogs_ids_are_null(
    session_factory: sessionmaker[Session],
) -> None:
    # Act
    save_albums(
        session_factory,
        Album(title="Kind of Blue", artist="Miles Davis"),
        Album(title="Blue Train", artist="John Coltrane"),
    )

    # Assert
    with session_factory() as session:
        discogs_ids = session.scalars(select(Album.discogs_id)).all()
    assert discogs_ids == [None, None]


def test_albums_are_saved_when_title_and_artist_are_the_same(
    session_factory: sessionmaker[Session],
) -> None:
    # Act
    save_albums(
        session_factory,
        Album(title="Kind of Blue", artist="Miles Davis", discogs_id=123),
        Album(title="Kind of Blue", artist="Miles Davis", discogs_id=456),
    )

    # Assert
    with session_factory() as session:
        discogs_ids = session.scalars(select(Album.discogs_id)).all()
    assert set(discogs_ids) == {123, 456}


def test_album_genre_is_unchanged_when_outside_contract_list(
    session_factory: sessionmaker[Session],
) -> None:
    # Act
    save_albums(session_factory, Album(title="Kind of Blue", artist="Miles Davis", genres=["jazz"]))

    # Assert
    with session_factory() as session:
        saved = session.scalars(select(Album)).one()
    assert saved.genres == ["jazz"]


@pytest.mark.parametrize(
    ("genre", "expected_titles"),
    [
        ("Folk, World, & Country", ["Getz/Gilberto"]),
        ("Folk", []),
        ("World", []),
        ("jazz", []),
    ],
)
def test_has_genre_selects_only_exact_matches(
    genre: str, expected_titles: list[str], session_factory: sessionmaker[Session]
) -> None:
    # Arrange
    save_albums(
        session_factory,
        Album(
            title="Getz/Gilberto",
            artist="Stan Getz",
            genres=["Folk, World, & Country", "Jazz"],
        ),
        Album(title="Revolver", artist="The Beatles", genres=["Rock"]),
    )

    # Act
    with session_factory() as session:
        titles = session.scalars(select(Album.title).where(Album.has_genre(genre))).all()

    # Assert
    assert titles == expected_titles


def test_has_genre_selects_album_once_when_genre_is_repeated(
    session_factory: sessionmaker[Session],
) -> None:
    # Arrange
    album = Album(title="Getz/Gilberto", artist="Stan Getz", genres=["Latin", "Latin"])
    save_albums(session_factory, album)

    # Act
    with session_factory() as session:
        titles = session.scalars(select(Album.title).where(Album.has_genre("Latin"))).all()

    # Assert
    assert titles == ["Getz/Gilberto"]


@pytest.mark.usefixtures("client")
def test_album_table_exists_when_app_has_started(database_url: str) -> None:
    # Arrange
    engine = create_db_engine(database_url)

    # Act
    table_names = inspect(engine).get_table_names()
    engine.dispose()

    # Assert
    assert "albums" in table_names
