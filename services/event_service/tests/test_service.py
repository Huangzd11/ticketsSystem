"""活动服务单元测试"""

import pytest
from datetime import datetime, timedelta, timezone
from unittest.mock import AsyncMock

from sqlalchemy.ext.asyncio import AsyncSession

from services.event_service.service import EventService


def _future(days: int = 7) -> datetime:
    return datetime.now(timezone.utc) + timedelta(days=days)


class TestEventCreate:
    async def test_create_event_with_ticket_types(self, db_session: AsyncSession):
        svc = EventService(db_session)
        event = await svc.create_event(
            title="周杰伦演唱会",
            venue="国家体育场",
            start_time=_future(30),
            end_time=_future(30) + timedelta(hours=3),
            sale_start_time=_future(7),
            ticket_types=[
                {"name": "VIP", "price": 1280.00, "total_stock": 100, "max_per_user": 2},
                {"name": "普通", "price": 580.00, "total_stock": 500, "max_per_user": 4},
            ],
        )
        assert event.id is not None
        assert event.title == "周杰伦演唱会"
        assert event.status == 0  # 初始未发布
        assert len(event.ticket_types) == 2
        assert event.ticket_types[0].remaining_stock == 100

    async def test_create_event_without_ticket_types(self, db_session: AsyncSession):
        svc = EventService(db_session)
        event = await svc.create_event(
            title="测试活动",
            venue="测试场馆",
            start_time=_future(30),
            end_time=_future(30) + timedelta(hours=2),
            sale_start_time=_future(7),
        )
        assert event.id is not None
        assert len(event.ticket_types) == 0


class TestEventQuery:
    async def test_get_event_by_id(self, db_session: AsyncSession):
        svc = EventService(db_session)
        created = await svc.create_event(
            title="测试活动",
            venue="测试场馆",
            start_time=_future(30),
            end_time=_future(30) + timedelta(hours=2),
            sale_start_time=_future(7),
        )
        event = await svc.get_event(created.id)
        assert event is not None
        assert event.title == "测试活动"

    async def test_get_event_not_found(self, db_session: AsyncSession):
        svc = EventService(db_session)
        event = await svc.get_event(99999)
        assert event is None

    async def test_list_events(self, db_session: AsyncSession):
        svc = EventService(db_session)
        for i in range(3):
            await svc.create_event(
                title=f"活动{i}",
                venue="场馆",
                start_time=_future(30),
                end_time=_future(30) + timedelta(hours=2),
                sale_start_time=_future(7),
            )
        events = await svc.list_events()
        assert len(events) == 3


class TestEventUpdate:
    async def test_update_event(self, db_session: AsyncSession):
        svc = EventService(db_session)
        event = await svc.create_event(
            title="原标题",
            venue="场馆",
            start_time=_future(30),
            end_time=_future(30) + timedelta(hours=2),
            sale_start_time=_future(7),
        )
        updated = await svc.update_event(event.id, title="新标题")
        assert updated.title == "新标题"

    async def test_publish_event(self, db_session: AsyncSession):
        svc = EventService(db_session)
        event = await svc.create_event(
            title="活动",
            venue="场馆",
            start_time=_future(30),
            end_time=_future(30) + timedelta(hours=2),
            sale_start_time=_future(7),
        )
        updated = await svc.update_event(event.id, status=1)
        assert updated.status == 1


class TestStockPreheat:
    async def test_preheat_stock_to_redis(self, db_session: AsyncSession, mock_redis):
        svc = EventService(db_session, redis=mock_redis)
        event = await svc.create_event(
            title="活动",
            venue="场馆",
            start_time=_future(30),
            end_time=_future(30) + timedelta(hours=2),
            sale_start_time=_future(7),
            ticket_types=[
                {"name": "VIP", "price": 1280, "total_stock": 100, "max_per_user": 2},
            ],
        )
        await svc.preheat_stock(event.id)
        # 应该调用 Redis set 设置库存
        mock_redis.set.assert_called()
