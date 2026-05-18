from typing import Annotated
from fastapi import APIRouter, Depends

from services.common.redis_client import get_redis
from services.common.mq_client import get_mq_channel
from services.common.schemas.order import GrabTicketRequest
from services.common.middleware.auth import get_current_user_id
from services.ticket_service.service import TicketService

router = APIRouter(prefix="/api/tickets", tags=["抢票"])


async def get_ticket_service() -> TicketService:
    redis = await get_redis()
    channel = await get_mq_channel()
    return TicketService(redis=redis, mq_channel=channel)


@router.post("/grab")
async def grab_ticket(
    body: GrabTicketRequest,
    user_id: Annotated[int, Depends(get_current_user_id)],
    svc: TicketService = Depends(get_ticket_service),
):
    return await svc.grab_ticket(
        user_id=user_id,
        event_id=body.event_id,
        ticket_type_id=body.ticket_type_id,
        quantity=body.quantity,
    )


@router.get("/status/{event_id}/{ticket_type_id}")
async def check_status(
    event_id: int,
    ticket_type_id: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
    svc: TicketService = Depends(get_ticket_service),
):
    return await svc.check_status(
        user_id=user_id,
        event_id=event_id,
        ticket_type_id=ticket_type_id,
    )
