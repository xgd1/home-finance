"""家庭债务。"""
from __future__ import annotations

import datetime as dt
from sqlalchemy import String, Integer, Float, Date, DateTime, Text, Boolean, func
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class Debt(Base):
    __tablename__ = "debts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    creditor: Mapped[str] = mapped_column(String(100), nullable=False)  # 债权人/机构
    description: Mapped[str] = mapped_column(String(300), default="")
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    paid_amount: Mapped[float] = mapped_column(Float, default=0.0)
    due_date: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str] = mapped_column(Text, default="")
    settled: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def remaining(self) -> float:
        return round(self.total_amount - self.paid_amount, 2)

    def __repr__(self) -> str:
        return f"<Debt {self.creditor} {self.remaining}/{self.total_amount}>"