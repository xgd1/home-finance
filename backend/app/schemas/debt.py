"""债务 schemas。"""
from __future__ import annotations

import datetime as dt
from pydantic import BaseModel


class DebtBase(BaseModel):
    creditor: str
    description: str = ""
    total_amount: float
    paid_amount: float = 0.0
    due_date: dt.date | None = None
    note: str = ""
    settled: bool = False


class DebtCreate(DebtBase):
    pass


class DebtOut(DebtBase):
    id: int
    remaining: float

    class Config:
        from_attributes = True