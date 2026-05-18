"""订单消费者启动入口 - 连接 RabbitMQ 消费 order_create 队列"""

import asyncio
import logging

import aio_pika

from services.common.config import get_settings
from services.common.database import init_db, close_db
from services.common.models import *  # noqa: F401,F403 确保所有模型注册到 metadata
from services.order_service.consumers import on_order_create

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

QUEUE_NAME = "order_create"


async def main():
    settings = get_settings()

    # 初始化数据库
    await init_db()
    logger.info("数据库初始化完成")

    # 连接 RabbitMQ
    connection = await aio_pika.connect_robust(settings.mq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)

    # 声明队列（持久化）
    queue = await channel.declare_queue(QUEUE_NAME, durable=True)
    logger.info(f"订单消费者已启动，监听队列: {QUEUE_NAME}")

    # 开始消费
    await queue.consume(on_order_create)

    # 保持运行
    try:
        await asyncio.Future()
    finally:
        await connection.close()
        await close_db()


if __name__ == "__main__":
    asyncio.run(main())
