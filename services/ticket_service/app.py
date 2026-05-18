from fastapi import FastAPI
from services.common.redis_client import close_redis
from services.common.mq_client import close_mq
from services.ticket_service.routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="抢票服务", version="1.0.0")

    @app.on_event("shutdown")
    async def shutdown():
        await close_redis()
        await close_mq()

    app.include_router(router)
    return app


app = create_app()
