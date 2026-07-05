"""交易明细（记账）路由。"""
from __future__ import annotations

import datetime as dt
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.transaction import Transaction
from ..models.category import Category
from ..models.account import Account
from ..schemas.transaction import TransactionCreate, TransactionOut

router = APIRouter(prefix="/api/transactions", tags=["交易明细"])


@router.get("", response_model=list[TransactionOut])
async def list_transactions(
    start: Optional[dt.date] = None,
    end: Optional[dt.date] = None,
    source: Optional[str] = None,
    category_id: Optional[int] = None,
    account_id: Optional[int] = None,
    limit: int = Query(200, le=2000),
    offset: int = 0,
    session: AsyncSession = Depends(get_session),
):
    q = (
        select(Transaction, Category, Account)
        .outerjoin(Category, Transaction.category_id == Category.id)
        .outerjoin(Account, Transaction.account_id == Account.id)
        .order_by(desc(Transaction.tx_date), desc(Transaction.id))
    )

    if start:
        q = q.where(Transaction.tx_date >= start)
    if end:
        q = q.where(Transaction.tx_date <= end)
    if source:
        q = q.where(Transaction.source == source)
    if category_id:
        q = q.where(Transaction.category_id == category_id)
    if account_id:
        q = q.where(Transaction.account_id == account_id)

    q = q.limit(limit).offset(offset)
    rows = await session.execute(q)
    result = []
    for tx, cat, acc in rows:
        d = {c.name: getattr(tx, c.name) for c in tx.__table__.columns}
        d["category_name"] = cat.name if cat else None
        d["account_name"] = acc.name if acc else None
        result.append(d)
    return result


@router.post("", response_model=TransactionOut)
async def create_transaction(body: TransactionCreate, session: AsyncSession = Depends(get_session)):
    obj = Transaction(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    cat = await session.get(Category, obj.category_id) if obj.category_id else None
    acc = await session.get(Account, obj.account_id) if obj.account_id else None
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["category_name"] = cat.name if cat else None
    d["account_name"] = acc.name if acc else None
    return d


@router.put("/{tid}", response_model=TransactionOut)
async def update_transaction(tid: int, body: TransactionCreate, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Transaction, tid)
    if not obj:
        raise HTTPException(404, "交易不存在")
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    await session.commit()
    await session.refresh(obj)
    cat = await session.get(Category, obj.category_id) if obj.category_id else None
    acc = await session.get(Account, obj.account_id) if obj.account_id else None
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["category_name"] = cat.name if cat else None
    d["account_name"] = acc.name if acc else None
    return d


@router.delete("/{tid}")
async def delete_transaction(tid: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Transaction, tid)
    if not obj:
        raise HTTPException(404, "交易不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}


@router.get("/summary")
async def transactions_summary(
    start: dt.date = Query(...),
    end: dt.date = Query(...),
    session: AsyncSession = Depends(get_session),
):
    """按分类汇总。"""
    q = (
        select(Category.name, func.sum(Transaction.amount), func.count())
        .outerjoin(Category, Transaction.category_id == Category.id)
        .where(Transaction.tx_date >= start, Transaction.tx_date <= end)
        .group_by(Category.name)
    )
    rows = await session.execute(q)
    return [
        {"category": name or "未分类", "amount": float(amount or 0), "count": int(cnt)}
        for name, amount, cnt in rows
    ]