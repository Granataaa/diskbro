"""Application settings, read from environment variables prefixed with DISKBRO_."""

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration of the backend."""

    # .env also holds keys that are not settings of the app, such as the Discogs token.
    model_config = SettingsConfigDict(env_prefix="DISKBRO_", env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./diskbro.db"
    frontend_dir: Path = Path("frontend/dist")
