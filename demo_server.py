"""
演示服务器：将所有微服务整合到一个 FastAPI 应用中，
使用 SQLite 内存数据库，无需 Docker 或外部中间件即可查看界面。
"""

from unittest.mock import AsyncMock, PropertyMock, patch
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import create_async_engine, async_sessionmaker, AsyncSession
from typing import AsyncGenerator

import services.common.redis_client as redis_module
import services.common.mq_client as mq_module

# Mock Redis：设置全局 _redis_pool 使 get_redis() 直接返回 mock
_mock_redis = AsyncMock()
_mock_redis.get = AsyncMock(return_value=None)
_mock_redis.set = AsyncMock(return_value=True)
_mock_redis.evalsha = AsyncMock(return_value=1)
_mock_redis.script_load = AsyncMock(return_value="fake_sha")
redis_module._redis_pool = _mock_redis

# Mock MQ：设置全局 _channel 使 get_mq_channel() 直接返回 mock
_mock_channel = AsyncMock()
_mock_channel.is_closed = False
_mock_exchange = AsyncMock()
_mock_channel.declare_exchange = AsyncMock(return_value=_mock_exchange)
mq_module._channel = _mock_channel

from services.common.database import Base, get_db
from services.user_service.routes import router as user_router
from services.event_service.routes import router as event_router
from services.ticket_service.routes import router as ticket_router
from services.order_service.routes import router as order_router
from services.payment_service.routes import router as payment_router

# 使用 SQLite 内存数据库替代 PostgreSQL
_demo_engine = create_async_engine("sqlite+aiosqlite:///:memory:")
_demo_session_factory = async_sessionmaker(_demo_engine, expire_on_commit=False)


async def demo_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with _demo_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


app = FastAPI(
    title="抢票系统 - 演示模式",
    description="整合所有微服务的演示界面（使用 SQLite 内存数据库，Redis/MQ 已 Mock）",
    version="1.0.0",
)

# 通过 FastAPI dependency_overrides 替换数据库依赖
app.dependency_overrides[get_db] = demo_get_db


@app.on_event("startup")
async def startup():
    async with _demo_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


app.include_router(user_router)
app.include_router(event_router)
app.include_router(ticket_router)
app.include_router(order_router)
app.include_router(payment_router)

if __name__ == "__main__":
    import uvicorn
    print("\n" + "=" * 60)
    print("  抢票系统演示服务器")
    print("  Swagger UI: http://localhost:8000/docs")
    print("  ReDoc:      http://localhost:8000/redoc")
    print("=" * 60 + "\n")
    uvicorn.run(app, host="0.0.0.0", port=8000)
