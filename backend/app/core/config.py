from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "Smart Canteen Food Waste Planner"
    APP_ENV: str = "development"
    DEBUG: bool = False
    DEMO_MODE: bool = False
    API_V1_PREFIX: str = "/api/v1"
    DATABASE_URL: str = f"sqlite:///{(ROOT_DIR / 'smart_canteen.db').as_posix()}"
    JWT_SECRET_KEY: str = "dev-local-jwt-secret-key-smart-canteen-ml05"
    DEMO_MANAGER_USER: str = "manager"
    DEMO_MANAGER_PASSWORD: str = "canteen-manager-demo"
    DEMO_VIEWER_USER: str = "viewer"
    DEMO_VIEWER_PASSWORD: str = "canteen-viewer-demo"
    GOOGLE_CLIENT_ID: str = ""
    SMTP_HOST: str = ""
    SMTP_PORT: int = 587
    SMTP_USER: str = ""
    SMTP_PASSWORD: str = ""
    SMTP_FROM_EMAIL: str = "noreply@smartcanteen.local"
    SENTRY_DSN: str = ""
    EMAILJS_SERVICE_ID: str = ""
    EMAILJS_TEMPLATE_ID: str = ""
    EMAILJS_PUBLIC_KEY: str = ""
    EMAILJS_PRIVATE_KEY: str = ""
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
    RENDER_EXTERNAL_URL: str = ""
    MAX_UPLOAD_MB: int = 10
    MODELS_DIR: str = str(ROOT_DIR / "models")
    DATA_DIR: str = str(ROOT_DIR / "data")
    REPORTS_DIR: str = str(ROOT_DIR / "reports")

    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins_list(self) -> List[str]:
        origins = [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]
        if self.RENDER_EXTERNAL_URL.strip() and self.RENDER_EXTERNAL_URL.strip() not in origins:
            origins.append(self.RENDER_EXTERNAL_URL.strip())
        return origins

    @property
    def normalized_database_url(self) -> str:
        url = (self.DATABASE_URL or "").strip()
        if url.startswith("DATABASE_URL="):
            url = url[len("DATABASE_URL="):].strip()
        if url.startswith("psql "):
            url = url[5:].strip()
        url = url.strip().strip("'\"")
        if not url:
            return f"sqlite:///{(ROOT_DIR / 'smart_canteen.db').as_posix()}"
        if "://" not in url:
            raise ValueError(
                "Invalid DATABASE_URL: missing '://'. In Render -> Environment, set DATABASE_URL to your "
                "Render PostgreSQL 'Internal Database URL' (starts with postgresql://...)."
            )
        if url.startswith("postgres://"):
            return "postgresql+psycopg://" + url[len("postgres://"):]
        if url.startswith("postgresql://"):
            return "postgresql+psycopg://" + url[len("postgresql://"):]
        return url

    @property
    def is_demo_enabled(self) -> bool:
        return bool(self.DEMO_MODE and self.APP_ENV.strip().lower() != "production")


_WEAK_JWT_SECRETS = {
    "",
    "dev-local-jwt-secret-key-smart-canteen-ml05",
    "change-this-to-a-long-random-secret-in-production",
    "change-me-in-production-to-a-long-random-string",
}


def validate_production_settings(cfg: Settings) -> None:
    if cfg.APP_ENV.strip().lower() == "production":
        secret = (cfg.JWT_SECRET_KEY or "").strip()
        if secret in _WEAK_JWT_SECRETS or len(secret) < 32:
            raise RuntimeError(
                "Refusing to start in production without a strong JWT_SECRET_KEY (at least 32 random characters)."
            )


@lru_cache()
def get_settings() -> Settings:
    return Settings()
