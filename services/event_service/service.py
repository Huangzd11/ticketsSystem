from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from services.common.models.event import Event, TicketType


class EventService:
    def __init__(self, session: AsyncSession, redis=None):
        self.session = session
        self.redis = redis

    async def create_event(
        self,
        title: str,
        venue: str,
        start_time: datetime,
        end_time: datetime,
        sale_start_time: datetime,
        description: str | None = None,
        ticket_types: list[dict[str, Any]] | None = None,
    ) -> Event:
        """创建活动及票种"""
        event = Event(
            title=title,
            description=description,
            venue=venue,
            start_time=start_time,
            end_time=end_time,
            sale_start_time=sale_start_time,
            status=0,
        )
        self.session.add(event)
        await self.session.flush()

        if ticket_types:
            for tt in ticket_types:
                ticket_type = TicketType(
                    event_id=event.id,
                    name=tt["name"],
                    price=tt["price"],
                    total_stock=tt["total_stock"],
                    remaining_stock=tt["total_stock"],
                    max_per_user=tt.get("max_per_user", 1),
                )
                self.session.add(ticket_type)
            await self.session.flush()

        await self.session.refresh(event, ["ticket_types"])
        return event

    async def get_event(self, event_id: int) -> Event | None:
        """根据 ID 获取活动（含票种信息）"""
        result = await self.session.execute(
            select(Event)
            .options(selectinload(Event.ticket_types))
            .where(Event.id == event_id)
        )
        return result.scalar_one_or_none()

    async def list_events(self, status: int | None = None) -> list[Event]:
        """获取活动列表"""
        query = select(Event).options(selectinload(Event.ticket_types))
        if status is not None:
            query = query.where(Event.status == status)
        result = await self.session.execute(query)
        return list(result.scalars().all())

    async def update_event(self, event_id: int, **kwargs) -> Event:
        """更新活动信息"""
        event = await self.get_event(event_id)
        if not event:
            raise ValueError("活动不存在")

        for key, value in kwargs.items():
            if value is not None and hasattr(event, key):
                setattr(event, key, value)

        await self.session.flush()
        return event

    async def preheat_stock(self, event_id: int) -> None:
        """将库存预热到 Redis"""
        if not self.redis:
            raise RuntimeError("Redis 未配置")

        event = await self.get_event(event_id)
        if not event:
            raise ValueError("活动不存在")

        for tt in event.ticket_types:
            stock_key = f"stock:{event_id}:{tt.id}"
            await self.redis.set(stock_key, tt.remaining_stock)
