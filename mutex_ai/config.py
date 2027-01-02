"""Local profiles. No configuration here enables a live model or remote actions."""

import json
from pathlib import Path
from typing import Literal, Self
from urllib.parse import urlsplit

from psycopg.conninfo import conninfo_to_dict
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[1]
Zone = Literal["operations", "lab"]
PORTS = {"operations": 55431, "lab": 55432}


class CardPin(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    url: str
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="AEGIS_", extra="forbid", frozen=True, hide_input_in_errors=True
    )
    profile: Literal["offline", "development"] = "offline"
    zone: Zone = "operations"
    model: Literal["offline"] = "offline"
    issuer: str | None = None
    audience: str | None = None
    cards: dict[str, CardPin] = Field(default_factory=dict)
    database_dsn: SecretStr | None = Field(default=None, repr=False)
    timeout_seconds: int = Field(default=60, ge=1, le=60)
    max_tools: int = Field(default=8, ge=0, le=100)
    max_models: int = Field(default=6, ge=0, le=100)
    log_level: Literal["INFO", "WARNING", "ERROR"] = "INFO"

    @model_validator(mode="after")
    def validate_boundary(self) -> Self:
        if self.profile == "offline":
            if (
                self.database_dsn is not None
                or self.cards
                or self.issuer is not None
                or self.audience is not None
            ):
                raise ValueError("offline profile forbids external bindings")
            return self
        if (
            not self.database_dsn
            or self.issuer != f"https://{self.zone}.localhost"
            or self.audience != f"aegis:{self.zone}:agent"
        ):
            raise ValueError("missing or incorrect development identity")
        try:
            params = conninfo_to_dict(self.database_dsn.get_secret_value())
        except Exception:
            raise ValueError("invalid local DSN") from None
        if (
            params.get("host") != "127.0.0.1"
            or params.get("port") != str(PORTS[self.zone])
            or params.get("dbname") != "aegis_" + self.zone
            or set(params) - {"host", "port", "dbname", "user", "password"}
            or not params.get("user")
            or not params.get("password")
        ):
            raise ValueError("expected local zone database")
        registry = json.loads((ROOT / "docs/agent-registry.json").read_text())
        roles = {a["id"] for a in registry["agents"] if a["zone"] == self.zone}
        for role, pin in self.cards.items():
            url = urlsplit(pin.url)
            if (
                role not in roles
                or url.scheme != "https"
                or url.hostname != f"{self.zone}.localhost"
                or url.username is not None
                or url.query
                or url.fragment
                or url.path != f"/{role}/.well-known/agent-card.json"
            ):
                raise ValueError("invalid Agent Card binding")
        return self

    def require_card(self, role: str) -> CardPin:
        if role not in self.cards:
            raise PermissionError("unregistered A2A peer")
        return self.cards[role]
