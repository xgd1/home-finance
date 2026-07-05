"""收入 schemas。"""
from __future__ import annotations

import datetime as dt
from pydantic import BaseModel


class IncomeBase(BaseModel):
    income_date: dt.date
    source: str
    amount: float
    note: str = ""
    account_id: int | None = None


class IncomeCreate(IncomeBase):
    pass


class IncomeOut(IncomeBase):
    id: int

    class Config:
        from_attributes = True