from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from services.common.database import get_db
from services.common.redis_client import get_redis
from services.common.schemas.order import PaymentRequest, PaymentResponse
from services.common.middleware.auth import get_current_user_id
from services.payment_service.service import PaymentService

router = APIRouter(prefix="/api/payments", tags=["支付"])


@router.post("/", response_model=PaymentResponse, status_code=201)
async def create_payment(
    body: PaymentRequest,
    _user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    svc = PaymentService(db)
    try:
        return await svc.create_payment(
            order_id=body.order_id,
            payment_method=body.payment_method,
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/callback/{payment_id}")
async def payment_callback(
    payment_id: int,
    success: bool,
    transaction_id: str,
    db: AsyncSession = Depends(get_db),
):
    """支付网关回调（实际生产中需签名验证）"""
    svc = PaymentService(db)
    try:
        await svc.handle_callback(
            payment_id=payment_id,
            success=success,
            transaction_id=transaction_id,
        )
        return {"status": "ok"}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/{order_id}/refund")
async def refund(
    order_id: int,
    _user_id: Annotated[int, Depends(get_current_user_id)],
    db: AsyncSession = Depends(get_db),
):
    redis = await get_redis()
    svc = PaymentService(db, redis=redis)
    try:
        return await svc.refund(order_id=order_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
