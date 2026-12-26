from pathlib import Path
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")
    database_url: str = f"sqlite:///{ROOT / 'twiggy.sqlite3'}"
    eval_token_signing_secret: str = Field(default="", repr=False)
    supabase_url: str = ""
    supabase_jwt_secret: str = Field(default="", repr=False)
    supabase_audience: str = "authenticated"
    google_api_key: str = Field(default="", repr=False)
    llm_model: str = "gemini-3.5-flash-lite"
    demo_agent: bool = False
    public_api_base_url: str = "http://localhost:8000"
    mcp_url: str = "http://127.0.0.1:8000/mcp"
    allowed_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]
    confirmation_ttl_seconds: int = Field(default=300, ge=1)
    accepted_seconds: int = 10
    preparing_seconds: int = 25
    delivery_seconds: int = 50
    delivered_seconds: int = 90
    eval_token_ttl_seconds: int = 86400


@lru_cache
def settings() -> Settings:
    return Settings()
