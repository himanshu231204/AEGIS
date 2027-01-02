"""Local bootstrap commands. No external providers or production credentials."""

import argparse
import os
import secrets
from importlib.metadata import version
from pathlib import Path

import psycopg
from psycopg.conninfo import make_conninfo
from pydantic import SecretStr
from pydantic_settings import SettingsConfigDict, SettingsError

from .config import PORTS, Settings, Zone
from .migrations import migrate, seed
from .paths import WORK
from .telemetry import Telemetry

LOCAL = WORK / ".mutex-ai"


class FileSettings(Settings):
    model_config = SettingsConfigDict(env_file=WORK / ".env")


def initialize() -> None:
    LOCAL.mkdir(mode=0o700, exist_ok=True)
    for zone in PORTS:
        path = LOCAL / (zone + ".password")
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            continue
        with os.fdopen(fd, "w") as stream:
            stream.write(secrets.token_hex(32))


def local_settings(zone: Zone, folder: Path = LOCAL) -> Settings:
    password = (folder / (zone + ".password")).read_text().strip()
    if not password:
        raise ValueError("missing password")
    return Settings(
        profile="development",
        zone=zone,
        issuer=f"https://{zone}.localhost",
        audience=f"mutex_ai:{zone}:agent",
        database_dsn=SecretStr(
            make_conninfo(
                host="127.0.0.1",
                dbname="mutex_ai_" + zone,
                user="mutex_ai_owner",
                port=PORTS[zone],
                password=password,
            )
        ),
    )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "operation", choices=["check", "init", "migrate", "status", "seed"]
    )
    parser.add_argument("--zone", choices=tuple(PORTS))
    args = parser.parse_args()
    if args.operation == "init":
        initialize()
        return 0
    if args.operation == "check":
        settings: Settings = FileSettings()
    else:
        if not args.zone:
            parser.error("select --zone operations or --zone lab")
        settings = local_settings(args.zone)
    telemetry = Telemetry(settings)
    try:
        with telemetry.operation(args.operation):
            if args.operation == "check":
                print(
                    f"{settings.profile}/{settings.zone} ADK {version('google-adk')} A2A SDK {version('a2a-sdk')}"
                )
                return 0
            if not settings.database_dsn:
                raise ValueError("local database required")
            with psycopg.connect(
                settings.database_dsn.get_secret_value(),
                autocommit=True,
                connect_timeout=5,
            ) as db:
                if args.operation == "seed":
                    print(settings.zone, "synthetic tenant", seed(db, settings.zone))
                else:
                    pending = migrate(
                        db, settings.zone, check=args.operation == "status"
                    )
                    print(
                        settings.zone,
                        args.operation,
                        ", ".join(pending) or "up to date",
                    )
                    if pending and args.operation == "status":
                        return 1
    finally:
        telemetry.close()
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (SettingsError, ValueError, OSError, psycopg.Error) as exc:
        raise SystemExit(
            f"{type(exc).__name__}: check the local profile, database and migration history"
        ) from None
