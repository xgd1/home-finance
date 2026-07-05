"""交易 schemas。"""
from __future__ import annotations

import datetime as dt
from typing import Optional
from pydantic import BaseModel


class TransactionBase(BaseModel):
    tx_date: dt.date
    source: str = "手动"
    raw_category: str = ""
    category_id: int | None = None
    counterpart: str = ""
    description: str = ""
    amount: float
    note: str = ""
    account_id: int | None = None
    trade_no: str = ""
    payment_method: str = ""


class TransactionCreate(TransactionBase):
    pass


class TransactionOut(TransactionBase):
    id: int
    category_name: str | None = None
    account_name: str | None = None

    class Config:
        from_attributes = True