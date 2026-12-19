from __future__ import annotations
import os
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlparse
from dotenv import load_dotenv
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from .analysis_config import valid_schema

ROOT = Path(__file__).resolve().parents[2]

load_dotenv(ROOT / ".env")


class ConfigError(Exception):
    pass


def _normalize(url: str) -> str:
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]

    if url.startswith("postgresql://"):
        url = "postgresql+psycopg://" + url[len("postgresql://"):]

    return url


def make_engine(url: Optional[str], *, require_ssl: bool = True) -> Engine:
    if not url:
        raise ConfigError("URL database belum dikonfigurasi.")

    normalized_url = _normalize(url)
    parsed_url = urlparse(normalized_url.replace("+psycopg", ""))

    host = parsed_url.hostname or ""

    is_local = (
        host in ("", "localhost", "127.0.0.1", "::1")
        or host.startswith("/")
    )

    query_parameters = parse_qs(parsed_url.query)
    ssl_mode = query_parameters.get("sslmode", [""])[0]

    if (
        require_ssl
        and not is_local
        and ssl_mode not in ("require", "verify-ca", "verify-full")
    ):
        separator = "&" if "?" in normalized_url else "?"
        normalized_url = f"{normalized_url}{separator}sslmode=require"

    return create_engine(
        normalized_url,
        pool_pre_ping=True,
        pool_size=3,
        max_overflow=2,
        pool_recycle=300
    )


def use_schema(engine: Engine, schema: str) -> Engine:
    search_path = f'"{valid_schema(schema)}", public'

    @event.listens_for(engine, "begin")
    def _set_path(conn):
        conn.exec_driver_sql(
            f"SET LOCAL search_path TO {search_path}"
        )

    return engine


def engines_from_settings(
    get,
    schema: str = "analytics"
) -> tuple[Engine, Engine]:
    source_url = get("source_url") or os.getenv("SOURCE_DATABASE_URL")

    analytics_url = (
        get("analytics_url")
        or os.getenv("ANALYSIS_DATABASE_URL")
        or os.getenv("ANALYTICS_DATABASE_URL")
        or source_url
    )

    source_engine = make_engine(source_url)

    analytics_engine = use_schema(
        make_engine(analytics_url),
        schema
    )

    return source_engine, analytics_engine