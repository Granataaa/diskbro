"""ORM models of the application.

Import every model module here: the import registers its table on Base.metadata,
so that create_tables() creates it at startup.
"""

from sqlalchemy import Engine

from backend.db.base import Base
from backend.models.album import Album, Track
from backend.models.rating import Rating
from backend.models.user import User

__all__ = ["Album", "Rating", "Track", "User", "create_tables"]


def create_tables(engine: Engine) -> None:
    """Create the tables of every model imported above, if they do not exist yet."""
    Base.metadata.create_all(engine)
