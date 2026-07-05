"""手动收入路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.income import Income
from ..schemas.income import IncomeCreate, IncomeOut

router = APIRouter(prefix="/api/incomes", tags=["收入"])


@router.get("", response_model=list[IncomeOut])
async def list_incomes(session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Income).order_by(desc(Income.income_date)))
    return list(rows)


@router.post("", response_model=IncomeOut)
async def create_income(body: IncomeCreate, session: AsyncSession = Depends(get_session)):
    obj = Income(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    return obj


@router.delete("/{iid}")
async def delete_income(iid: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Income, iid)
    if not obj:
        raise HTTPException(404, "收入不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}