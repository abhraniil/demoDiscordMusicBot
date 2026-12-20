"""Settings, read from environment variables (or a .env file next to the bot)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import Optional

from dotenv import load_dotenv


class ConfigError(Exception):
    pass


def _number(name: str, default: float, low: float, high: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        value = float(raw)
    except ValueError as error:
        raise ConfigError(f"{name} must be a number, got {raw!r}") from error
    if not low <= value <= high:
        raise ConfigError(f"{name} must be between {low:g} and {high:g}, got {value:g}")
    return value


@dataclass(frozen=True)
class Config:
    token: str
    dev_guild_id: Optional[int]
    idle_timeout: float
    default_volume: float
    max_playlist: int

    @classmethod
    def from_env(cls) -> "Config":
        load_dotenv()
        token = os.getenv("DISCORD_TOKEN", "").strip()
        if not token:
            raise ConfigError("DISCORD_TOKEN is not set. Copy .env.example to .env and add your bot token.")
        guild = os.getenv("DEV_GUILD_ID", "").strip()
        if guild and not guild.isdigit():
            raise ConfigError(f"DEV_GUILD_ID must be a server ID (digits only), got {guild!r}")
        return cls(
            token=token,
            dev_guild_id=int(guild) if guild else None,
            idle_timeout=_number("IDLE_TIMEOUT_SECONDS", 300, 10, 86400),
            default_volume=_number("DEFAULT_VOLUME_PERCENT", 50, 0, 150) / 100,
            max_playlist=int(_number("MAX_PLAYLIST_SONGS", 100, 1, 500)),
        )
