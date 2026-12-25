import os
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

# Resolve .env path relative to this file
env_path = Path(__file__).resolve().parent.parent / ".env"

class Settings(BaseSettings):
    DATABASE_URL: str = "sqlite:///./twiggy_genie.db"
    JWT_SECRET: str = "very_secret_default_key_that_is_long_enough_32_chars"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7  # 7 days
    
    GEMINI_API_KEY: Optional[str] = None
    GROQ_API_KEY: Optional[str] = None
    
    # Eval settings
    EVAL_DEFAULT_BUDGET: int = 2000

    model_config = SettingsConfigDict(env_file=str(env_path), extra="ignore")

    def normalize_db_url(self):
        url = (self.DATABASE_URL or "").strip().strip('"').strip("'")
        if not url:
            return "sqlite:///./twiggy_genie.db"
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+psycopg://", 1)
        elif url.startswith("postgresql://") and "+psycopg" not in url:
            url = url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url

settings = Settings()
# Apply normalization
settings.DATABASE_URL = settings.normalize_db_url()
