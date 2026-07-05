"""交易明细（记账 / 账单导入）。"""
from __future__ import annotations

import datetime as dt
from sqlalchemy import (
    String, Integer, Float, Date, DateTime, ForeignKey, Text, Date as D,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tx_date: Mapped[dt.date] = mapped_column(D, nullable=False, index=True)
    # 来源平台
    source: Mapped[str] = mapped_column(String(20), default="手动", index=True)
    # 平台原始分类（账单 CSV/xlsx 自带）
    raw_category: Mapped[str] = mapped_column(String(100), default="")
    # 映射后系统分类
    category_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("categories.id"), nullable=True
    )
    counterpart: Mapped[str] = mapped_column(String(200), default="")  # 交易对方
    description: Mapped[str] = mapped_column(String(300), default="")
    amount: Mapped[float] = mapped_column(Float, nullable=False)  # 支出为负，收入为正
    # 平台备注 / 映射后的备注
    note: Mapped[str] = mapped_column(Text, default="")
    # 关联账户（可选，导入账单时自动绑定）
    account_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("accounts.id"), nullable=True
    )
    # 平台原始订单号（用于去重）
    trade_no: Mapped[str] = mapped_column(String(100), default="", index=True)
    # 支付方式（微信账单里原文，如"建设银行信用卡(7402)"）
    payment_method: Mapped[str] = mapped_column(String(100), default="", index=True)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    def __repr__(self) -> str:
        return f"<Tx {self.tx_date} {self.amount} {self.description}>"