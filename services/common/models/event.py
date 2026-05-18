from datetime import datetime

from sqlalchemy import (
    String, Integer, DateTime, Numeric, Text, ForeignKey, func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from services.common.database import Base


class Event(Base):
    __tablename__ = "events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    venue: Mapped[str] = mapped_column(String(200), nullable=False)
    start_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_time: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    sale_start_time: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, comment="开售时间"
    )
    status: Mapped[int] = mapped_column(
        Integer, default=0, comment="0=未发布 1=已发布 2=已结束"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    ticket_types: Mapped[list["TicketType"]] = relationship(back_populates="event")


class TicketType(Base):
    __tablename__ = "ticket_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("events.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False, comment="如 VIP、普通")
    price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    total_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    remaining_stock: Mapped[int] = mapped_column(Integer, nullable=False)
    max_per_user: Mapped[int] = mapped_column(Integer, default=1, comment="每人限购数量")

    event: Mapped["Event"] = relationship(back_populates="ticket_types")
