import logging
from typing import Any

logger = logging.getLogger(__name__)


class NotifyService:
    """WebSocket 通知服务 - 维护用户连接并推送消息"""

    def __init__(self):
        # user_id -> websocket 连接映射
        self._connections: dict[int, Any] = {}

    def register(self, user_id: int, websocket) -> None:
        """注册用户 WebSocket 连接"""
        self._connections[user_id] = websocket

    def unregister(self, user_id: int) -> None:
        """注销用户连接"""
        self._connections.pop(user_id, None)

    async def notify_user(self, user_id: int, message: dict) -> None:
        """向指定用户推送消息"""
        ws = self._connections.get(user_id)
        if ws is None:
            return
        try:
            await ws.send_json(message)
        except Exception:
            logger.warning(f"推送消息给用户 {user_id} 失败，移除连接")
            self.unregister(user_id)

    async def broadcast(self, message: dict) -> None:
        """广播消息给所有在线用户"""
        disconnected = []
        for user_id, ws in self._connections.items():
            try:
                await ws.send_json(message)
            except Exception:
                disconnected.append(user_id)
        for uid in disconnected:
            self.unregister(uid)
