"""Tests of loading and saving the language model, on a temporary folder without the network."""

from collections.abc import Callable
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from chromadb.utils.embedding_functions.onnx_mini_lm_l6_v2 import ONNXMiniLM_L6_V2
from pytest_mock import MockerFixture

from backend.similarity_model import load_model, save_model

pytestmark = pytest.mark.real_similarity_model


@pytest.mark.parametrize(
    "missing",
    [
        "config.json",
        "model.onnx",
        "special_tokens_map.json",
        "tokenizer_config.json",
        "tokenizer.json",
        "vocab.txt",
    ],
)
def test_load_model_raises_without_downloading_when_a_file_is_missing(
    missing: str,
    write_model_files: Callable[[str], None],
    chromadb_model: MagicMock,
    tmp_path: Path,
) -> None:
    # Arrange
    write_model_files("good")
    (tmp_path / "model" / "onnx" / missing).unlink()

    # Act
    with pytest.raises(FileNotFoundError, match=missing):
        load_model()

    # Assert
    chromadb_model.assert_not_called()


@pytest.mark.parametrize("damaged", ["model.onnx", "tokenizer.json"])
@pytest.mark.usefixtures("chromadb_model")
def test_load_model_raises_when_a_file_is_damaged(
    damaged: str, write_model_files: Callable[[str], None], tmp_path: Path
) -> None:
    # Arrange
    write_model_files("good")
    (tmp_path / "model" / "onnx" / damaged).write_text("damaged")

    # Act
    with pytest.raises(ValueError, match=damaged):
        load_model()


def test_save_model_keeps_the_files_when_the_model_loads(
    write_model_files: Callable[[str], None], chromadb_model: MagicMock
) -> None:
    # Arrange
    write_model_files("good")

    # Act
    save_model()

    # Assert
    chromadb_model.assert_not_called()


def test_save_model_keeps_good_files_when_they_cannot_be_loaded(
    write_model_files: Callable[[str], None], tmp_path: Path, mocker: MockerFixture
) -> None:
    # Arrange
    write_model_files("good")
    mocker.patch.object(ONNXMiniLM_L6_V2, "__call__", side_effect=MemoryError)

    # Act
    with pytest.raises(MemoryError):
        save_model()

    # Assert
    assert (tmp_path / "model" / "onnx" / "model.onnx").read_text() == "good"


def test_save_model_downloads_the_files_when_there_are_none(chromadb_model: MagicMock) -> None:
    # Act
    save_model()

    # Assert
    chromadb_model.assert_called_once_with()
    load_model()


def test_save_model_replaces_the_files_when_they_are_cut(
    write_model_files: Callable[[str], None], chromadb_model: MagicMock
) -> None:
    # Arrange
    write_model_files("cut")

    # Act
    save_model()

    # Assert
    chromadb_model.assert_called_once_with()
    load_model()
