import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    app_name: str = "NuTech Digital E-Commerce API"
    app_env: str = "development"
    app_version: str = "1.0.0"
    database_url: str = "sqlite:///./nutech_dev.db"
    log_level: str = "INFO"


def get_settings() -> Settings:
    """Load application configuration strictly from environment variables."""
    return Settings(
        app_name=os.getenv("APP_NAME", "NuTech Digital E-Commerce API"),
        app_env=os.getenv("APP_ENV", "development"),
        app_version=os.getenv("APP_VERSION", "1.0.0"),
        database_url=os.getenv("DATABASE_URL", "sqlite:///./nutech_dev.db"),
        log_level=os.getenv("LOG_LEVEL", "INFO"),
    )
