"""订单服务单元测试"""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from sqlalchemy.ext.asyncio import AsyncSession

from services.common.models.user import User
from services.common.models.event import Event, TicketType
from services.common.models.order import Order
from services.common.utils.security import hash_password
from services.order_service.service import OrderService


async def _setup_event_data(session: AsyncSession):
    """创建测试用的用户和活动数据"""
    user = User(
        username="buyer", phone="13800000001",
        password_hash=hash_password("pass"), status=1,
    )
    session.add(user)
    await session.flush()

    event = Event(
        title="测试演唱会", venue="体育馆",
        start_time=datetime.now(timezone.utc) + timedelta(days=30),
        end_time=datetime.now(timezone.utc) + timedelta(days=30, hours=3),
        sale_start_time=datetime.now(timezone.utc) + timedelta(days=7),
        status=1,
    )
    session.add(event)
    await session.flush()

    ticket_type = TicketType(
        event_id=event.id, name="VIP", price=1280.00,
        total_stock=100, remaining_stock=100, max_per_user=2,
    )
    session.add(ticket_type)
    await session.flush()

    return user, event, ticket_type


class TestCreateOrder:
    async def test_create_order_success(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        assert order.id is not None
        assert order.order_no is not None
        assert order.user_id == user.id
        assert order.status == 0  # 待支付
        assert float(order.total_price) == 1280.00
        assert order.expired_at > datetime.now(timezone.utc)

    async def test_create_order_reduces_db_stock(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=2,
        )
        await db_session.refresh(tt)
        assert tt.remaining_stock == 98

    async def test_create_order_insufficient_stock(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        tt.remaining_stock = 0
        await db_session.flush()

        svc = OrderService(db_session)
        with pytest.raises(ValueError, match="库存不足"):
            await svc.create_order(
                user_id=user.id, event_id=event.id,
                ticket_type_id=tt.id, quantity=1,
            )


class TestOrderStatus:
    async def test_cancel_order_restores_db_stock(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        await db_session.refresh(tt)
        assert tt.remaining_stock == 99

        await svc.cancel_order(order.id)
        await db_session.refresh(tt)
        assert tt.remaining_stock == 100

        await db_session.refresh(order)
        assert order.status == 2  # 已取消

    async def test_cancel_order_restores_redis_stock(self, db_session: AsyncSession, mock_redis):
        """取消订单时应回补 Redis 库存并移除用户购买记录"""
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session, redis=mock_redis)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        await svc.cancel_order(order.id)

        mock_redis.incrby.assert_called_once_with(
            f"stock:{event.id}:{tt.id}", 1
        )
        mock_redis.hincrby.assert_called_once_with(
            f"purchased:{event.id}:{tt.id}", str(user.id), -1
        )

    async def test_mark_order_paid(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        await svc.mark_paid(order.id)
        await db_session.refresh(order)
        assert order.status == 1  # 已支付

    async def test_get_order(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        fetched = await svc.get_order(order.id)
        assert fetched is not None
        assert fetched.order_no == order.order_no

    async def test_list_user_orders(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        orders = await svc.list_user_orders(user.id)
        assert len(orders) == 1


class TestExpireOrders:
    async def test_expire_unpaid_orders(self, db_session: AsyncSession):
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        order.expired_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db_session.flush()

        expired_count = await svc.expire_unpaid_orders()
        assert expired_count == 1
        await db_session.refresh(order)
        assert order.status == 2
        await db_session.refresh(tt)
        assert tt.remaining_stock == 100

    async def test_expire_unpaid_orders_restores_redis(self, db_session: AsyncSession, mock_redis):
        """过期订单清理时应回补 Redis 库存"""
        user, event, tt = await _setup_event_data(db_session)
        svc = OrderService(db_session, redis=mock_redis)
        order = await svc.create_order(
            user_id=user.id, event_id=event.id,
            ticket_type_id=tt.id, quantity=1,
        )
        order.expired_at = datetime.now(timezone.utc) - timedelta(minutes=1)
        await db_session.flush()

        await svc.expire_unpaid_orders()
        mock_redis.incrby.assert_called_once_with(
            f"stock:{event.id}:{tt.id}", 1
        )
