from alembic import context

from app.core.config import get_settings
from app.models import tables  # noqa: F401
from app.models.db import Base, make_engine

config = context.config
url = get_settings().database_url
target_metadata = Base.metadata
if context.is_offline_mode():
    context.configure(url=url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()
else:
    with make_engine(url).connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()
