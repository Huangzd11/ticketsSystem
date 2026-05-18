from pydantic import BaseModel, Field
from datetime import datetime


class TicketTypeCreate(BaseModel):
    name: str = Field(..., max_length=100)
    price: float = Field(..., gt=0)
    total_stock: int = Field(..., gt=0)
    max_per_user: int = Field(default=1, gt=0)


class TicketTypeResponse(BaseModel):
    id: int
    event_id: int
    name: str
    price: float
    total_stock: int
    remaining_stock: int
    max_per_user: int

    model_config = {"from_attributes": True}


class EventCreate(BaseModel):
    title: str = Field(..., max_length=200)
    description: str | None = None
    venue: str = Field(..., max_length=200)
    start_time: datetime
    end_time: datetime
    sale_start_time: datetime
    ticket_types: list[TicketTypeCreate] = Field(default_factory=list)


class EventUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    venue: str | None = None
    start_time: datetime | None = None
    end_time: datetime | None = None
    sale_start_time: datetime | None = None
    status: int | None = None


class EventResponse(BaseModel):
    id: int
    title: str
    description: str | None = None
    venue: str
    start_time: datetime
    end_time: datetime
    sale_start_time: datetime
    status: int
    ticket_types: list[TicketTypeResponse] = []

    model_config = {"from_attributes": True}
