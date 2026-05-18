from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.database import get_db
from services.common.redis_client import get_redis
from services.common.schemas.event import (
    EventCreate, EventUpdate, EventResponse,
)
from services.common.middleware.auth import get_current_user_id
from services.event_service.service import EventService

router = APIRouter(prefix="/api/events", tags=["活动"])


@router.post("/", response_model=EventResponse, status_code=201)
async def create_event(
    body: EventCreate,
    _user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    svc = EventService(db)
    event = await svc.create_event(
        title=body.title,
        description=body.description,
        venue=body.venue,
        start_time=body.start_time,
        end_time=body.end_time,
        sale_start_time=body.sale_start_time,
        ticket_types=[t.model_dump() for t in body.ticket_types],
    )
    return event


@router.get("/", response_model=list[EventResponse])
async def list_events(
    status: int | None = None,
    db: AsyncSession = Depends(get_db),
):
    svc = EventService(db)
    return await svc.list_events(status=status)


@router.get("/{event_id}", response_model=EventResponse)
async def get_event(event_id: int, db: AsyncSession = Depends(get_db)):
    svc = EventService(db)
    event = await svc.get_event(event_id)
    if not event:
        raise HTTPException(status_code=404, detail="活动不存在")
    return event


@router.put("/{event_id}", response_model=EventResponse)
async def update_event(
    event_id: int,
    body: EventUpdate,
    _user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    svc = EventService(db)
    try:
        return await svc.update_event(event_id, **body.model_dump(exclude_unset=True))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.post("/{event_id}/preheat", status_code=204)
async def preheat_stock(
    event_id: int,
    _user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    """将活动库存预热到 Redis"""
    redis = await get_redis()
    svc = EventService(db, redis=redis)
    try:
        await svc.preheat_stock(event_id)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
