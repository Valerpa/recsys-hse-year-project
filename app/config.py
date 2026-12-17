from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "RecSys API"
    APP_VERSION: str = "0.1.0"
    DEFAULT_MODEL_NAME: str = "top_popular"
    ARTIFACTS_DIR: Path = Path("artifacts")

    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000

    SECRET_KEY: str = "super-secret-dev-key-change-me-at-least-32-bytes"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    CUSTOMER_USERNAME: str = "customer"
    CUSTOMER_PASSWORD: str = "customer123"
    CUSTOMER_ROLE: str = "customer"

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"
    ADMIN_ROLE: str = "admin"

    S3_ENDPOINT_URL: str | None = None
    S3_REGION: str | None = None
    S3_BUCKET_NAME: str | None = None
    S3_PREFIX: str = "artifacts"
    S3_TENANT_ID: str | None = None
    S3_ACCESS_KEY_ID: str | None = None
    S3_SECRET_ACCESS_KEY: SecretStr | None = None

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


settings = Settings()
