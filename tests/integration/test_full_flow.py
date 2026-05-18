"""集成测试: 完整抢票流程（使用内存 DB + Mock Redis/MQ）"""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.user import User
from services.common.models.event import Event, TicketType
from services.user_service.service import UserService
from services.event_service.service import EventService
from services.order_service.service import OrderService
from services.payment_service.service import PaymentService


class TestFullTicketFlow:
    """端到端抢票流程: 注册 -> 创建活动 -> 抢票 -> 下单 -> 支付"""

    async def test_complete_flow(self, db_session: AsyncSession, mock_redis):
        # 1. 用户注册
        user_svc = UserService(db_session)
        user = await user_svc.register(
            username="concert_fan",
            phone="13800001111",
            password="secure_pass",
            real_name="张三",
        )
        assert user.id is not None

        # 2. 用户登录
        token = await user_svc.login(username="concert_fan", password="secure_pass")
        assert len(token) > 0

        # 3. 创建活动和票种
        event_svc = EventService(db_session, redis=mock_redis)
        event = await event_svc.create_event(
            title="2026 周杰伦巡回演唱会",
            venue="北京国家体育场",
            start_time=datetime.now(timezone.utc) + timedelta(days=60),
            end_time=datetime.now(timezone.utc) + timedelta(days=60, hours=3),
            sale_start_time=datetime.now(timezone.utc) + timedelta(days=30),
            ticket_types=[
                {"name": "VIP", "price": 1280.00, "total_stock": 100, "max_per_user": 2},
                {"name": "普通", "price": 580.00, "total_stock": 500, "max_per_user": 4},
            ],
        )
        assert len(event.ticket_types) == 2

        # 4. 库存预热
        await event_svc.preheat_stock(event.id)
        mock_redis.set.assert_called()

        # 5. 创建订单（模拟抢票成功后 MQ 消费者的行为）
        vip_ticket = event.ticket_types[0]
        order_svc = OrderService(db_session, redis=mock_redis)
        order = await order_svc.create_order(
            user_id=user.id,
            event_id=event.id,
            ticket_type_id=vip_ticket.id,
            quantity=1,
        )
        assert order.status == 0
        assert float(order.total_price) == 1280.00

        # 6. 验证库存已扣减
        await db_session.refresh(vip_ticket)
        assert vip_ticket.remaining_stock == 99

        # 7. 发起支付
        pay_svc = PaymentService(db_session, redis=mock_redis)
        payment = await pay_svc.create_payment(
            order_id=order.id, payment_method="alipay"
        )
        assert payment.status == 0

        # 8. 支付回调成功
        await pay_svc.handle_callback(
            payment_id=payment.id,
            success=True,
            transaction_id="ALI_TX_20260518_001",
        )
        await db_session.refresh(order)
        assert order.status == 1  # 已支付
        await db_session.refresh(payment)
        assert payment.status == 1

    async def test_order_timeout_flow(self, db_session: AsyncSession, mock_redis):
        """测试订单超时取消并回补库存（DB + Redis）"""
        user_svc = UserService(db_session)
        user = await user_svc.register(
            username="timeout_user", phone="13900009999", password="pass123"
        )

        event_svc = EventService(db_session)
        event = await event_svc.create_event(
            title="测试活动",
            venue="场馆",
            start_time=datetime.now(timezone.utc) + timedelta(days=30),
            end_time=datetime.now(timezone.utc) + timedelta(days=30, hours=2),
            sale_start_time=datetime.now(timezone.utc) + timedelta(days=7),
            ticket_types=[
                {"name": "普通", "price": 100.00, "total_stock": 10, "max_per_user": 1},
            ],
        )
        tt = event.ticket_types[0]

        order_svc = OrderService(db_session, redis=mock_redis)
        order = await order_svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        await db_session.refresh(tt)
        assert tt.remaining_stock == 9

        order.expired_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db_session.flush()

        expired_count = await order_svc.expire_unpaid_orders()
        assert expired_count == 1

        await db_session.refresh(tt)
        assert tt.remaining_stock == 10  # DB 库存回补

        # Redis 库存也应该回补
        mock_redis.incrby.assert_called_once()

    async def test_refund_flow(self, db_session: AsyncSession, mock_redis):
        """测试退款并回补库存（DB + Redis）"""
        user_svc = UserService(db_session)
        user = await user_svc.register(
            username="refund_user", phone="13700007777", password="pass123"
        )

        event_svc = EventService(db_session)
        event = await event_svc.create_event(
            title="退款测试活动",
            venue="场馆",
            start_time=datetime.now(timezone.utc) + timedelta(days=30),
            end_time=datetime.now(timezone.utc) + timedelta(days=30, hours=2),
            sale_start_time=datetime.now(timezone.utc) + timedelta(days=7),
            ticket_types=[
                {"name": "普通", "price": 200.00, "total_stock": 50, "max_per_user": 2},
            ],
        )
        tt = event.ticket_types[0]

        order_svc = OrderService(db_session, redis=mock_redis)
        order = await order_svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=2,
        )
        await db_session.refresh(tt)
        assert tt.remaining_stock == 48

        # 支付
        pay_svc = PaymentService(db_session, redis=mock_redis)
        payment = await pay_svc.create_payment(
            order_id=order.id, payment_method="wechat"
        )
        await pay_svc.handle_callback(
            payment_id=payment.id, success=True, transaction_id="WX_REFUND_001"
        )

        # 退款
        result = await pay_svc.refund(order_id=order.id)
        assert result["status"] == "refunded"

        await db_session.refresh(tt)
        assert tt.remaining_stock == 50  # DB 库存完全回补

        await db_session.refresh(order)
        assert order.status == 3  # 已退款

        # Redis 库存也应该回补
        mock_redis.incrby.assert_called_once()
