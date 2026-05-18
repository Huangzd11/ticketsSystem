from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.order import Order, Payment
from services.common.models.event import TicketType


class PaymentService:
    def __init__(self, session: AsyncSession, redis=None):
        self.session = session
        self.redis = redis

    async def create_payment(self, order_id: int, payment_method: str) -> Payment:
        """发起支付"""
        result = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise ValueError("订单不存在")
        if order.status != 0:
            raise ValueError("订单状态不允许支付")

        payment = Payment(
            order_id=order.id,
            amount=order.total_price,
            payment_method=payment_method,
            status=0,
        )
        self.session.add(payment)
        await self.session.flush()
        return payment

    async def handle_callback(
        self, payment_id: int, success: bool, transaction_id: str
    ) -> Payment:
        """处理支付回调"""
        result = await self.session.execute(
            select(Payment).where(Payment.id == payment_id)
        )
        payment = result.scalar_one_or_none()
        if not payment:
            raise ValueError("支付记录不存在")

        payment.transaction_id = transaction_id
        payment.status = 1 if success else 2

        if success:
            # 同步更新订单状态
            order_result = await self.session.execute(
                select(Order).where(Order.id == payment.order_id)
            )
            order = order_result.scalar_one()
            order.status = 1

        await self.session.flush()
        return payment

    async def refund(self, order_id: int) -> dict:
        """退款并回补库存（DB + Redis）"""
        result = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise ValueError("订单不存在")
        if order.status != 1:
            raise ValueError("只有已支付的订单可以退款")

        order.status = 3

        # 原子回补数据库库存
        await self.session.execute(
            update(TicketType)
            .where(TicketType.id == order.ticket_type_id)
            .values(remaining_stock=TicketType.remaining_stock + order.quantity)
        )

        # 回补 Redis 库存
        if self.redis is not None:
            stock_key = f"stock:{order.event_id}:{order.ticket_type_id}"
            purchased_key = f"purchased:{order.event_id}:{order.ticket_type_id}"
            await self.redis.incrby(stock_key, order.quantity)
            new_count = await self.redis.hincrby(purchased_key, str(order.user_id), -order.quantity)
            if new_count <= 0:
                await self.redis.hdel(purchased_key, str(order.user_id))

        await self.session.flush()
        return {"status": "refunded", "order_id": order_id}
