from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.order import Order
from services.common.models.event import TicketType
from services.common.utils.order_no import generate_order_no
from services.common.config import get_settings


class OrderService:
    def __init__(self, session: AsyncSession):
        self.session = session

    async def create_order(
        self, user_id: int, event_id: int,
        ticket_type_id: int, quantity: int,
    ) -> Order:
        """创建订单并扣减数据库库存（MQ 消费者调用）"""
        # 查询票种获取价格和库存
        result = await self.session.execute(
            select(TicketType).where(TicketType.id == ticket_type_id)
        )
        ticket_type = result.scalar_one_or_none()
        if not ticket_type or ticket_type.remaining_stock < quantity:
            raise ValueError("库存不足")

        # 扣减数据库库存
        ticket_type.remaining_stock -= quantity
        await self.session.flush()

        settings = get_settings()
        order = Order(
            order_no=generate_order_no(),
            user_id=user_id,
            event_id=event_id,
            ticket_type_id=ticket_type_id,
            quantity=quantity,
            total_price=float(ticket_type.price) * quantity,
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
        """取消订单并回补库存"""
        order = await self.get_order(order_id)
        if not order:
            raise ValueError("订单不存在")
        if order.status not in (0,):
            raise ValueError("订单状态不允许取消")

        order.status = 2

        # 回补数据库库存
        result = await self.session.execute(
            select(TicketType).where(TicketType.id == order.ticket_type_id)
        )
        ticket_type = result.scalar_one()
        ticket_type.remaining_stock += order.quantity
        await self.session.flush()
        return order

    async def expire_unpaid_orders(self) -> int:
        """将过期未支付的订单自动取消并回补库存"""
        now = datetime.now(timezone.utc)
        result = await self.session.execute(
            select(Order).where(Order.status == 0, Order.expired_at <= now)
        )
        expired_orders = list(result.scalars().all())

        for order in expired_orders:
            order.status = 2
            tt_result = await self.session.execute(
                select(TicketType).where(TicketType.id == order.ticket_type_id)
            )
            ticket_type = tt_result.scalar_one()
            ticket_type.remaining_stock += order.quantity

        await self.session.flush()
        return len(expired_orders)
