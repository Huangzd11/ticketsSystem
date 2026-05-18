"""抢票服务单元测试 - 系统核心"""

import pytest
import json
from unittest.mock import AsyncMock, MagicMock, patch

from services.ticket_service.service import TicketService


class TestGrabTicket:
    """抢票核心逻辑测试"""

    def _make_service(self, redis_return=1):
        mock_redis = AsyncMock()
        mock_redis.evalsha = AsyncMock(return_value=redis_return)
        mock_redis.script_load = AsyncMock(return_value="fake_sha")
        mock_channel = AsyncMock()
        mock_exchange = AsyncMock()
        mock_channel.default_exchange = mock_exchange
        return TicketService(redis=mock_redis, mq_channel=mock_channel), mock_redis, mock_exchange

    async def test_grab_ticket_success(self):
        svc, mock_redis, mock_exchange = self._make_service(redis_return=1)
        result = await svc.grab_ticket(
            user_id=1, event_id=10, ticket_type_id=100, quantity=1
        )
        assert result["status"] == "queued"
        assert result["message"] == "抢票成功，订单创建中"
        # 验证消息已投递到 MQ
        mock_exchange.publish.assert_called_once()

    async def test_grab_ticket_already_purchased(self):
        svc, _, _ = self._make_service(redis_return=-1)
        result = await svc.grab_ticket(
            user_id=1, event_id=10, ticket_type_id=100, quantity=1
        )
        assert result["status"] == "failed"
        assert "已购买" in result["message"]

    async def test_grab_ticket_no_stock(self):
        svc, _, _ = self._make_service(redis_return=0)
        result = await svc.grab_ticket(
            user_id=1, event_id=10, ticket_type_id=100, quantity=1
        )
        assert result["status"] == "failed"
        assert "库存不足" in result["message"]

    async def test_grab_ticket_sends_correct_mq_message(self):
        svc, _, mock_exchange = self._make_service(redis_return=1)
        await svc.grab_ticket(
            user_id=42, event_id=10, ticket_type_id=100, quantity=2
        )
        call_args = mock_exchange.publish.call_args
        message = call_args[0][0]  # 第一个位置参数
        body = json.loads(message.body)
        assert body["user_id"] == 42
        assert body["event_id"] == 10
        assert body["ticket_type_id"] == 100
        assert body["quantity"] == 2

    async def test_grab_ticket_lua_script_loaded_once(self):
        """Lua 脚本应只加载一次（缓存 SHA）"""
        mock_redis = AsyncMock()
        mock_redis.evalsha = AsyncMock(return_value=1)
        mock_redis.script_load = AsyncMock(return_value="sha123")
        mock_channel = AsyncMock()
        mock_channel.default_exchange = AsyncMock()

        svc = TicketService(redis=mock_redis, mq_channel=mock_channel)
        await svc.grab_ticket(user_id=1, event_id=1, ticket_type_id=1, quantity=1)
        await svc.grab_ticket(user_id=2, event_id=1, ticket_type_id=1, quantity=1)

        # script_load 只调用一次
        mock_redis.script_load.assert_called_once()


class TestCheckGrabStatus:
    """查询抢票状态测试"""

    async def test_check_purchased(self):
        mock_redis = AsyncMock()
        mock_redis.sismember = AsyncMock(return_value=True)
        svc = TicketService(redis=mock_redis, mq_channel=AsyncMock())
        result = await svc.check_status(user_id=1, event_id=10, ticket_type_id=100)
        assert result["purchased"] is True

    async def test_check_not_purchased(self):
        mock_redis = AsyncMock()
        mock_redis.sismember = AsyncMock(return_value=False)
        svc = TicketService(redis=mock_redis, mq_channel=AsyncMock())
        result = await svc.check_status(user_id=1, event_id=10, ticket_type_id=100)
        assert result["purchased"] is False
