"""看板 schemas。"""
from __future__ import annotations

from pydantic import BaseModel


class DashboardSummary(BaseModel):
    # 资产
    total_assets: float
    total_debt: float
    net_worth: float
    # 卡片
    cards: list[dict]
    # 上月支出分类
    last_month_expense_by_category: list[dict]
    # 上月每日支出
    last_month_daily_expense: list[dict]
    # 上月收入
    last_month_income: float
    # 上月支出
    last_month_expense: float
    # 下月到期账单
    next_month_bills: list[dict]
    # 分期汇总
    active_installments: list[dict]
    # 存款 / 理财
    deposits: list[dict]
    # 家庭债务
    debts: list[dict]