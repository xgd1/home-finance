"""账户 schemas。"""
from __future__ import annotations

import datetime as dt
from pydantic import BaseModel, Field
from typing import Optional

from ..models.account import AccountType, InstallmentStatus


class AccountBase(BaseModel):
    name: str
    bank: str = ""
    type: AccountType
    last4: str = ""
    balance: float = 0.0
    credit_limit: float = 0.0
    billing_day: int = 1
    due_day: int = 10
    note: str = ""
    archived: bool = False


class AccountCreate(AccountBase):
    pass


class AccountOut(AccountBase):
    id: int

    class Config:
        from_attributes = True


class InstallmentBase(BaseModel):
    account_id: int
    title: str
    total_amount: float
    total_periods: int
    paid_periods: int = 0
    fee_rate: float = 0.0
    period_amount: float = 0.0
    start_date: dt.date
    status: InstallmentStatus = InstallmentStatus.active
    note: str = ""


class InstallmentCreate(InstallmentBase):
    pass


class InstallmentOut(InstallmentBase):
    id: int
    remaining_periods: int
    remaining_amount: float
    # 下一期到期日

    class Config:
        from_attributes = True