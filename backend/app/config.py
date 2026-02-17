from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    app_env: str = "development"
    app_debug: bool = True

    # Database
    database_url: str = "postgresql+asyncpg://coinbot:coinbot_password@localhost:5432/coinbot_db"
    redis_url: str = "redis://localhost:6379/0"

    # JWT
    jwt_secret_key: str = "your-super-secret-jwt-key-change-this"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    # Encryption
    aes_secret_key: str = "your-32-byte-aes-secret-key-here"

    # Upbit
    upbit_access_key: str = ""
    upbit_secret_key: str = ""

    # Telegram
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    # KakaoTalk
    kakao_rest_api_key: str = ""
    kakao_redirect_uri: str = "http://localhost:3000/api/kakao/callback"

    # CORS
    cors_origins: str = "http://localhost:3000"

    # 2FA
    totp_issuer: str = "CoinBot"

    backend_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


@lru_cache()
def get_settings() -> Settings:
    return Settings()
