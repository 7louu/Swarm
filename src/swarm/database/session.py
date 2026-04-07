from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from swarm.database.config import get_config

config = get_config()

engine = create_async_engine(
    config.database_url,
    echo=config.echo_sql,
    pool_size=config.pool_size,
    max_overflow=config.max_overflow,
)

session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_session():
    async with session_factory() as session:
        yield session
