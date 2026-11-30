"""Database connection settings."""
from .config import setting


def database_url() -> str:
    """DATABASE_URL from the environment, or from a .env file in the project root."""
    url = setting("DATABASE_URL")
    if url:
        return url
    raise RuntimeError(
        "DATABASE_URL is not set. Copy .env.example to .env and fill in your Postgres password."
    )


def connect():
    import psycopg  # imported here so the parsers and tests don't need it
    return psycopg.connect(database_url())
