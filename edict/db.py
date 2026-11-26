"""Database connection settings."""
import os
from pathlib import Path

_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


def database_url() -> str:
    """DATABASE_URL from the environment, or from a .env file in the project root."""
    url = os.environ.get("DATABASE_URL")
    if url:
        return url
    if _ENV_FILE.exists():
        for line in _ENV_FILE.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line.startswith("DATABASE_URL="):
                return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise RuntimeError(
        "DATABASE_URL is not set. Copy .env.example to .env and fill in your Postgres password."
    )


def connect():
    import psycopg  # imported here so the parsers and tests don't need it
    return psycopg.connect(database_url())
