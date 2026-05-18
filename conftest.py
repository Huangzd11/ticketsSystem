"""全局 pytest 配置和共享 fixtures"""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    async_sessionmaker,
    AsyncSession,
)

from services.common.database import Base


@pytest.fixture(scope="session")
def event_loop():
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture
async def db_session():
    """使用 SQLite 内存数据库的测试会话"""
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest.fixture
def mock_redis():
    """模拟 Redis 客户端"""
    rd = AsyncMock()
    rd.get = AsyncMock(return_value=None)
    rd.set = AsyncMock(return_value=True)
    rd.delete = AsyncMock(return_value=1)
    rd.incrby = AsyncMock(return_value=1)
    rd.hget = AsyncMock(return_value=None)
    rd.hincrby = AsyncMock(return_value=0)
    rd.hdel = AsyncMock(return_value=1)
    rd.evalsha = AsyncMock(return_value=1)
    rd.script_load = AsyncMock(return_value="faksha")
    return rd


@pytest.fixture
def mock_mq_channel():
    """模拟 RabbitMQ 通道"""
    channel = AsyncMock()
    exchange = AsyncMock()
    channel.declare_exchange = AsyncMock(return_value=exchange)
    channel.declare_queue = AsyncMock()
    return channel
