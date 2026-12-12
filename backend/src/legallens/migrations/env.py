from alembic import context
from sqlalchemy import create_engine

# Each module that defines tables is imported by name, so the shared base sees all of them.
import legallens.ask.database
import legallens.core.database
import legallens.db  # noqa: F401  (Contracts, Contract conversations, Law conversations)
from legallens.core.database import Base

config = context.config
target_metadata = Base.metadata


def run_migrations_online() -> None:
    engine = create_engine(config.get_main_option("sqlalchemy.url"))
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()
    engine.dispose()


run_migrations_online()
