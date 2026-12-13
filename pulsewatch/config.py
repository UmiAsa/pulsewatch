from __future__ import annotations

import os
import re
import tomllib
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

_ENV_PATTERN = re.compile(r"\$\{([A-Z0-9_]+)\}")


def _expand_env(value: object) -> object:
    if isinstance(value, str):
        return _ENV_PATTERN.sub(lambda m: os.environ.get(m.group(1), ""), value)
    if isinstance(value, list):
        return [_expand_env(item) for item in value]
    if isinstance(value, dict):
        return {k: _expand_env(v) for k, v in value.items()}
    return value


class MonitorSettings(BaseModel):
    interval_seconds: int = Field(default=30, ge=5)
    timeout_seconds: float = Field(default=5.0, gt=0)
    state_file: Path = Path("data/state.json")


class LoggingSettings(BaseModel):
    dir: Path = Path("logs")
    level: str = "INFO"
    max_bytes: int = 2 * 1024 * 1024
    backup_count: int = 5


class TelegramAlertSettings(BaseModel):
    enabled: bool = False
    bot_token: str = ""
    chat_id: str = ""


class DiscordAlertSettings(BaseModel):
    enabled: bool = False
    webhook_url: str = ""


class AlertsSettings(BaseModel):
    failure_threshold: int = Field(default=2, ge=1)
    cooldown_seconds: int = Field(default=300, ge=0)
    notify_on_recovery: bool = True
    telegram: TelegramAlertSettings = Field(default_factory=TelegramAlertSettings)
    discord: DiscordAlertSettings = Field(default_factory=DiscordAlertSettings)


class TargetConfig(BaseModel):
    name: str
    type: Literal["http", "tcp"] = "http"
    url: str | None = None
    expected_status: int = 200
    contains: str | None = None
    host: str | None = None
    port: int | None = None


class AppConfig(BaseModel):
    monitor: MonitorSettings = Field(default_factory=MonitorSettings)
    logging: LoggingSettings = Field(default_factory=LoggingSettings)
    alerts: AlertsSettings = Field(default_factory=AlertsSettings)
    targets: list[TargetConfig] = Field(default_factory=list)


def load_config(path: Path) -> AppConfig:
    raw = tomllib.loads(path.read_text(encoding="utf-8"))
    expanded = _expand_env(raw)
    return AppConfig.model_validate(expanded)