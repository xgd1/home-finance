"""高价值物品资产。"""
from __future__ import annotations

import datetime as dt
import enum
from sqlalchemy import (
    String, Integer, Float, Date, DateTime, Text, Enum, Boolean, func,
)
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class AssetCondition(str, enum.Enum):
    in_use = "在用"
    idle = "闲置"
    stored = "收纳"
    sold = "已出售"
    scrapped = "已报废"
    lost = "丢失"


class Asset(Base):
    """高价值物品资产，如电子产品、家具、奢侈品等。

    购买价格：购入时的价格
    当前估值：当前市场二手估值（可手动更新）
    贬值额 = 购买价格 - 当前估值（正数=贬值，负数=增值）
    """
    __tablename__ = "assets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)  # 物品名称
    category: Mapped[str] = mapped_column(String(50), default="其他")  # 类目（电子产品/家具/奢侈品...）
    purchase_date: Mapped[dt.date] = mapped_column(Date, nullable=False)  # 购买时间
    purchase_price: Mapped[float] = mapped_column(Float, default=0.0)  # 购买单价
    # 使用时间（开始使用日期，多数等于购买时间）
    used_since: Mapped[dt.date | None] = mapped_column(Date, nullable=True)
    # 当前估值（二手市场估值，可定期更新）
    current_value: Mapped[float] = mapped_column(Float, default=0.0)
    # 当前状况
    condition: Mapped[AssetCondition] = mapped_column(
        Enum(AssetCondition), default=AssetCondition.in_use
    )
    # 存放位置
    location: Mapped[str] = mapped_column(String(100), default="")
    # 关联账户（可选，比如从哪张卡买的）
    account_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    serial_no: Mapped[str] = mapped_column(String(100), default="")  # 序列号/凭证
    note: Mapped[str] = mapped_column(Text, default="")
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    @property
    def depreciation(self) -> float:
        """贬值额 = 购买价 - 当前估值。"""
        return round(self.purchase_price - self.current_value, 2)

    @property
    def depreciation_pct(self) -> float:
        """贬值率 %。"""
        if self.purchase_price <= 0:
            return 0.0
        return round(self.depreciation / self.purchase_price * 100, 1)

    @property
    def days_held(self) -> int:
        end = dt.date.today()
        return max(0, (end - self.purchase_date).days)

    @property
    def years_held(self) -> float:
        return round(self.days_held / 365.25, 2)

    def __repr__(self) -> str:
        return f"<Asset {self.name} ¥{self.purchase_price} -> ¥{self.current_value}>"