import aio_pika
from aio_pika import RobustConnection, RobustChannel
from services.common.config import get_settings

_connection: RobustConnection | None = None
_channel: RobustChannel | None = None


async def get_mq_connection() -> RobustConnection:
    """获取 RabbitMQ 连接"""
    global _connection
    if _connection is None or _connection.is_closed:
        settings = get_settings()
        _connection = await aio_pika.connect_robust(settings.mq_url)
    return _connection


async def get_mq_channel() -> RobustChannel:
    """获取 RabbitMQ 通道"""
    global _channel
    if _channel is None or _channel.is_closed:
        conn = await get_mq_connection()
        _channel = await conn.channel()
    return _channel


async def close_mq() -> None:
    """关闭 RabbitMQ 连接"""
    global _connection, _channel
    if _channel is not None and not _channel.is_closed:
        await _channel.close()
        _channel = None
    if _connection is not None and not _connection.is_closed:
        await _connection.close()
        _connection = None
