"""Loading of the seed albums into an empty catalogue. See docs/seed-data.md."""

from pathlib import Path

from sqlalchemy.orm import Session

from backend.models import Album
from backend.repositories.album import add_albums, has_albums
from backend.seed_data import SEED_ALBUMS


def load_seed_albums(session: Session, seed_file: Path) -> None:
    """Save every album of the seed file, or none if one fails, when there are no albums yet."""
    # Checked before reading the file: a catalogue with albums does not need it.
    if has_albums(session):
        return
    seed_albums = SEED_ALBUMS.validate_json(seed_file.read_bytes())
    add_albums(session, [Album(**seed_album.model_dump()) for seed_album in seed_albums])
    session.commit()
