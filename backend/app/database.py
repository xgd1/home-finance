"""异步数据库引擎与 session。

启动时调用 init_db() 创建所有表（dev 模式，省去 alembic）。
"""
from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .config import get_settings
from .models import Base  # noqa: F401  确保模型被导入


_settings = get_settings()

engine: AsyncEngine = create_async_engine(
    _settings.database_url,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


async def init_db() -> None:
    """创建所有表 + 写入默认分类。"""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    # 默认分类
    from .models import Category
    from .models.catalog import DEFAULT_CATEGORIES
    from sqlalchemy import select

    async with AsyncSessionLocal() as session:
        existing = await session.scalar(select(Category).limit(1))
        if existing is None:
            for kind, names in DEFAULT_CATEGORIES.items():
                for name in names:
                    session.add(Category(name=name, kind=kind))
            await session.commit()


async def get_session() -> AsyncIterator[AsyncSession]:
    async with AsyncSessionLocal() as session:
        yield session