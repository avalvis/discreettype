import json
from pathlib import Path
from typing import Optional
from pydantic import BaseModel, Field


DEFAULT_CONFIG_PATH = Path.home() / ".typing_tool" / "config.json"


class AppConfig(BaseModel):
    """Persistent user preferences for the typing tool."""

    theme: str = "dark_plus"
    default_mode: str = "ide"
    daily_goal: int = Field(default=5, ge=1, le=100)
    pace_target_wpm: Optional[int] = Field(default=None, ge=10, le=250)


class ConfigManager:
    """Loads and saves user preferences in ~/.typing_tool/config.json."""

    def __init__(self, config_path: Path = DEFAULT_CONFIG_PATH):
        self.config_path = config_path

    def load(self) -> AppConfig:
        if not self.config_path.exists():
            return AppConfig()
        try:
            raw = json.loads(self.config_path.read_text(encoding="utf-8"))
            return AppConfig(**raw)
        except Exception:
            return AppConfig()

    def save(self, config: AppConfig) -> None:
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        self.config_path.write_text(
            json.dumps(config.model_dump(), indent=4),
            encoding="utf-8",
        )
