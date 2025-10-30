from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from typing import AsyncGenerator
from app.core.config import settings
import re

class Base(DeclarativeBase):
    """Base class for all database models"""
    pass

def get_async_database_url() -> str:
    """Convert DATABASE_URL to async version"""
    if settings.DATABASE_URL.startswith('mysql'):
        # Replace mysql+pymysql:// with mysql+aiomysql://
        return re.sub(r'^mysql(\+pymysql)?:', 'mysql+aiomysql:', settings.DATABASE_URL)
    elif settings.DATABASE_URL.startswith('sqlite'):
        # Replace sqlite:// with sqlite+aiosqlite://
        return re.sub(r'^sqlite:', 'sqlite+aiosqlite:', settings.DATABASE_URL)
    return settings.DATABASE_URL

# Create async engine
engine = create_async_engine(
    get_async_database_url(),
    pool_pre_ping=True,
    echo=False,
    pool_size=20,
    max_overflow=0
)

# Create async session factory
AsyncSessionLocal = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False
)

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for getting async database session"""
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()