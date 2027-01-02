"""Similar albums: compares the genres and the decade of the albums with ChromaDB."""

import math
from threading import Lock
from uuid import uuid4

import chromadb
from sqlalchemy.orm import Session

from backend.models import Album
from backend.repositories.album import list_albums
from backend.similarity_model import ModelLoader

# One for the whole process: ChromaDB fails when two apps create its first client together.
_client_lock = Lock()


class SimilarAlbumsNotAvailableError(Exception):
    """The language model is not available yet."""


class TextIndex:
    """The texts of one app's albums in ChromaDB, in memory, to measure how similar they are.

    It has one entry per different text, not per album: with many identical entries, ChromaDB
    leaves some out of its answers.
    """

    def __init__(self) -> None:
        """Start with no texts."""
        self._loader = ModelLoader()
        self._collection: chromadb.Collection | None = None
        self._stored_texts: set[str] = set()
        # The routes run in several threads.
        self._lock = Lock()

    def start(self) -> None:
        """Load the model, or start its download without waiting for it."""
        self._loader.get()

    def measure_distances(self, text: str, others: set[str]) -> dict[str, float]:
        """Return the distance from `text` of every stored text, `others` included."""
        model = self._loader.get()
        if model is None:
            raise SimilarAlbumsNotAvailableError
        with self._lock:
            if self._collection is None:
                # All the clients of a process share their data: the unique name keeps two apps
                # apart. Without embedding_function=None, ChromaDB would load its own model.
                with _client_lock:
                    self._collection = chromadb.EphemeralClient().create_collection(
                        f"albums-{uuid4()}",
                        embedding_function=None,
                        configuration={"hnsw": {"space": "cosine"}},
                    )
            new_texts = sorted(others - self._stored_texts)
            if new_texts:
                self._collection.add(ids=new_texts, embeddings=model(new_texts))
                self._stored_texts.update(new_texts)
            result = self._collection.query(
                query_embeddings=model([text]),
                n_results=len(self._stored_texts),
                include=["distances"],
            )
        distances = result["distances"]
        assert distances is not None
        return dict(zip(result["ids"][0], distances[0], strict=True))

    def close(self) -> None:
        """Delete the texts, to free the memory that the whole process shares."""
        with self._lock:
            if self._collection is not None:
                with _client_lock:
                    chromadb.EphemeralClient().delete_collection(self._collection.name)
                self._collection = None
                self._stored_texts.clear()


def describe_album(album: Album) -> str | None:
    """Return the text that is compared, or None for an album with neither genres nor a year."""
    genres = ", ".join(sorted(set(album.genres)))
    if not genres and album.year is None:
        return None
    subject = f"{genres} music" if genres else "Music"
    return subject if album.year is None else f"{subject} from the {album.year // 10 * 10}s"


def list_similar_albums(
    session: Session, text_index: TextIndex, album: Album, limit: int
) -> list[Album]:
    """Return the albums most similar to this one, most similar first.

    Equally similar albums go by closest year, then by id.
    """
    text = describe_album(album)
    if text is None:
        return []
    others = [
        (other, other_text)
        for other in list_albums(session)
        if other.id != album.id and (other_text := describe_album(other)) is not None
    ]
    if not others:
        return []
    distances = text_index.measure_distances(text, {other_text for _, other_text in others})
    others.sort(
        key=lambda entry: (
            distances[entry[1]],
            _measure_year_gap(album, entry[0]),
            entry[0].id,
        )
    )
    return [other for other, _ in others[:limit]]


def _measure_year_gap(album: Album, other: Album) -> float:
    """Return the years between two albums; an unknown year of `other` is the farthest."""
    if album.year is None:
        return 0
    return math.inf if other.year is None else abs(album.year - other.year)
