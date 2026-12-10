"""Tests of the settings loaded from the environment."""

from pathlib import Path

import pytest

from backend.config import Settings


def test_database_url_is_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_DATABASE_URL", "sqlite:///./other.db")

    # Act
    settings = Settings()

    # Assert
    assert settings.database_url == "sqlite:///./other.db"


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
