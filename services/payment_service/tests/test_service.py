"""支付服务单元测试"""

import pytest
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.user import User
from services.common.models.event import Event, TicketType
from services.common.models.order import Order
from services.common.utils.security import hash_password
from services.common.utils.order_no import generate_order_no
from services.payment_service.service import PaymentService


async def _setup_order(session: AsyncSession) -> Order:
    """创建测试用的完整订单链路"""
    user = User(
        username="payer", phone="13900000001",
        password_hash=hash_password("pass"), status=1,
    )
    session.add(user)
    await session.flush()

    event = Event(
        title="演唱会", venue="场馆",
        start_time=datetime.now(timezone.utc) + timedelta(days=30),
        end_time=datetime.now(timezone.utc) + timedelta(days=30, hours=3),
        sale_start_time=datetime.now(timezone.utc) + timedelta(days=7),
        status=1,
    )
    session.add(event)
    await session.flush()

    tt = TicketType(
        event_id=event.id, name="普通", price=580.00,
        total_stock=100, remaining_stock=99, max_per_user=2,
    )
    session.add(tt)
    await session.flush()

    order = Order(
        order_no=generate_order_no(),
        user_id=user.id, event_id=event.id,
        ticket_type_id=tt.id, quantity=1, total_price=580.00,
        status=0,
        expired_at=datetime.now(timezone.utc) + timedelta(minutes=15),
    )
    session.add(order)
    await session.flush()
    return order


class TestPaymentCreate:
    async def test_create_payment_success(self, db_session: AsyncSession):
        order = await _setup_order(db_session)
        svc = PaymentService(db_session)
        payment = await svc.create_payment(
            order_id=order.id, payment_method="alipay"
        )
        assert payment.id is not None
        assert payment.order_id == order.id
        assert float(payment.amount) == 580.00
        assert payment.status == 0  # 处理中

    async def test_create_payment_order_not_found(self, db_session: AsyncSession):
        svc = PaymentService(db_session)
        with pytest.raises(ValueError, match="订单不存在"):
            await svc.create_payment(order_id=99999, payment_method="alipay")

    async def test_create_payment_order_already_paid(self, db_session: AsyncSession):
        order = await _setup_order(db_session)
        order.status = 1  # 已支付
        await db_session.flush()

        svc = PaymentService(db_session)
        with pytest.raises(ValueError, match="订单状态不允许支付"):
            await svc.create_payment(order_id=order.id, payment_method="alipay")


class TestPaymentCallback:
    async def test_payment_success_callback(self, db_session: AsyncSession):
        order = await _setup_order(db_session)
        svc = PaymentService(db_session)
        payment = await svc.create_payment(
            order_id=order.id, payment_method="wechat"
        )
        updated = await svc.handle_callback(
            payment_id=payment.id, success=True,
            transaction_id="TX123456",
        )
        assert updated.status == 1  # 成功
        assert updated.transaction_id == "TX123456"
        # 订单也应变为已支付
        await db_session.refresh(order)
        assert order.status == 1

    async def test_payment_failed_callback(self, db_session: AsyncSession):
        order = await _setup_order(db_session)
        svc = PaymentService(db_session)
        payment = await svc.create_payment(
            order_id=order.id, payment_method="card"
        )
        updated = await svc.handle_callback(
            payment_id=payment.id, success=False,
            transaction_id="TX_FAIL",
        )
        assert updated.status == 2  # 失败
        # 订单状态不变
        await db_session.refresh(order)
        assert order.status == 0


class TestRefund:
    async def test_refund_success(self, db_session: AsyncSession):
        order = await _setup_order(db_session)
        svc = PaymentService(db_session)
        payment = await svc.create_payment(
            order_id=order.id, payment_method="alipay"
        )
        await svc.handle_callback(
            payment_id=payment.id, success=True, transaction_id="TX789"
        )
        refund_result = await svc.refund(order_id=order.id)
        assert refund_result["status"] == "refunded"

        await db_session.refresh(order)
        assert order.status == 3  # 已退款

    async def test_refund_restores_redis_stock(self, db_session: AsyncSession, mock_redis):
        """退款时应回补 Redis 库存"""
        order = await _setup_order(db_session)
        svc = PaymentService(db_session, redis=mock_redis)
        payment = await svc.create_payment(
            order_id=order.id, payment_method="alipay"
        )
        await svc.handle_callback(
            payment_id=payment.id, success=True, transaction_id="TX_REDIS"
        )
        await svc.refund(order_id=order.id)

        mock_redis.incrby.assert_called_once_with(
            f"stock:{order.event_id}:{order.ticket_type_id}", order.quantity
        )
        mock_redis.hincrby.assert_called_once()

    async def test_refund_unpaid_order(self, db_session: AsyncSession):
        order = await _setup_order(db_session)
        svc = PaymentService(db_session)
        with pytest.raises(ValueError, match="只有已支付的订单可以退款"):
            await svc.refund(order_id=order.id)
