"""Runtime configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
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
    plaintext_key_file_origin: str = Field(
        default="", validation_alias="VCL_PLAINTEXT_KEY_FILE_ORIGIN"
    )
    key_encryption_key: SecretStr | None = Field(
        default=None, validation_alias="VCL_KEY_ENCRYPTION_KEY", repr=False
    )
    previous_keys: SecretStr | None = Field(
        default=None, validation_alias="VCL_KEY_ENCRYPTION_PREVIOUS_KEYS", repr=False
    )

    @model_validator(mode="after")
    def check_file_origin(self) -> "Settings":
        origin = self.plaintext_key_file_origin
        if origin:
            parts = urlsplit(origin)
            if (
                parts.scheme not in {"http", "https"}
                or not parts.hostname
                or parts.username is not None
                or "*" in origin
                or parts.port == 0
                or origin != f"{parts.scheme}://{parts.netloc}"
                or self.key_encryption_key is not None
                or self.previous_keys is not None
            ):
                raise ValueError(
                    "Personal files require one exact origin and no encryption settings"
                )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
