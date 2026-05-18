from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from services.common.middleware.auth import decode_access_token
from services.notify_service.service import NotifyService

notify_service = NotifyService()


def create_app() -> FastAPI:
    app = FastAPI(title="通知服务", version="1.0.0")

    @app.websocket("/ws")
    async def websocket_endpoint(websocket: WebSocket, token: str):
        """WebSocket 连接端点，通过 query param 传递 JWT token"""
        payload = decode_access_token(token)
        user_id = payload.get("user_id")
        if not user_id:
            await websocket.close(code=4001)
            return

        await websocket.accept()
        notify_service.register(user_id, websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            notify_service.unregister(user_id)

    return app


app = create_app()
