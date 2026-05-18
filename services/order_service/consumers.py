"""订单服务 MQ 消费者 - 消费抢票成功的消息并创建订单"""

import json
import logging
from aio_pika import IncomingMessage
from services.common.database import get_session_factory
from services.order_service.service import OrderService

logger = logging.getLogger(__name__)

MAX_RETRY_COUNT = 3


async def on_order_create(message: IncomingMessage) -> None:
    """处理创建订单消息，失败时 nack 并重入队列"""
    try:
        body = json.loads(message.body)
        session_factory = get_session_factory()
        async with session_factory() as session:
            svc = OrderService(session)
            order = await svc.create_order(
                user_id=body["user_id"],
                event_id=body["event_id"],
                ticket_type_id=body["ticket_type_id"],
                quantity=body["quantity"],
            )
            await session.commit()
            logger.info(f"订单创建成功: {order.order_no}")
        await message.ack()
    except Exception as e:
        logger.error(f"订单创建失败: {e}")
        retry_count = message.headers.get("x-retry-count", 0) if message.headers else 0
        if retry_count < MAX_RETRY_COUNT:
            await message.nack(requeue=True)
        else:
            logger.error(f"订单创建超过最大重试次数，消息丢弃: {message.body}")
            await message.reject(requeue=False)
