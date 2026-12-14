from functools import lru_cache
from pathlib import Path
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    APP_NAME: str = "Smart Canteen Food Waste Planner"
    APP_ENV: str = "development"
    DEBUG: bool = False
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
    EMAILJS_SERVICE_ID: str = ""
    EMAILJS_TEMPLATE_ID: str = ""
    EMAILJS_PUBLIC_KEY: str = ""
    EMAILJS_PRIVATE_KEY: str = ""
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"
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
        return [origin.strip() for origin in self.CORS_ORIGINS.split(",") if origin.strip()]


@lru_cache()
def get_settings() -> Settings:
    return Settings()
