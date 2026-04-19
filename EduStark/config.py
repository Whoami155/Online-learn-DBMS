import os
from pathlib import Path

from sqlalchemy.engine.url import make_url

_BASE_DIR = Path(__file__).resolve().parent


def _database_url_from_env(default_mysql: str) -> str:
    raw = os.getenv("DATABASE_URL", default_mysql).strip()
    try:
        parsed = make_url(raw)
    except Exception as exc:
        raise ValueError(
            f"Invalid DATABASE_URL ({exc}). Check quoting and special characters."
        ) from exc
    # Common mistake: password contains "@" but is not percent-encoded -> host becomes "@localhost"
    if parsed.drivername.startswith("mysql") and parsed.host and "@" in parsed.host:
        raise ValueError(
            "DATABASE_URL is malformed: the hostname looks invalid. "
            "If your MySQL password contains '@', URL-encode it as %40 "
            "(example: mysql+pymysql://root:pass%40word@localhost:3306/db)."
        )
    return raw


class Config:
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    # MySQL (default). Matches docker-compose.yml (root/password, database edustark).
    # Create the database first, e.g. CREATE DATABASE edustark CHARACTER SET utf8mb4;
    # Optional: set DATABASE_URL to SQLite for local-only dev, e.g.
    #   DATABASE_URL=sqlite:///C:/path/to/EduStark/edustark.db
    _default_mysql = (
        "mysql+pymysql://root:password@localhost:3306/edustark?charset=utf8mb4"
    )
    SQLALCHEMY_DATABASE_URI = _database_url_from_env(_default_mysql)
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_pre_ping": True}

    UPLOAD_FOLDER = str(_BASE_DIR / "uploads" / "submissions")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16 MB
