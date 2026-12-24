
from collections.abc import AsyncGenerator

from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


# Common base class for all database models.
class Base(DeclarativeBase):
    pass


# Create asynchronous PostgreSQL engine.
engine = create_async_engine(
    settings.database_url,
    echo=False,
    pool_pre_ping=True,
)


# Session factory.
# Each request can get its own database session.
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


# FastAPI database dependency.
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def create_db_tables():
    """
    Create database tables from registered SQLAlchemy models.
    """

    # Import models to register them with Base.metadata.
    import app.models

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    print(
    f"Database tables initialized: "
    f"{list(Base.metadata.tables.keys())}"
    )


async def test_db():
    """
    Tests PostgreSQL connectivity without creating tables.
    """
    async with engine.connect() as connection:
        result = await connection.execute(
            text("SELECT version(), current_database(), current_user")
        )

        return result.fetchone()

# Close database connections during application shutdown.
async def close_database() -> None:
    await engine.dispose()
