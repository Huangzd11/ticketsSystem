import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from services.common.database import init_db, close_db, get_session_factory
from services.common.redis_client import get_redis, close_redis
from services.order_service.routes import router
from services.order_service.service import OrderService

logger = logging.getLogger(__name__)

EXPIRE_CHECK_INTERVAL_SECONDS = 60


async def _expire_orders_loop():
    """后台定时任务：清理过期未支付订单"""
    while True:
        try:
            await asyncio.sleep(EXPIRE_CHECK_INTERVAL_SECONDS)
            session_factory = get_session_factory()
            redis = await get_redis()
            async with session_factory() as session:
                svc = OrderService(session, redis=redis)
                count = await svc.expire_unpaid_orders()
                if count > 0:
                    await session.commit()
                    logger.info(f"已清理 {count} 个过期订单")
        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"过期订单清理失败: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    task = asyncio.create_task(_expire_orders_loop())
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await close_redis()
    await close_db()


def create_app() -> FastAPI:
    app = FastAPI(title="订单服务", version="1.0.0", lifespan=lifespan)
    app.include_router(router)
    return app


app = create_app()
