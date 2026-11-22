import pytest

from app.models import tables  # noqa: F401
from app.models.db import Base, factory, make_engine


@pytest.fixture
def database(tmp_path):
    engine = make_engine(f"sqlite:///{(tmp_path / 'test.db').as_posix()}")
    Base.metadata.create_all(engine)
    yield factory(engine)
    engine.dispose()
