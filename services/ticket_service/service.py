import json
from pathlib import Path
import aio_pika
from aio_pika import Message

LUA_SCRIPT_PATH = Path(__file__).parent / "lua_scripts" / "grab_ticket.lua"


class TicketService:
    """抢票核心服务 - 纯 Redis + MQ，不直接访问数据库"""

    def __init__(self, redis, mq_channel):
        self.redis = redis
        self.mq_channel = mq_channel
        self._lua_sha: str | None = None
        self._queue_declared: bool = False

    async def _ensure_lua_script(self) -> str:
        """加载并缓存 Lua 脚本 SHA"""
        if self._lua_sha is None:
            script = LUA_SCRIPT_PATH.read_text()
            self._lua_sha = await self.redis.script_load(script)
        return self._lua_sha

    async def grab_ticket(
        self, user_id: int, event_id: int, ticket_type_id: int,
        quantity: int, max_per_user: int = 1,
    ) -> dict:
        """执行抢票: Redis 原子扣库存 + MQ 投递订单消息"""
        sha = await self._ensure_lua_script()

        stock_key = f"stock:{event_id}:{ticket_type_id}"
        purchased_key = f"purchased:{event_id}:{ticket_type_id}"

        result = await self.redis.evalsha(
            sha, 2, stock_key, purchased_key,
            str(user_id), str(quantity), str(max_per_user),
        )

        if result == -1:
            return {"status": "failed", "message": "超出每人限购数量"}
        if result == 0:
            return {"status": "failed", "message": "库存不足，票已售罄"}

        # 确保队列存在（首次发布时声明）
        if not self._queue_declared:
            await self.mq_channel.declare_queue("order_create", durable=True)
            self._queue_declared = True

        # 抢票成功，投递创建订单消息
        order_msg = {
            "user_id": user_id,
            "event_id": event_id,
            "ticket_type_id": ticket_type_id,
            "quantity": quantity,
        }
        await self.mq_channel.default_exchange.publish(
            Message(
                body=json.dumps(order_msg).encode(),
                delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
            ),
            routing_key="order_create",
        )

        return {"status": "queued", "message": "抢票成功，订单创建中"}

    async def check_status(
        self, user_id: int, event_id: int, ticket_type_id: int
    ) -> dict:
        """查询用户对某票种的购买数量"""
        purchased_key = f"purchased:{event_id}:{ticket_type_id}"
        bought = await self.redis.hget(purchased_key, str(user_id))
        bought_count = int(bought) if bought else 0
        return {"purchased": bought_count > 0, "quantity": bought_count}
