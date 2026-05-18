import json
from pathlib import Path
from aio_pika import Message

LUA_SCRIPT_PATH = Path(__file__).parent / "lua_scripts" / "grab_ticket.lua"


class TicketService:
    """抢票核心服务 - 纯 Redis + MQ，不直接访问数据库"""

    def __init__(self, redis, mq_channel):
        self.redis = redis
        self.mq_channel = mq_channel
        self._lua_sha: str | None = None

    async def _ensure_lua_script(self) -> str:
        """加载并缓存 Lua 脚本 SHA"""
        if self._lua_sha is None:
            script = LUA_SCRIPT_PATH.read_text()
            self._lua_sha = await self.redis.script_load(script)
        return self._lua_sha

    async def grab_ticket(
        self, user_id: int, event_id: int, ticket_type_id: int, quantity: int
    ) -> dict:
        """执行抢票: Redis 原子扣库存 + MQ 投递订单消息"""
        sha = await self._ensure_lua_script()

        stock_key = f"stock:{event_id}:{ticket_type_id}"
        purchased_key = f"purchased:{event_id}:{ticket_type_id}"

        result = await self.redis.evalsha(
            sha, 2, stock_key, purchased_key, str(user_id), str(quantity)
        )

        if result == -1:
            return {"status": "failed", "message": "您已购买过该票种"}
        if result == 0:
            return {"status": "failed", "message": "库存不足，票已售罄"}

        # 抢票成功，投递创建订单消息
        order_msg = {
            "user_id": user_id,
            "event_id": event_id,
            "ticket_type_id": ticket_type_id,
            "quantity": quantity,
        }
        await self.mq_channel.default_exchange.publish(
            Message(body=json.dumps(order_msg).encode()),
            routing_key="order_create",
        )

        return {"status": "queued", "message": "抢票成功，订单创建中"}

    async def check_status(
        self, user_id: int, event_id: int, ticket_type_id: int
    ) -> dict:
        """查询用户是否已购买某票种"""
        purchased_key = f"purchased:{event_id}:{ticket_type_id}"
        is_purchased = await self.redis.sismember(purchased_key, str(user_id))
        return {"purchased": bool(is_purchased)}
