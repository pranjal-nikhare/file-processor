from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from config.config import Database

_is_sqlite = (Database.URL or "").startswith("sqlite")

engine = create_engine(
    Database.URL or "sqlite:///./app.db",
    echo=Database.DEBUG_LOGS,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
)

SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from database import models  # noqa: F401  ensure models are registered
    Base.metadata.create_all(bind=engine)
