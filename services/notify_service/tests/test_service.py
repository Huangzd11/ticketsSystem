"""通知服务单元测试"""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock

from services.notify_service.service import NotifyService


class TestNotifyService:
    def _make_service(self):
        return NotifyService()

    async def test_register_and_notify_user(self):
        svc = self._make_service()
        mock_ws = AsyncMock()

        svc.register(user_id=1, websocket=mock_ws)
        await svc.notify_user(user_id=1, message={"type": "ticket_result", "status": "success"})

        mock_ws.send_json.assert_called_once_with(
            {"type": "ticket_result", "status": "success"}
        )

    async def test_notify_unregistered_user_no_error(self):
        """通知未连接用户不应抛出异常"""
        svc = self._make_service()
        await svc.notify_user(user_id=999, message={"type": "test"})

    async def test_unregister_user(self):
        svc = self._make_service()
        mock_ws = AsyncMock()
        svc.register(user_id=1, websocket=mock_ws)
        svc.unregister(user_id=1)

        await svc.notify_user(user_id=1, message={"type": "test"})
        mock_ws.send_json.assert_not_called()

    async def test_multiple_users(self):
        svc = self._make_service()
        ws1 = AsyncMock()
        ws2 = AsyncMock()

        svc.register(user_id=1, websocket=ws1)
        svc.register(user_id=2, websocket=ws2)

        await svc.notify_user(user_id=1, message={"to": "user1"})
        await svc.notify_user(user_id=2, message={"to": "user2"})

        ws1.send_json.assert_called_once_with({"to": "user1"})
        ws2.send_json.assert_called_once_with({"to": "user2"})

    async def test_broadcast(self):
        svc = self._make_service()
        ws1, ws2 = AsyncMock(), AsyncMock()
        svc.register(user_id=1, websocket=ws1)
        svc.register(user_id=2, websocket=ws2)

        await svc.broadcast({"type": "announcement", "text": "活动即将开始"})

        ws1.send_json.assert_called_once()
        ws2.send_json.assert_called_once()
