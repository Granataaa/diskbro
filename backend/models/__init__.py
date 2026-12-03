"""ORM models of the application.

Import every model module here: the import registers its table on Base.metadata,
so that create_tables() creates it at startup.
"""

from sqlalchemy import Engine

from backend.db.base import Base


def create_tables(engine: Engine) -> None:
    """Create the tables of every model imported above, if they do not exist yet."""
    Base.metadata.create_all(engine)
