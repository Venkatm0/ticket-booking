"""Database connection: one engine, one session factory, one declarative base."""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./ticket_booking.db")

# SQLite needs this flag because FastAPI handles requests on several threads.
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


class Base(DeclarativeBase):
    """Parent class of every table."""


def get_db():
    """FastAPI dependency: one database session per request."""
    with SessionLocal() as db:
        yield db