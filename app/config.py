from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    APP_NAME: str = "RecSys API"
    APP_VERSION: str = "0.1.0"
    DEFAULT_MODEL_NAME: str = "baseline-recsys-v1"

    APP_HOST: str = "127.0.0.1"
    APP_PORT: int = 8000

    DATABASE_URL: str

    SECRET_KEY: str = "super-secret-dev-key-change-me-at-least-32-bytes"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60

    CUSTOMER_USERNAME: str = "customer"
    CUSTOMER_PASSWORD: str = "customer123"
    CUSTOMER_ROLE: str = "customer"

    ADMIN_USERNAME: str = "admin"
    ADMIN_PASSWORD: str = "admin123"
    ADMIN_ROLE: str = "admin"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
