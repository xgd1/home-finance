"""物品资产 schemas。"""
from __future__ import annotations

import datetime as dt
from pydantic import BaseModel
from ..models.asset import AssetCondition


class AssetBase(BaseModel):
    name: str
    category: str = "其他"
    purchase_date: dt.date
    purchase_price: float = 0.0
    used_since: dt.date | None = None
    current_value: float = 0.0
    condition: AssetCondition = AssetCondition.in_use
    location: str = ""
    account_id: int | None = None
    serial_no: str = ""
    note: str = ""
    archived: bool = False


class AssetCreate(AssetBase):
    pass


class AssetOut(AssetBase):
    id: int
    depreciation: float
    depreciation_pct: float
    days_held: int
    years_held: float

    class Config:
        from_attributes = True