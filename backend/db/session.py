"""Engine and session creation, and the session dependency for the routes."""

from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker


def create_db_engine(database_url: str) -> Engine:
    """Create a SQLite engine usable from FastAPI's worker threads."""
    # hide_parameters: otherwise the text of a database error, which can reach the logs, contains
    # the values of the query, password hashes included.
    return create_engine(
        database_url, connect_args={"check_same_thread": False}, hide_parameters=True
    )


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    """Create the factory that opens a new session for each request."""
    return sessionmaker(bind=engine, expire_on_commit=False)


def get_session(request: Request) -> Iterator[Session]:
    """Yield a database session that is closed when the request ends."""
    session_factory: sessionmaker[Session] = request.app.state.session_factory
    with session_factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
