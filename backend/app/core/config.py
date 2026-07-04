import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    app_name: str = "Argus"
    data_dir: Path = field(default_factory=lambda: Path(__file__).resolve().parents[3] / "data" / "synthetic")
    groq_primary_model: str = field(default_factory=lambda: os.getenv("GROQ_PRIMARY_MODEL", "llama-3.3-70b-versatile"))
    groq_fallback_model: str = field(default_factory=lambda: os.getenv("GROQ_FALLBACK_MODEL", "openai/gpt-oss-120b"))


@lru_cache
def get_settings() -> Settings:
    return Settings()
