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
            user_id=1, event_id=10, ticket_type_id=100, quantity=1, max_per_user=2
        )
        assert result["status"] == "queued"
        assert result["message"] == "抢票成功，订单创建中"
        mock_exchange.publish.assert_called_once()

    async def test_grab_ticket_exceeds_limit(self):
        """超出限购数量应返回失败"""
        svc, _, _ = self._make_service(redis_return=-1)
        result = await svc.grab_ticket(
            user_id=1, event_id=10, ticket_type_id=100, quantity=1, max_per_user=2
        )
        assert result["status"] == "failed"
        assert "限购" in result["message"]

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
            user_id=42, event_id=10, ticket_type_id=100, quantity=2, max_per_user=4
        )
        call_args = mock_exchange.publish.call_args
        message = call_args[0][0]
        body = json.loads(message.body)
        assert body["user_id"] == 42
        assert body["event_id"] == 10
        assert body["ticket_type_id"] == 100
        assert body["quantity"] == 2

    async def test_grab_ticket_passes_max_per_user_to_lua(self):
        """evalsha 应接收 max_per_user 参数"""
        svc, mock_redis, _ = self._make_service(redis_return=1)
        await svc.grab_ticket(
            user_id=1, event_id=10, ticket_type_id=100, quantity=1, max_per_user=3
        )
        call_args = mock_redis.evalsha.call_args
        assert call_args[0][-1] == "3"  # max_per_user 作为最后一个参数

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

        mock_redis.script_load.assert_called_once()


class TestCheckGrabStatus:
    """查询抢票状态测试（使用 hash 记录已购数量）"""

    async def test_check_purchased(self):
        mock_redis = AsyncMock()
        mock_redis.hget = AsyncMock(return_value="2")
        svc = TicketService(redis=mock_redis, mq_channel=AsyncMock())
        result = await svc.check_status(user_id=1, event_id=10, ticket_type_id=100)
        assert result["purchased"] is True
        assert result["quantity"] == 2

    async def test_check_not_purchased(self):
        mock_redis = AsyncMock()
        mock_redis.hget = AsyncMock(return_value=None)
        svc = TicketService(redis=mock_redis, mq_channel=AsyncMock())
        result = await svc.check_status(user_id=1, event_id=10, ticket_type_id=100)
        assert result["purchased"] is False
        assert result["quantity"] == 0
