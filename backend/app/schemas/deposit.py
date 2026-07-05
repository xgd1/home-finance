"""存款 / 理财 schemas。"""
from __future__ import annotations

import datetime as dt
from pydantic import BaseModel
from ..models.deposit import DepositType


class DepositBase(BaseModel):
    name: str
    type: DepositType
    principal: float
    annual_rate: float = 0.0
    start_date: dt.date
    end_date: dt.date | None = None
    is_floating: bool = False
    current_value: float = 0.0
    note: str = ""
    account_id: int | None = None


class DepositCreate(DepositBase):
    pass


class DepositOut(DepositBase):
    id: int
    estimated_interest: float
    estimated_total: float
    days_held: int

    class Config:
        from_attributes = True