"""Language model that compares albums: saved on this computer once, then loaded from there.

`uv run python -m backend.similarity_model` saves it without starting the app.
"""

import logging
from collections.abc import Callable
from hashlib import file_digest
from shutil import rmtree
from threading import Lock, Thread

from chromadb.api.types import Embeddings
from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2

# Turns each text into a vector: the closer the vectors, the more similar the texts.
type SimilarityModel = Callable[[list[str]], Embeddings]

_MODEL_DIR = ONNXMiniLM_L6_V2.DOWNLOAD_PATH / ONNXMiniLM_L6_V2.EXTRACTED_FOLDER_NAME
# ChromaDB downloads the model again when one of these is missing.
_MODEL_FILES = (
    "config.json",
    "model.onnx",
    "special_tokens_map.json",
    "tokenizer_config.json",
    "tokenizer.json",
    "vocab.txt",
)
# A damaged file can still load and give wrong vectors. ChromaDB checks only its archive, so these
# values come from the files in it: they change if ChromaDB changes its model.
_MODEL_SHA256 = {
    "model.onnx": "4f148ba8ae9c2c7fbee4af2b132db8d06c6a6545b47fc83bbb98c3d22b8393e6",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
}
# One for the whole process: two apps must not write the same files together.
_save_lock = Lock()

logger = logging.getLogger(__name__)


def _check_files() -> None:
    """Raise when a file of the saved model is missing or damaged."""
    for name in _MODEL_FILES:
        if not (_MODEL_DIR / name).exists():
            raise FileNotFoundError(f"The language model has no {name} in {_MODEL_DIR}")
    for name, sha256 in _MODEL_SHA256.items():
        with (_MODEL_DIR / name).open("rb") as file:
            if file_digest(file, "sha256").hexdigest() != sha256:
                raise ValueError(f"The language model has a damaged {name} in {_MODEL_DIR}")


def load_model() -> SimilarityModel:
    """Load the saved model, or raise when that is not possible. It never downloads."""
    _check_files()
    model = ONNXMiniLM_L6_V2()
    # The files are read at the first call: one that cannot be loaded must raise here.
    model(["music"])
    return model


def save_model() -> None:
    """Save the model on this computer, unless a good copy is already there.

    Good files that cannot be loaded, for example for lack of memory, stay there: it only raises.
    """
    with _save_lock:
        try:
            _check_files()
        except (FileNotFoundError, ValueError):
            # ChromaDB does not notice a damaged file, only a missing one.
            rmtree(_MODEL_DIR, ignore_errors=True)
        # Loads the files. When they are missing, ChromaDB first unpacks its saved archive, or
        # downloads it.
        ONNXMiniLM_L6_V2()(["music"])


def _save_or_log() -> None:
    """Save the model, or log why it cannot be saved or loaded."""
    try:
        save_model()
    except Exception as error:
        logger.warning(
            "Could not save or load the language model: %s: %s", type(error).__name__, error
        )


class ModelLoader:
    """Gives the model to one app, and saves it in the background when it cannot be loaded."""

    def __init__(self) -> None:
        """Start with no model and no download."""
        self._model: SimilarityModel | None = None
        self._download: Thread | None = None
        # The routes run in several threads.
        self._lock = Lock()

    def get(self) -> SimilarityModel | None:
        """Return the model, or None after making sure that a download is running."""
        with self._lock:
            if self._model is not None:
                return self._model
            if self._download is not None and self._download.is_alive():
                return None
            try:
                self._model = load_model()
            except Exception:
                # A daemon thread: stopping the app does not wait for the download.
                self._download = Thread(target=_save_or_log, daemon=True)
                self._download.start()
            return self._model


if __name__ == "__main__":
    save_model()
