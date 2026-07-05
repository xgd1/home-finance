"""账户与信用卡分期模型。"""
from __future__ import annotations

import enum
import datetime as dt
from sqlalchemy import (
    String, Integer, Float, Date, DateTime, ForeignKey, Enum, Text, Boolean,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from . import Base


class AccountType(str, enum.Enum):
    debit = "借记卡"
    credit = "信用卡"
    savings = "定期存款"
    investment = "理财"


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    bank: Mapped[str] = mapped_column(String(100), default="")
    type: Mapped[AccountType] = mapped_column(Enum(AccountType), nullable=False)
    last4: Mapped[str] = mapped_column(String(4), default="")
    # 额度 / 余额 / 可用额（元）
    balance: Mapped[float] = mapped_column(Float, default=0.0)  # 当前余额/欠款
    credit_limit: Mapped[float] = mapped_column(Float, default=0.0)  # 信用卡额度
    billing_day: Mapped[int] = mapped_column(Integer, default=1)  # 账单日
    due_day: Mapped[int] = mapped_column(Integer, default=10)  # 还款日
    note: Mapped[str] = mapped_column(Text, default="")
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    installments: Mapped[list["Installment"]] = relationship(
        back_populates="account", cascade="all, delete-orphan"
    )

    def __repr__(self) -> str:
        return f"<Account {self.name} ({self.type.value})>"


class InstallmentStatus(str, enum.Enum):
    active = "进行中"
    done = "已结清"


class Installment(Base):
    """信用卡分期。"""
    __tablename__ = "installments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("accounts.id"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)  # 总分期金额
    total_periods: Mapped[int] = mapped_column(Integer, nullable=False)  # 总期数
    paid_periods: Mapped[int] = mapped_column(Integer, default=0)
    fee_rate: Mapped[float] = mapped_column(Float, default=0.0)  # 手续费率
    # 每期金额（含手续费）
    period_amount: Mapped[float] = mapped_column(Float, default=0.0)
    start_date: Mapped[dt.date] = mapped_column(Date, nullable=False)
    status: Mapped[InstallmentStatus] = mapped_column(
        Enum(InstallmentStatus), default=InstallmentStatus.active
    )
    note: Mapped[str] = mapped_column(Text, default="")
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    account: Mapped["Account"] = relationship(back_populates="installments")

    @property
    def remaining_periods(self) -> int:
        return max(0, self.total_periods - self.paid_periods)

    @property
    def remaining_amount(self) -> float:
        return round(self.period_amount * self.remaining_periods, 2)

    def next_due_date(self, today: dt.date | None = None) -> dt.date | None:
        """下一期还款日：从起始月开始推 N 期。"""
        today = today or dt.date.today()
        paid = self.paid_periods
        if paid >= self.total_periods:
            return None
        # 第 paid+1 期的月份 = start_date + paid 个月
        year = self.start_date.year + (self.start_date.month - 1 + paid) // 12
        month = (self.start_date.month - 1 + paid) % 12 + 1
        day = min(self.start_date.day, 28)
        due = dt.date(year, month, day)
        return due if due >= today else today

    def __repr__(self) -> str:
        return f"<Installment {self.title} {self.paid_periods}/{self.total_periods}>"