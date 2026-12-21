from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]

class Settings(BaseSettings):
    app_name: str = "Smart Agriculture API"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"
    database_url: str = "postgresql+psycopg://smart_agri:change_this_password@localhost:5432/smart_agriculture"
    frontend_origin: str = "http://localhost:5173"
    auth_secret_key: str | None = None
    auth_cookie_mode: bool = False
    auth_cookie_secure: bool = True
    auth_cookie_domain: str | None = None
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    sms_provider: str = "disabled"
    msg91_authkey: str | None = None
    msg91_otp_template_id: str | None = None
    weather_provider: str = "disabled"
    weather_geocoding_url: str = "https://geocoding-api.open-meteo.com/v1/search"
    weather_forecast_url: str = "https://api.open-meteo.com/v1/forecast"
    weather_api_key: str | None = None
    weather_commercial_license_confirmed: bool = False
    upload_storage_backend: str = "local"
    upload_storage_path: Path = PROJECT_ROOT / "backend" / "private_uploads"

    model_config = SettingsConfigDict(env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8", extra="ignore")

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
