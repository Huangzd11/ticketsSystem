"""通知消费者启动入口 - 连接 RabbitMQ 消费 notify 队列并通过 WebSocket 推送"""

import asyncio
import logging

import aio_pika

from services.common.config import get_settings
from services.notify_service.consumers import on_notification, set_notify_service
from services.notify_service.service import NotifyService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

QUEUE_NAME = "notify"


async def main():
    settings = get_settings()

    # 注入通知服务实例
    notify_service = NotifyService()
    set_notify_service(notify_service)

    # 连接 RabbitMQ
    connection = await aio_pika.connect_robust(settings.mq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)

    # 声明队列（持久化）
    queue = await channel.declare_queue(QUEUE_NAME, durable=True)
    logger.info(f"通知消费者已启动，监听队列: {QUEUE_NAME}")

    # 开始消费
    await queue.consume(on_notification)

    # 保持运行
    try:
        await asyncio.Future()
    finally:
        await connection.close()


if __name__ == "__main__":
    asyncio.run(main())
