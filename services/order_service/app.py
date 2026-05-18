from fastapi import FastAPI
from services.common.database import init_db, close_db
from services.order_service.routes import router


def create_app() -> FastAPI:
    app = FastAPI(title="订单服务", version="1.0.0")

    @app.on_event("startup")
    async def startup():
        await init_db()

    @app.on_event("shutdown")
    async def shutdown():
        await close_db()

    app.include_router(router)
    return app


app = create_app()
