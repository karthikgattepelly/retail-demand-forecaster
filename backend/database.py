"""SQLAlchemy database configuration for the retail demand application.

Credentials are read only from environment variables (or a local .env file).
No credential values are logged or written to source files.
"""

import logging
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator, Optional

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine, URL
from sqlalchemy.orm import declarative_base, sessionmaker

logger = logging.getLogger("database")

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")

Base = declarative_base()
SessionLocal = sessionmaker(
    autoflush=False,
    autocommit=False,
    expire_on_commit=False,
    future=True,
)

_settings: Optional["DatabaseSettings"] = None
_engine: Optional[Engine] = None


@dataclass(frozen=True)
class DatabaseSettings:
    host: str
    port: int
    user: str
    password: str
    database: str
    charset: str
    echo: bool
    connect_timeout: int

    @classmethod
    def from_env(cls) -> "DatabaseSettings":
        required = ("DB_USER", "DB_PASSWORD", "DB_NAME")
        missing = [name for name in required if not os.getenv(name)]
        if missing:
            raise RuntimeError(
                "Missing required database environment variables: " + ", ".join(missing)
            )

        database = os.environ["DB_NAME"].strip()
        if not re.fullmatch(r"[A-Za-z0-9_]+", database):
            raise RuntimeError(
                "DB_NAME must contain only letters, numbers, and underscores."
            )

        try:
            port = int(os.getenv("DB_PORT", "3307").strip())
        except ValueError as exc:
            raise RuntimeError("DB_PORT must be an integer.") from exc

        try:
            connect_timeout = int(os.getenv("DB_CONNECT_TIMEOUT", "10").strip())
        except ValueError as exc:
            raise RuntimeError("DB_CONNECT_TIMEOUT must be an integer.") from exc

        echo = os.getenv("DB_ECHO", "false").strip().lower() in {
            "1",
            "true",
            "yes",
            "on",
        }

        return cls(
            host=os.getenv("DB_HOST", "127.0.0.1").strip(),
            port=port,
            user=os.environ["DB_USER"].strip(),
            password=os.environ["DB_PASSWORD"],
            database=database,
            charset=os.getenv("DB_CHARSET", "utf8mb4").strip() or "utf8mb4",
            echo=echo,
            connect_timeout=connect_timeout,
        )


def get_settings() -> DatabaseSettings:
    """Return cached database settings loaded from the environment."""
    global _settings
    if _settings is None:
        _settings = DatabaseSettings.from_env()
    return _settings


def _build_url(*, include_database: bool = True) -> URL:
    settings = get_settings()
    return URL.create(
        "mysql+pymysql",
        username=settings.user,
        password=settings.password,
        host=settings.host,
        port=settings.port,
        database=settings.database if include_database else None,
        query={
            "charset": settings.charset,
            "connect_timeout": str(settings.connect_timeout),
        },
    )


def get_engine() -> Engine:
    """Return the application engine, creating it once on first use."""
    global _engine
    if _engine is None:
        settings = get_settings()
        _engine = create_engine(
            _build_url(),
            echo=settings.echo,
            pool_pre_ping=True,
            future=True,
        )
        SessionLocal.configure(bind=_engine)
    return _engine


def get_admin_engine() -> Engine:
    """Return an engine connected to the MySQL server without a default database."""
    settings = get_settings()
    return create_engine(
        _build_url(include_database=False),
        echo=settings.echo,
        pool_pre_ping=True,
        future=True,
    )


def init_database() -> dict:
    """Verify MySQL connectivity and confirm all required tables exist."""
    settings = get_settings()
    engine = get_engine()

    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        tables = {row[0] for row in connection.execute(text("SHOW TABLES"))}

    required = {"products", "weekly_demand", "prediction_history"}
    missing = sorted(required - tables)
    if missing:
        raise RuntimeError(
            "MySQL database is missing required table(s): " + ", ".join(missing)
        )

    logger.info(
        "MySQL connection verified at %s:%s/%s",
        settings.host,
        settings.port,
        settings.database,
    )
    return {
        "active_source": "mysql",
        "connection": "connected",
        "database": settings.database,
        "host": settings.host,
        "port": settings.port,
    }


def get_db() -> Iterator:
    """Yield a SQLAlchemy session for request-scoped dependency use."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
