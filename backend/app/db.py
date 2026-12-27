from sqlalchemy import create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import DeclarativeBase, sessionmaker
from .config import settings, ROOT


class Base(DeclarativeBase):
    pass


def make_engine(url: str):
    if (
        url.startswith("sqlite:///")
        and not url.startswith("sqlite:////")
        and url != "sqlite:///:memory:"
    ):
        url = f"sqlite:///{ROOT / url.removeprefix('sqlite:///')}"
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+psycopg://", 1)
    elif url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+psycopg://", 1)
    if url.startswith("sqlite"):
        engine = create_engine(
            url, connect_args={"check_same_thread": False}, pool_pre_ping=True
        )

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, _):
            connection.execute("PRAGMA foreign_keys=ON")

        return engine
    parsed = make_url(url)
    if (parsed.host or "").endswith(".pooler.supabase.com"):
        # Leave room for a rolling deployment and Supabase's own services.
        return create_engine(
            url, pool_size=3, max_overflow=2, pool_pre_ping=True, pool_recycle=300
        )
    return create_engine(url, pool_pre_ping=True)


engine = make_engine(settings().database_url)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def db_session():
    with SessionLocal() as session:
        yield session
