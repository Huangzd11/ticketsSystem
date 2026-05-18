from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.order import Order, Payment
from services.common.models.event import TicketType


class PaymentService:
    def __init__(self, session: AsyncSession):
        self.session = session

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
        """退款"""
        result = await self.session.execute(
            select(Order).where(Order.id == order_id)
        )
        order = result.scalar_one_or_none()
        if not order:
            raise ValueError("订单不存在")
        if order.status != 1:
            raise ValueError("只有已支付的订单可以退款")

        order.status = 3

        # 回补库存
        tt_result = await self.session.execute(
            select(TicketType).where(TicketType.id == order.ticket_type_id)
        )
        ticket_type = tt_result.scalar_one()
        ticket_type.remaining_stock += order.quantity

        await self.session.flush()
        return {"status": "refunded", "order_id": order_id}
