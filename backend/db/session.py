"""Database engine for TaxSaathi.

DATABASE_URL selects where rows are stored:

- Unset, and ENV is development: a SQLite file at data/app.db.
- postgresql://... : PostgreSQL on this machine, through psycopg2.

The URL is used as written. sslmode is not added. PostgreSQL on the same
server does not need SSL; put sslmode in DATABASE_URL only when that server
requires it.

If DATABASE_URL is set and PostgreSQL cannot be reached, startup fails.
Rows are never written to a fallback file.
"""
import os
import logging
import re
from typing import Generator

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base, Session

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Load .env from backend/ and workspace root
_this_dir = os.path.dirname(os.path.abspath(__file__))
_backend_dir = os.path.dirname(_this_dir)       # backend/
_root_dir = os.path.dirname(_backend_dir)        # repo root

load_dotenv(os.path.join(_backend_dir, ".env.development"), override=False)
load_dotenv(os.path.join(_backend_dir, "env.development"), override=False)
load_dotenv(os.path.join(_backend_dir, ".env"), override=False)
load_dotenv(os.path.join(_root_dir, ".env"), override=False)

_DEV_ENVS = {"development", "dev", "test"}
_URL_IN_TEXT = re.compile(r"postgres(?:ql)?(?:\+\w+)?://\S+")


def redact_database_url(message: str) -> str:
    """Remove connection strings so logs and errors do not carry a password."""
    return _URL_IN_TEXT.sub("postgresql://***", message)


def sqlite_file_url() -> str:
    data_dir = os.path.join(_root_dir, "data")
    os.makedirs(data_dir, exist_ok=True)
    db_path = os.path.join(data_dir, "app.db").replace("\\", "/")
    return f"sqlite:///{db_path}"


def normalize_database_url(database_url: str) -> str:
    """Turn a libpq URL into a SQLAlchemy URL.

    postgresql:// and postgres:// become postgresql+psycopg2://.
    Query parameters, including sslmode, are left unchanged.
    """
    url = database_url.strip()
    if len(url) >= 2 and url[0] == url[-1] and url[0] in {'"', "'"}:
        url = url[1:-1].strip()
    if url.startswith("postgres://"):
        url = "postgresql://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        url = "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


def build_database_url() -> str:
    database_url = os.getenv("DATABASE_URL", "").strip()
    if not database_url:
        env = os.getenv("ENV", "development").strip().lower()
        if env not in _DEV_ENVS:
            raise RuntimeError(
                "DATABASE_URL is required when ENV is not development. "
                "Set it to PostgreSQL on this server, for example "
                "postgresql://taxsaathi:PASSWORD@127.0.0.1:5432/taxsaathi"
            )
        return sqlite_file_url()
    return normalize_database_url(database_url)


def create_db_engine():
    url = build_database_url()

    if url.startswith("postgresql"):
        # SQLAlchemy is the pool. A single API on this server does not need
        # a second pooler. 5 steady connections plus 10 burst stays well
        # under PostgreSQL's default max_connections of 100.
        logger.info("Connecting to PostgreSQL.")
        eng = create_engine(
            url,
            connect_args={"connect_timeout": 10, "application_name": "taxsaathi"},
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=10,
            pool_recycle=1800,
        )
        try:
            with eng.connect() as conn:
                conn.execute(text("SELECT 1"))
            logger.info("Connected to PostgreSQL.")
            return eng
        except Exception as exc:
            eng.dispose()
            logger.error(
                "PostgreSQL connection failed: %s",
                redact_database_url(str(exc)),
            )
            raise RuntimeError(
                "Could not connect to PostgreSQL. Check DATABASE_URL and "
                "that PostgreSQL is running on this server."
            ) from exc

    logger.info("Using SQLite database: %s", url)
    return create_engine(url, connect_args={"check_same_thread": False})


engine = create_db_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
