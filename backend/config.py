"""Application settings, read from environment variables prefixed with DISKBRO_."""

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration of the backend."""

    model_config = SettingsConfigDict(env_prefix="DISKBRO_", env_file=".env")

    database_url: str = "sqlite:///./diskbro.db"
