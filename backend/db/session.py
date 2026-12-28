"""Engine and session creation, and the session dependency for the routes."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine.interfaces import DBAPIConnection
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import ConnectionPoolEntry

from backend.text import search_key


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLite engine usable from FastAPI's worker threads.

    Its queries can call `func.search_key`, the SQL version of `search_key` in `backend/text.py`.
    """
    # hide_parameters: otherwise the text of a database error, which can reach the logs, contains
    # the values of the query, password hashes included.
    engine = create_engine(
        database_url, connect_args={"check_same_thread": False}, hide_parameters=True
    )
    event.listen(engine, "connect", _add_search_key)
    return engine


def _add_search_key(connection: DBAPIConnection, _entry: ConnectionPoolEntry) -> None:
    """Register `search_key` on a new connection: SQLite keeps functions per connection."""
    connection.create_function("search_key", 1, _sql_search_key, deterministic=True)


def _sql_search_key(text: str | None) -> str | None:
    """Return the search key of a column value, or NULL for NULL as SQL functions do."""
    return None if text is None else search_key(text)


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create the factory that opens a new session for each request."""
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_session(request: Request) -> Iterator[Session]:
    """Yield a database session that is closed when the request ends."""
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
