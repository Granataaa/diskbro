"""Application settings, read from environment variables prefixed with DISKBRO_."""

from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

MIN_SECRET_KEY_BYTES = 32


class Settings(BaseSettings):
    """Runtime configuration of the backend."""

    # .env also holds keys that are not settings of the app, such as the Discogs token.
    # hide_input_in_errors: otherwise the error about a bad secret_key prints the key in clear.
    model_config = SettingsConfigDict(
        env_prefix="DISKBRO_", env_file=".env", extra="ignore", hide_input_in_errors=True
    )

    database_url: str = "sqlite:///./diskbro.db"
    frontend_dir: Path = Path("frontend/dist")
    # Loads the seed file at startup when the database has no albums, see docs/seed-data.md.
    load_seed_data: bool = True
    # Signs the access tokens. When empty, a random key is made at each start, so a restart logs
    # everyone out.
    secret_key: SecretStr = SecretStr("")

    @field_validator("secret_key")
    @classmethod
    def check_secret_key_length(cls, secret_key: SecretStr) -> SecretStr:
        """Refuse a key too short to be safe; an empty one counts as not set."""
        if 0 < len(secret_key.get_secret_value().encode()) < MIN_SECRET_KEY_BYTES:
            raise ValueError(f"DISKBRO_SECRET_KEY must have at least {MIN_SECRET_KEY_BYTES} bytes")
        return secret_key


class DiscogsSettings(BaseSettings):
    """Configuration of the Discogs client, separate because the app runs without a token."""

    model_config = SettingsConfigDict(
        env_prefix="DISKBRO_", env_file=".env", extra="ignore", str_strip_whitespace=True
    )

    discogs_token: SecretStr = SecretStr("")
