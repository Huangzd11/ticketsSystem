from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.database import get_db
from services.common.redis_client import get_redis
from services.common.schemas.order import OrderResponse
from services.common.middleware.auth import get_current_user_id
from services.order_service.service import OrderService

router = APIRouter(prefix="/api/orders", tags=["订单"])


@router.get("/", response_model=list[OrderResponse])
async def list_orders(
    user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    svc = OrderService(db)
    return await svc.list_user_orders(user_id)


@router.get("/{order_id}", response_model=OrderResponse)
async def get_order(
    order_id: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    svc = OrderService(db)
    order = await svc.get_order(order_id)
    if not order or order.user_id != user_id:
        raise HTTPException(status_code=404, detail="订单不存在")
    return order


@router.post("/{order_id}/cancel", response_model=OrderResponse)
async def cancel_order(
    order_id: int,
    user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    redis = await get_redis()
    svc = OrderService(db, redis=redis)
    order = await svc.get_order(order_id)
    if not order or order.user_id != user_id:
        raise HTTPException(status_code=404, detail="订单不存在")
    try:
        return await svc.cancel_order(order_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
