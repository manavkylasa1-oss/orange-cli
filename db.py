

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, scoped_session, declarative_base
from cli_orange.infra.config import DATABASE_URL

# Base class for all ORM models
Base = declarative_base()

# Fallback URL if env var is missing (useful for tests / other machines)
DEFAULT_URL = "mysql+pymysql://root:password@localhost:3306/orange_cli"

engine = create_engine(
    DATABASE_URL or DEFAULT_URL,
    echo=False,          # keep False for normal use; can turn True when debugging
    future=True,
)

SessionLocal = scoped_session(
    sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
)


def get_session():
    """
    Return a new SQLAlchemy session.
    Used by services (UsersService, PortfolioService, etc.).
    """
    return SessionLocal()


def init_db() -> None:
    """
    Create all tables if they don't already exist.
    This is called once at app startup and in tests.
    """
    # Import models so they are registered with Base.metadata
    from cli_orange.data import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
