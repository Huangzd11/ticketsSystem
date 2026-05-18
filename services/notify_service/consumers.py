"""通知服务 MQ 消费者 - 消费通知消息并通过 WebSocket 推送"""

import json
import logging
from aio_pika import IncomingMessage

logger = logging.getLogger(__name__)

# 全局通知服务实例（由 app 启动时注入）
_notify_service = None


def set_notify_service(svc):
    global _notify_service
    _notify_service = svc


async def on_notification(message: IncomingMessage) -> None:
    """处理通知消息，失败时 nack 并重入队列"""
    try:
        body = json.loads(message.body)
        user_id = body.get("user_id")
        if user_id and _notify_service:
            await _notify_service.notify_user(user_id, body)
            logger.info(f"通知推送成功: user_id={user_id}")
        await message.ack()
    except Exception as e:
        logger.error(f"通知推送失败: {e}")
        await message.nack(requeue=True)
