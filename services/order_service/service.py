from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.order import Order
from services.common.models.event import TicketType
from services.common.utils.order_no import generate_order_no
from services.common.config import get_settings


class OrderService:
    def __init__(self, session: AsyncSession, redis=None):
        self.session = session
        self.redis = redis

    async def create_order(
        self, user_id: int, event_id: int,
        ticket_type_id: int, quantity: int,
    ) -> Order:
        """创建订单并扣减数据库库存（MQ 消费者调用）"""
        # 原子扣减库存：只有 remaining_stock >= quantity 时才生效
        stmt = (
            update(TicketType)
            .where(TicketType.id == ticket_type_id, TicketType.remaining_stock >= quantity)
            .values(remaining_stock=TicketType.remaining_stock - quantity)
            .returning(TicketType.price)
        )
        result = await self.session.execute(stmt)
        row = result.first()
        if row is None:
            raise ValueError("库存不足")
        price = row[0]

        settings = get_settings()
        order = Order(
            order_no=generate_order_no(),
            user_id=user_id,
            event_id=event_id,
            ticket_type_id=ticket_type_id,
            quantity=quantity,
            total_price=float(price) * quantity,
            status=0,
            expired_at=datetime.now(timezone.utc)
            + timedelta(minutes=settings.payment_timeout_minutes),
        )
        self.session.add(order)
        await self.session.flush()
        return order

    async def get_order(self, order_id: int) -> Order | None:
        result = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        return result.scalar_one_or_none()

    async def get_order_by_no(self, order_no: str) -> Order | None:
        result = await self.session.execute(
            select(Order).where(Order.order_no == order_no)
        )
        return result.scalar_one_or_none()

    async def list_user_orders(self, user_id: int) -> list[Order]:
        result = await self.session.execute(
            select(Order).where(Order.user_id == user_id).order_by(Order.id.desc())
        )
        return list(result.scalars().all())

    async def mark_paid(self, order_id: int) -> Order:
        """标记订单已支付"""
        order = await self.get_order(order_id)
        if not order:
            raise ValueError("订单不存在")
        if order.status != 0:
            raise ValueError("订单状态不允许支付")
        order.status = 1
        await self.session.flush()
        return order

    async def cancel_order(self, order_id: int) -> Order:
        """取消订单并回补库存（DB + Redis）"""
        order = await self.get_order(order_id)
        if not order:
            raise ValueError("订单不存在")
        if order.status not in (0,):
            raise ValueError("订单状态不允许取消")

        order.status = 2

        # 原子回补数据库库存
        await self.session.execute(
            update(TicketType)
            .where(TicketType.id == order.ticket_type_id)
            .values(remaining_stock=TicketType.remaining_stock + order.quantity)
        )
        await self.session.flush()

        await self._restore_redis_stock(order)
        return order

    async def _restore_redis_stock(self, order: Order) -> None:
        """回补 Redis 库存并减少用户购买记录"""
        if self.redis is None:
            return
        stock_key = f"stock:{order.event_id}:{order.ticket_type_id}"
        purchased_key = f"purchased:{order.event_id}:{order.ticket_type_id}"
        await self.redis.incrby(stock_key, order.quantity)
        new_count = await self.redis.hincrby(purchased_key, str(order.user_id), -order.quantity)
        if new_count <= 0:
            await self.redis.hdel(purchased_key, str(order.user_id))

    async def expire_unpaid_orders(self) -> int:
        """将过期未支付的订单自动取消并回补库存（DB + Redis）"""
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(Order).where(Order.status == 0, Order.expired_at <= now)
        )
        expired_orders = list(result.scalars().all())

        for order in expired_orders:
            order.status = 2
            await self.session.execute(
                update(TicketType)
                .where(TicketType.id == order.ticket_type_id)
                .values(remaining_stock=TicketType.remaining_stock + order.quantity)
            )
            await self._restore_redis_stock(order)

        await self.session.flush()
        return len(expired_orders)
