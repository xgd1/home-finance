"""看板路由 —— 月度综合视图。"""
from __future__ import annotations

import datetime as dt
import calendar

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select, func, case, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.account import Account, Installment, AccountType, InstallmentStatus
from ..models.transaction import Transaction
from ..models.category import Category
from ..models.debt import Debt
from ..models.income import Income
from ..models.deposit import Deposit
from ..models.asset import Asset

router = APIRouter(prefix="/api/dashboard", tags=["看板"])


def _month_range(year: int, month: int) -> tuple[dt.date, dt.date]:
    _, last_day = calendar.monthrange(year, month)
    return dt.date(year, month, 1), dt.date(year, month, last_day)


@router.get("")
async def get_dashboard(
    year: int | None = None,
    month: int | None = None,
    session: AsyncSession = Depends(get_session),
):
    today = dt.date.today()
    year = year or today.year
    month = month or today.month

    # 上月
    if month == 1:
        prev_year, prev_month = year - 1, 12
    else:
        prev_year, prev_month = year, month - 1

    prev_start, prev_end = _month_range(prev_year, prev_month)

    # ── 1. 账户 & 资产 ──────────────────────────────────
    accounts = list(await session.scalars(select(Account).where(Account.archived == False)))  # noqa: E712
    cards = []
    total_debit = 0.0  # 借记卡余额
    total_credit_debt = 0.0  # 信用卡欠款
    for a in accounts:
        card = {
            "id": a.id, "name": a.name, "bank": a.bank,
            "type": a.type.value, "last4": a.last4,
            "balance": a.balance, "credit_limit": a.credit_limit,
            "billing_day": a.billing_day, "due_day": a.due_day,
        }
        cards.append(card)
        if a.type == AccountType.debit:
            total_debit += a.balance
        elif a.type == AccountType.credit:
            total_credit_debt += abs(a.balance)  # 欠款为正数

    # ── 2. 存款 / 理财 ──────────────────────────────────
    deposits = list(await session.scalars(select(Deposit)))
    deposit_list = []
    total_deposit_principal = 0.0
    total_deposit_interest = 0.0
    for d in deposits:
        deposit_list.append({
            "id": d.id, "name": d.name, "type": d.type.value,
            "principal": d.principal, "annual_rate": d.annual_rate,
            "start_date": d.start_date.isoformat(),
            "end_date": d.end_date.isoformat() if d.end_date else None,
            "estimated_interest": d.estimated_interest,
            "estimated_total": d.estimated_total,
            "is_floating": d.is_floating,
            "current_value": d.current_value,
        })
        total_deposit_principal += d.principal
        total_deposit_interest += d.estimated_interest

    # ── 3. 债务 ────────────────────────────────────────
    debts = list(await session.scalars(select(Debt).where(Debt.settled == False)))  # noqa: E712
    debt_list = []
    total_debt_remaining = 0.0
    for d in debts:
        debt_list.append({
            "id": d.id, "creditor": d.creditor,
            "description": d.description,
            "total_amount": d.total_amount,
            "paid_amount": d.paid_amount,
            "remaining": d.remaining,
            "due_date": d.due_date.isoformat() if d.due_date else None,
        })
        total_debt_remaining += d.remaining

    # ── 4. 上月支出（按分类） ───────────────────────────
    expense_rows = await session.execute(
        select(Category.name, func.sum(Transaction.amount), func.count())
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(Transaction.tx_date >= prev_start, Transaction.tx_date <= prev_end)
        .group_by(Category.name)
    )
    last_month_expense_by_category = []
    last_month_expense_total = 0.0
    for name, amount, cnt in expense_rows:
        amt = float(amount or 0)
        if amt == 0:
            continue
        last_month_expense_by_category.append({
            "category": name or "未分类", "amount": round(amt, 2), "count": int(cnt)
        })
        last_month_expense_total += amt
    # 排序
    last_month_expense_by_category.sort(key=lambda x: x["amount"])

    # ── 5. 上月每日支出 ────────────────────────────────
    daily_rows = await session.execute(
        select(Transaction.tx_date, func.sum(Transaction.amount))
        .where(Transaction.tx_date >= prev_start, Transaction.tx_date <= prev_end)
        .group_by(Transaction.tx_date)
        .order_by(Transaction.tx_date)
    )
    last_month_daily_expense = [
        {"date": d.isoformat(), "amount": round(float(amt or 0), 2)}
        for d, amt in daily_rows
    ]

    # ── 6. 上月收入 ────────────────────────────────────
    income_rows = await session.execute(
        select(Income.source, func.sum(Income.amount))
        .where(Income.income_date >= prev_start, Income.income_date <= prev_end)
        .group_by(Income.source)
    )
    last_month_income_by_source = [
        {"source": s, "amount": round(float(a or 0), 2)} for s, a in income_rows
    ]
    last_month_income_total = sum(x["amount"] for x in last_month_income_by_source)

    # ── 7. 下月到期账单（信用卡 + 分期） ───────────────
    next_month = (month % 12) + 1
    next_year = year + (1 if month == 12 else 0)
    nm_start, nm_end = _month_range(next_year, next_month)

    next_month_bills = []
    # 信用卡账单
    for a in accounts:
        if a.type != AccountType.credit or a.balance == 0:
            continue
        # 下月还款日
        due_day = min(a.due_day, calendar.monthrange(next_year, next_month)[1])
        due_date = dt.date(next_year, next_month, due_day)
        next_month_bills.append({
            "type": "信用卡还款",
            "account": a.name,
            "bank": a.bank,
            "amount": round(abs(a.balance), 2),
            "due_date": due_date.isoformat(),
        })

    # 分期下期
    installments = list(await session.scalars(
        select(Installment).where(Installment.status == InstallmentStatus.active)
    ))
    active_installments = []
    for inst in installments:
        next_due = inst.next_due_date(today)
        active_installments.append({
            "id": inst.id,
            "title": inst.title,
            "account_id": inst.account_id,
            "paid_periods": inst.paid_periods,
            "total_periods": inst.total_periods,
            "period_amount": inst.period_amount,
            "remaining_periods": inst.remaining_periods,
            "remaining_amount": inst.remaining_amount,
            "next_due_date": next_due.isoformat() if next_due else None,
        })
        if next_due and nm_start <= next_due <= nm_end:
            next_month_bills.append({
                "type": "信用卡分期",
                "account": "",
                "title": inst.title,
                "amount": inst.period_amount,
                "due_date": next_due.isoformat(),
            })

    # ── 8. 汇总 ────────────────────────────────────────
    total_assets = (total_debit  # 借记卡
                     + total_deposit_principal + total_deposit_interest  # 存款本息
                     )
    total_liabilities = total_credit_debt + total_debt_remaining
    net_worth = total_assets - total_liabilities

    # ── 9. 物品资产 ───────────────────────────────────
    asset_rows = list(await session.scalars(
        select(Asset).where(Asset.archived == False)  # noqa: E712
    ))
    asset_list = []
    total_asset_purchase = 0.0
    total_asset_current = 0.0
    for a in asset_rows:
        cond = a.condition.value if hasattr(a.condition, "value") else str(a.condition)
        asset_list.append({
            "id": a.id, "name": a.name, "category": a.category,
            "purchase_date": a.purchase_date.isoformat(),
            "purchase_price": a.purchase_price,
            "current_value": a.current_value,
            "depreciation": a.depreciation,
            "depreciation_pct": a.depreciation_pct,
            "years_held": a.years_held,
            "condition": cond,
            "location": a.location,
        })
        total_asset_purchase += a.purchase_price
        total_asset_current += a.current_value

    return {
        "period": {"year": prev_year, "month": prev_month},
        "summary": {
            "total_assets": round(total_assets, 2),
            "total_liabilities": round(total_liabilities, 2),
            "net_worth": round(net_worth, 2),
            "last_month_income": round(last_month_income_total, 2),
            "last_month_expense": round(abs(last_month_expense_total), 2),
            "total_deposit_principal": round(total_deposit_principal, 2),
            "total_deposit_interest": round(total_deposit_interest, 2),
            "total_credit_debt": round(total_credit_debt, 2),
            "total_debt_remaining": round(total_debt_remaining, 2),
        },
        "cards": cards,
        "deposits": deposit_list,
        "debts": debt_list,
        "active_installments": active_installments,
        "next_month_bills": next_month_bills,
        "last_month_expense_by_category": last_month_expense_by_category,
        "last_month_daily_expense": last_month_daily_expense,
        "last_month_income_by_source": last_month_income_by_source,
        "assets": asset_list,
        "assets_summary": {
            "total_count": len(asset_list),
            "total_purchase": round(total_asset_purchase, 2),
            "total_current": round(total_asset_current, 2),
            "total_depreciation": round(total_asset_purchase - total_asset_current, 2),
        },
    }