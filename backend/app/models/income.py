"""手动收入记录（工资等）。"""
from __future__ import annotations

import datetime as dt
from sqlalchemy import String, Integer, Float, Date, DateTime, Text, ForeignKey, func
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class Income(Base):
    __tablename__ = "incomes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    income_date: Mapped[dt.date] = mapped_column(Date, nullable=False, index=True)
    source: Mapped[str] = mapped_column(String(100), nullable=False)  # 工资/奖金/其他
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    note: Mapped[str] = mapped_column(Text, default="")
    account_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("accounts.id"), nullable=True
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<Income {self.income_date} {self.source} {self.amount}>"