from datetime import datetime

from sqlalchemy import String, Integer, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column
from services.common.database import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    phone: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    real_name: Mapped[str | None] = mapped_column(String(50))
    id_card: Mapped[str | None] = mapped_column(String(20), unique=True)
    role: Mapped[str] = mapped_column(
        String(20), default="user", server_default="user",
        comment="user=普通用户 admin=管理员",
    )
    status: Mapped[int] = mapped_column(Integer, default=1, comment="1=正常 0=禁用")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
