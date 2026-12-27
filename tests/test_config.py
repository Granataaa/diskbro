"""Tests of the settings loaded from the environment."""

from pathlib import Path

import pytest
from pydantic import ValidationError

from backend.config import Settings


def test_database_url_is_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_DATABASE_URL", "sqlite:///./other.db")

    # Act
    settings = Settings()

    # Assert
    assert settings.database_url == "sqlite:///./other.db"


def test_load_seed_data_is_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_LOAD_SEED_DATA", "false")

    # Act
    settings = Settings()

    # Assert
    assert settings.load_seed_data is False


def test_load_seed_data_is_on_when_not_set(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.delenv("DISKBRO_LOAD_SEED_DATA", raising=False)
    monkeypatch.chdir(tmp_path)

    # Act
    settings = Settings()

    # Assert
    assert settings.load_seed_data is True


@pytest.mark.parametrize("unknown_key", ["DISCOGS_TOKEN", "DISKBRO_DISCOGS_TOKEN"])
def test_unknown_keys_in_env_file_are_ignored(
    unknown_key: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    env_file = tmp_path / ".env"
    env_file.write_text(f"{unknown_key}=secret\nDISKBRO_DATABASE_URL=sqlite:///./other.db\n")
    monkeypatch.delenv("DISKBRO_DATABASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)

    # Act
    settings = Settings()

    # Assert
    assert settings.database_url == "sqlite:///./other.db"


@pytest.mark.parametrize("secret_key", ["", "k" * 32], ids=["empty", "32 bytes"])
def test_secret_key_is_read_from_environment(
    secret_key: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_SECRET_KEY", secret_key)

    # Act
    settings = Settings()

    # Assert
    assert settings.secret_key.get_secret_value() == secret_key


def test_secret_key_is_refused_without_being_shown_when_shorter_than_32_bytes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Arrange
    short_key = "k" * 31
    monkeypatch.setenv("DISKBRO_SECRET_KEY", short_key)

    # Act
    with pytest.raises(ValidationError) as error:
        Settings()

    # Assert
    assert "DISKBRO_SECRET_KEY must have at least 32 bytes" in str(error.value)
    assert short_key not in str(error.value)
