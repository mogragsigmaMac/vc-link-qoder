"""Runtime configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    database_url: str = Field(
        default="postgresql+psycopg://vcl:vcl@127.0.0.1:5432/vcl",
        validation_alias="DATABASE_URL",
    )
    api_host: str = Field(default="127.0.0.1", validation_alias="VCL_API_HOST")
    api_port: int = Field(default=8000, validation_alias="VCL_API_PORT")
    data_dir: Path = Field(default=Path("data"), validation_alias="VCL_DATA_DIR")
    session_ttl_hours: int = Field(default=12, validation_alias="VCL_SESSION_TTL_HOURS")
    trusted_origins: str = Field(default="", validation_alias="VCL_TRUSTED_ORIGINS")
    key_encryption_key: SecretStr | None = Field(
        default=None, validation_alias="VCL_KEY_ENCRYPTION_KEY", repr=False
    )
    previous_keys: SecretStr | None = Field(
        default=None, validation_alias="VCL_KEY_ENCRYPTION_PREVIOUS_KEYS", repr=False
    )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
