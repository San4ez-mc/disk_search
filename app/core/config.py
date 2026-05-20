from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Drive AI Backend"
    app_version: str = "0.1.0"
    app_base_url: str = "http://localhost:8000"
    frontend_url: str = "http://localhost:3000"
    database_url: str = Field(
        default="postgresql+asyncpg://user:pass@localhost:5432/driveai",
        alias="DATABASE_URL",
    )
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")
    jwt_secret: str = Field(default="change-me", alias="JWT_SECRET")
    google_client_id: str = Field(default="", alias="GOOGLE_CLIENT_ID")
    google_client_secret: str = Field(default="", alias="GOOGLE_CLIENT_SECRET")
    google_redirect_uri: str = Field(
        default="http://localhost:8000/api/auth/callback",
        alias="GOOGLE_REDIRECT_URI",
    )
    claude_api_key: str = Field(default="", alias="CLAUDE_API_KEY")
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")

    @property
    def cors_origins(self) -> list[str]:
        return [self.frontend_url, self.app_base_url]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
