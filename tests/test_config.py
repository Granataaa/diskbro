"""Tests of the settings loaded from the environment."""

import pytest

from backend.config import Settings


def test_database_url_is_read_from_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    # Arrange
    monkeypatch.setenv("DISKBRO_DATABASE_URL", "sqlite:///./other.db")

    # Act
    settings = Settings()

    # Assert
    assert settings.database_url == "sqlite:///./other.db"
