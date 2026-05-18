from pydantic import BaseModel, Field
from datetime import datetime


class GrabTicketRequest(BaseModel):
    event_id: int
    ticket_type_id: int
    quantity: int = Field(default=1, gt=0)


class OrderResponse(BaseModel):
    id: int
    order_no: str
    user_id: int
    event_id: int
    ticket_type_id: int
    quantity: int
    total_price: float
    status: int
    expired_at: datetime
    created_at: datetime

    model_config = {"from_attributes": True}


class PaymentRequest(BaseModel):
    order_id: int
    payment_method: str = Field(..., pattern=r"^(alipay|wechat|card)$")


class PaymentResponse(BaseModel):
    id: int
    order_id: int
    amount: float
    payment_method: str
    transaction_id: str | None = None
    status: int

    model_config = {"from_attributes": True}
