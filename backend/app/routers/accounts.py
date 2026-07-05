"""账户与信用卡分期路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, delete, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.account import Account, Installment, AccountType, InstallmentStatus
from ..models.transaction import Transaction
from ..schemas.account import (
    AccountCreate, AccountOut, InstallmentCreate, InstallmentOut,
)

router = APIRouter(prefix="/api/accounts", tags=["账户"])


# ── 账户 CRUD ──────────────────────────────────────────

@router.get("", response_model=list[AccountOut])
async def list_accounts(session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Account).order_by(Account.type, Account.id))
    return list(rows)


@router.post("", response_model=AccountOut)
async def create_account(body: AccountCreate, session: AsyncSession = Depends(get_session)):
    obj = Account(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    return obj


@router.put("/{aid}", response_model=AccountOut)
async def update_account(aid: int, body: AccountCreate, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Account, aid)
    if not obj:
        raise HTTPException(404, "账户不存在")
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    await session.commit()
    await session.refresh(obj)
    return obj


@router.delete("/{aid}")
async def delete_account(aid: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Account, aid)
    if not obj:
        raise HTTPException(404, "账户不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}


# ── 账户余额核对 ───────────────────────────────────────

@router.get("/reconcile")
async def reconcile_accounts(session: AsyncSession = Depends(get_session)):
    """账户余额核对：显示每张卡的期间交易变动，用户可手动填入当前余额来倒推期初。

    返回每个关联了交易的账户：
    - account 信息
    - 期间收入合计、支出合计、还款（中性交易中有对应卡尾号的还款）
    - 最早/最晚交易日期
    - 交易笔数
    - current_balance（用户设定的当前余额，初始 0）
    - estimated_initial（倒推的期初余额 = 当前余额 - 净变动）
    """
    accounts = list(await session.scalars(select(Account).order_by(Account.type, Account.id)))

    result = []
    for acc in accounts:
        # 查询该账户的所有交易
        txs = list(await session.scalars(
            select(Transaction).where(Transaction.account_id == acc.id)
        ))

        if not txs:
            # 没有关联交易的账户也展示，但无变动
            result.append({
                "id": acc.id, "name": acc.name, "bank": acc.bank,
                "type": acc.type.value, "last4": acc.last4,
                "tx_count": 0,
                "total_expense": 0.0,
                "total_income": 0.0,
                "net_change": 0.0,
                "first_tx_date": None,
                "last_tx_date": None,
                "current_balance": acc.balance,
                "stored_balance": acc.balance,
                "estimated_initial": acc.balance,
            })
            continue

        total_expense = sum(abs(t.amount) for t in txs if t.amount < 0)
        total_income = sum(t.amount for t in txs if t.amount > 0)
        net_change = total_income - total_expense
        dates = [t.tx_date for t in txs]

        result.append({
            "id": acc.id, "name": acc.name, "bank": acc.bank,
            "type": acc.type.value, "last4": acc.last4,
            "tx_count": len(txs),
            "total_expense": round(total_expense, 2),
            "total_income": round(total_income, 2),
            "net_change": round(net_change, 2),
            "first_tx_date": min(dates).isoformat(),
            "last_tx_date": max(dates).isoformat(),
            "current_balance": acc.balance,  # 数据库里存的当前余额
            "stored_balance": acc.balance,
            "estimated_initial": round(acc.balance - net_change, 2),
        })

    return result


@router.put("/{aid}/balance")
async def update_account_balance(aid: int, body: dict, session: AsyncSession = Depends(get_session)):
    """手动设置账户的当前真实余额。"""
    obj = await session.get(Account, aid)
    if not obj:
        raise HTTPException(404, "账户不存在")
    new_balance = body.get("balance", 0.0)
    obj.balance = float(new_balance)
    await session.commit()
    return {"ok": True, "balance": obj.balance}


# ── 信用卡分期 ─────────────────────────────────────────

@router.get("/{aid}/installments", response_model=list[InstallmentOut])
async def list_installments(aid: int, session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(
        select(Installment).where(Installment.account_id == aid).order_by(Installment.start_date.desc())
    )
    result = []
    for row in rows:
        d = {c.name: getattr(row, c.name) for c in row.__table__.columns}
        d["remaining_periods"] = row.remaining_periods
        d["remaining_amount"] = row.remaining_amount
        result.append(d)
    return result


@router.post("/{aid}/installments", response_model=InstallmentOut)
async def create_installment(aid: int, body: InstallmentCreate, session: AsyncSession = Depends(get_session)):
    if body.account_id != aid:
        raise HTTPException(400, "account_id 不匹配")
    obj = Installment(**body.model_dump())
    if obj.period_amount == 0 and obj.total_periods > 0:
        obj.period_amount = round(obj.total_amount / obj.total_periods, 2)
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["remaining_periods"] = obj.remaining_periods
    d["remaining_amount"] = obj.remaining_amount
    return d


@router.put("/installments/{iid}/pay")
async def pay_installment_period(iid: int, session: AsyncSession = Depends(get_session)):
    """标记还一期。"""
    obj = await session.get(Installment, iid)
    if not obj:
        raise HTTPException(404, "分期不存在")
    obj.paid_periods += 1
    if obj.paid_periods >= obj.total_periods:
        obj.status = InstallmentStatus.done
    await session.commit()
    return {"ok": True, "paid_periods": obj.paid_periods, "status": obj.status.value}


@router.delete("/installments/{iid}")
async def delete_installment(iid: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Installment, iid)
    if not obj:
        raise HTTPException(404, "分期不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}