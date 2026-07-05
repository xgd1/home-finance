"""定期存款 / 理财产品。"""
from __future__ import annotations

import enum
import datetime as dt
from sqlalchemy import (
    String, Integer, Float, Date, DateTime, Text, Enum, ForeignKey, func
)
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class DepositType(str, enum.Enum):
    fixed = "定期存款"
    wealth = "理财产品"


class Deposit(Base):
    """定期存款或理财产品，记录本金、利率、期限，自动算预计收益。"""
    __tablename__ = "deposits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    type: Mapped[DepositType] = mapped_column(Enum(DepositType), nullable=False)
    principal: Mapped[float] = mapped_column(Float, nullable=False)  # 本金
    annual_rate: Mapped[float] = mapped_column(Float, default=0.0)  # 年化收益率
    start_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    end_date: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    # 收益类型：固定 / 浮动
    is_floating: Mapped[bool] = mapped_column(default=False)  # type: ignore
    # 浮动场景下手动更新的当前估值
    current_value: Mapped[float] = mapped_column(Float, default=0.0)
    note: Mapped[str] = mapped_column(Text, default="")
    account_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("accounts.id"), nullable=True
    )
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    @property
    def days_held(self) -> int:
        end = self.end_date or dt.date.today()
        return max(0, (end - self.start_date).days)

    @property
    def estimated_interest(self) -> float:
        """预计收益（固定利率按天数算）。"""
        if self.is_floating:
            return round(self.current_value - self.principal, 2)
        days = self.days_held
        return round(self.principal * self.annual_rate / 100 * days / 365, 2)

    @property
    def estimated_total(self) -> float:
        if self.is_floating:
            return self.current_value
        return round(self.principal + self.estimated_interest, 2)

    def __repr__(self) -> str:
        return f"<Deposit {self.name} {self.type.value} {self.principal}>"