import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    app_name: str = "Argus"
    data_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[3] / "data" / "synthetic")
    mongodb_uri: str = field(default_factory=lambda: os.getenv("MONGODB_URI", ""))
    mongodb_database: str = field(default_factory=lambda: os.getenv("MONGODB_DATABASE", "argus"))
    redis_url: str = field(default_factory=lambda: os.getenv("REDIS_URL", ""))
    openai_api_key: str = field(default_factory=lambda: os.getenv("OPENAI_API_KEY", ""))
    embedding_model: str = field(default_factory=lambda: os.getenv("OPENAI_EMBEDDING_MODEL", "text-embedding-3-small"))
    groq_primary_model: str = field(default_factory=lambda: os.getenv("GROQ_PRIMARY_MODEL", "llama-3.3-70b-versatile"))
    groq_fallback_model: str = field(default_factory=lambda: os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-120b"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
