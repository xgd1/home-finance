"""存款 / 理财路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.deposit import Deposit
from ..schemas.deposit import DepositCreate, DepositOut

router = APIRouter(prefix="/api/deposits", tags=["存款理财"])


@router.get("", response_model=list[DepositOut])
async def list_deposits(session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Deposit).order_by(Deposit.start_date.desc()))
    result = []
    for row in rows:
        d = {c.name: getattr(row, c.name) for c in row.__table__.columns}
        d["estimated_interest"] = row.estimated_interest
        d["estimated_total"] = row.estimated_total
        d["days_held"] = row.days_held
        result.append(d)
    return result


@router.post("", response_model=DepositOut)
async def create_deposit(body: DepositCreate, session: AsyncSession = Depends(get_session)):
    obj = Deposit(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["estimated_interest"] = obj.estimated_interest
    d["estimated_total"] = obj.estimated_total
    d["days_held"] = obj.days_held
    return d


@router.put("/{did}", response_model=DepositOut)
async def update_deposit(did: int, body: DepositCreate, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Deposit, did)
    if not obj:
        raise HTTPException(404, "记录不存在")
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    await session.commit()
    await session.refresh(obj)
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["estimated_interest"] = obj.estimated_interest
    d["estimated_total"] = obj.estimated_total
    d["days_held"] = obj.days_held
    return d


@router.delete("/{did}")
async def delete_deposit(did: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Deposit, did)
    if not obj:
        raise HTTPException(404, "记录不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}