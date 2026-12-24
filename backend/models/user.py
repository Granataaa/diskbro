"""User model: the people who can log in."""

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from backend.db.base import Base


class User(Base):
    """Registered user."""

    __tablename__ = "users"
    # Otherwise SQLite can give a new user the id of a deleted one, whose token would still work.
    __table_args__ = ({"sqlite_autoincrement": True},)

    id: Mapped[int] = mapped_column(primary_key=True)
    # NOCASE: SQLite ignores the case of A-Z in the unique constraint and in comparisons, and keeps
    # the spelling typed. Usernames contain no other letters.
    username: Mapped[str] = mapped_column(String(collation="NOCASE"), unique=True)
    password_hash: Mapped[str]
