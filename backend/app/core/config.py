"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field, computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_env: str = Field(default="development")
    app_name: str = Field(default="PortMob Transport Load Marketplace")
    debug: bool = Field(default=False)

    enable_dev_mock_otp: bool = Field(default=False)
    dev_mock_otp: str = Field(default="123456")

    jwt_secret_key: str = Field(default="dev-only-insecure-change-in-env-min-32-chars")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=60, ge=5, le=1440)

    mysql_host: str = Field(default="127.0.0.1")
    mysql_port: int = Field(default=3306)
    mysql_user: str = Field(default="portmob_user")
    mysql_password: str = Field(default="portmob_dev_password")
    mysql_database: str = Field(default="portmob_dev")
    database_url: str | None = Field(default=None)

    private_storage_dir: str = Field(default="./private_storage")
    max_upload_size_bytes: int = Field(default=5 * 1024 * 1024)

    cors_origins: str = Field(default="http://localhost:3000,http://127.0.0.1:3000")

    default_page_size: int = Field(default=20, ge=1, le=50)
    max_page_size: int = Field(default=50, ge=1, le=100)

    trial_days: int = Field(default=15, ge=1, le=90)

    @computed_field  # type: ignore[prop-decorator]
    @property
    def effective_database_url(self) -> str:
        """Return configured DATABASE_URL or build a PyMySQL MySQL 8 DSN."""
        if self.database_url:
            return self.database_url
        return (
            f"mysql+pymysql://{self.mysql_user}:{self.mysql_password}"
            f"@{self.mysql_host}:{self.mysql_port}/{self.mysql_database}?charset=utf8mb4"
        )

    @computed_field  # type: ignore[prop-decorator]
    @property
    def is_dev_mock_otp_allowed(self) -> bool:
        """Mock OTP is allowed strictly in explicit development mode."""
        return self.app_env.lower() == "development" and self.enable_dev_mock_otp

    @computed_field  # type: ignore[prop-decorator]
    @property
    def cors_origin_list(self) -> list[str]:
        """Parse comma-separated CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @computed_field  # type: ignore[prop-decorator]
    @property
    def resolved_private_storage_dir(self) -> Path:
        """Return resolved Path for private document storage."""
        return Path(self.private_storage_dir).resolve()


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()
