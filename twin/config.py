import json
import os
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    provider: str = "ollama"
    model: str = "llama3"
    api_key: Optional[str] = None
    base_url: str = "http://localhost:11434"


class TwinConfig(BaseModel):
    vault_path: Optional[str] = None
    llm: LLMConfig = Field(default_factory=LLMConfig)
    screen_observation: bool = False
    setup_complete: bool = False
    port: int = 7842


TWIN_DIR = Path.home() / ".twin"
CONFIG_PATH = TWIN_DIR / "config.json"


def ensure_twin_dir() -> Path:
    TWIN_DIR.mkdir(parents=True, exist_ok=True)
    return TWIN_DIR


def load_config() -> TwinConfig:
    ensure_twin_dir()
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH, "r") as f:
            data = json.load(f)
        return TwinConfig(**data)
    return TwinConfig()


def save_config(config: TwinConfig) -> None:
    ensure_twin_dir()
    with open(CONFIG_PATH, "w") as f:
        json.dump(config.model_dump(), f, indent=2)
