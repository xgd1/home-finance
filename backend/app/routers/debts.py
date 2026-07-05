"""家庭债务路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.debt import Debt
from ..schemas.debt import DebtCreate, DebtOut

router = APIRouter(prefix="/api/debts", tags=["债务"])


@router.get("", response_model=list[DebtOut])
async def list_debts(session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Debt).order_by(Debt.id))
    result = []
    for row in rows:
        d = {c.name: getattr(row, c.name) for c in row.__table__.columns}
        d["remaining"] = row.remaining
        result.append(d)
    return result


@router.post("", response_model=DebtOut)
async def create_debt(body: DebtCreate, session: AsyncSession = Depends(get_session)):
    obj = Debt(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["remaining"] = obj.remaining
    return d


@router.put("/{did}", response_model=DebtOut)
async def update_debt(did: int, body: DebtCreate, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Debt, did)
    if not obj:
        raise HTTPException(404, "债务不存在")
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    await session.commit()
    await session.refresh(obj)
    d = {c.name: getattr(obj, c.name) for c in obj.__table__.columns}
    d["remaining"] = obj.remaining
    return d


@router.delete("/{did}")
async def delete_debt(did: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Debt, did)
    if not obj:
        raise HTTPException(404, "债务不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}