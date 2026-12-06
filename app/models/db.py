from contextlib import contextmanager

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass

def make_engine(url: str):
    engine = create_engine(url, connect_args={"check_same_thread": False, "timeout": 30}
                           if url.startswith("sqlite") else {})
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def configure(dbapi_connection, _):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA busy_timeout=30000")
            cursor.close()
    return engine

def factory(engine):
    from app.features.audit import install_audit_hooks
    install_audit_hooks()
    return sessionmaker(bind=engine, expire_on_commit=False)

@contextmanager
def session_scope(sessions):
    with sessions() as session:
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
