from sqlalchemy import create_engine, event
from sqlalchemy.orm import (
    DeclarativeBase,
    sessionmaker,
)

from app.core.config import config


class Base(DeclarativeBase):
    pass


DATABASE_PATH = (
    config.settings.data_dir / "assistant.db"
)

DATABASE_URL = f"sqlite:///{DATABASE_PATH}"


def build_engine(url):
    engine = create_engine(
        url,
        connect_args={
            "check_same_thread": False,
            "timeout": 10,
        },
    )

    @event.listens_for(engine, "connect")
    def configure_sqlite(connection, _):
        cursor = connection.cursor()

        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=10000")

        cursor.close()

    return engine


engine = build_engine(DATABASE_URL)

SessionLocal = sessionmaker(
    bind=engine,
    expire_on_commit=False,
)


def get_db():
    with SessionLocal() as session:
        yield session