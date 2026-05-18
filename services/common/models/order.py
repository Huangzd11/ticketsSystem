from datetime import datetime

from sqlalchemy import (
    String, Integer, DateTime, Numeric, ForeignKey, Index, func,
)
from sqlalchemy.orm import Mapped, mapped_column
from services.common.database import Base


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        # 部分索引：只对活跃订单（待支付/已支付）做唯一约束
        Index(
            "ix_active_user_event_ticket",
            "user_id", "event_id", "ticket_type_id",
            unique=True,
            postgresql_where="status IN (0, 1)",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_no: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    user_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("users.id"), nullable=False
    )
    event_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("events.id"), nullable=False
    )
    ticket_type_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("ticket_types.id"), nullable=False
    )
    quantity: Mapped[int] = mapped_column(Integer, nullable=False)
    total_price: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    status: Mapped[int] = mapped_column(
        Integer, default=0,
        comment="0=待支付 1=已支付 2=已取消 3=已退款",
    )
    expired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, comment="支付截止时间"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class Payment(Base):
    __tablename__ = "payments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    order_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("orders.id"), nullable=False
    )
    amount: Mapped[float] = mapped_column(Numeric(10, 2), nullable=False)
    payment_method: Mapped[str] = mapped_column(String(20), nullable=False)
    transaction_id: Mapped[str | None] = mapped_column(String(128), unique=True)
    status: Mapped[int] = mapped_column(
        Integer, default=0, comment="0=处理中 1=成功 2=失败"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
