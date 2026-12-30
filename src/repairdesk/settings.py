"""Explicit app setup. Imports never start a database or send a trace."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv


@dataclass(frozen=True)
class Settings:
    mode: Literal["offline", "live"]
    database_url: str = field(repr=False)
    mongo_uri: str = field(repr=False)
    model: str

    @classmethod
    def from_environment(cls, env_file: Path | None = None) -> "Settings":
        load_dotenv(env_file or Path.cwd() / ".env", override=False)
        mode = os.getenv("REPAIRDESK_MODE", "offline").strip() or "offline"
        if mode not in {"offline", "live"}:
            raise ValueError("REPAIRDESK_MODE must be offline or live")
        pg = os.getenv("REPAIRDESK_DATABASE_URL", "").strip()
        mongo = os.getenv("REPAIRDESK_MONGO_URI", "").strip()
        if bool(pg) != bool(mongo):
            raise ValueError(
                "Set both REPAIRDESK_DATABASE_URL and REPAIRDESK_MONGO_URI for database mode"
            )
        if pg and not pg.startswith("postgresql+psycopg://"):
            raise ValueError("Use postgresql+psycopg:// for the PostgreSQL URL")
        return cls(mode, pg, mongo, os.getenv("REPAIRDESK_MODEL", "").strip())
