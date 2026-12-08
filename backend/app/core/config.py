import math
import os
from pathlib import Path
from urllib.parse import urlsplit

from dotenv import load_dotenv
from pydantic import BaseModel, ConfigDict, Field, field_validator

load_dotenv(Path(__file__).resolve().parents[2] / ".env")


class Settings(BaseModel):
    model_config = ConfigDict(frozen=True)
    base_url: str = "http://127.0.0.1:11434"
    model: str = "qwen2.5:1.5b"
    timeout: float = Field(default=180, gt=0, le=600)
    temperature: float = Field(default=0.3, ge=0, le=1, allow_inf_nan=False)
    num_predict: int = Field(default=512, ge=128, le=4096)
    num_ctx: int = Field(default=2048, ge=2048, le=32768)
    keep_alive: str = Field(default="30m", pattern=r"^\d+(s|m|h)$")
    history_chars: int = Field(default=8000, ge=0, le=24000)
    cors_origins: list[str] = ["http://localhost:5173", "http://127.0.0.1:5173"]

    @field_validator("base_url")
    @classmethod
    def validate_base_url(cls, value: str) -> str:
        value = value.strip().rstrip("/")
        parsed = urlsplit(value)
        if (parsed.scheme not in {"http", "https"}
                or parsed.hostname not in {"localhost", "127.0.0.1", "::1"}
                or parsed.username or parsed.password or parsed.query
                or parsed.fragment or parsed.path):
            raise ValueError("OLLAMA_BASE_URL must be a local HTTP(S) origin without credentials or a path.")
        _ = parsed.port  # Reject invalid port syntax.
        return value

    @field_validator("model")
    @classmethod
    def validate_model(cls, value: str) -> str:
        value = value.strip()
        if not value or len(value) > 200 or any(char.isspace() for char in value):
            raise ValueError("OLLAMA_MODEL must be a non-empty model name without whitespace.")
        return value

    @field_validator("timeout")
    @classmethod
    def validate_timeout(cls, value: float) -> float:
        if not math.isfinite(value):
            raise ValueError("OLLAMA_TIMEOUT_SECONDS must be finite.")
        return value


def get_settings() -> Settings:
    return Settings(
        base_url=os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434"),
        model=os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
        timeout=os.getenv("OLLAMA_TIMEOUT_SECONDS", "180"),
        temperature=os.getenv("OLLAMA_TEMPERATURE", "0.3"),
        num_predict=os.getenv("OLLAMA_NUM_PREDICT", "512"),
        num_ctx=os.getenv("OLLAMA_NUM_CTX", "2048"),
        keep_alive=os.getenv("OLLAMA_KEEP_ALIVE", "30m"),
        history_chars=os.getenv("OLLAMA_HISTORY_CHARS", "8000"),
        cors_origins=[origin.strip() for origin in os.getenv(
            "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"
        ).split(",") if origin.strip()],
    )
