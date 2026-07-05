"""分类路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.category import Category, CategoryKind
from ..schemas.category import CategoryCreate, CategoryOut

router = APIRouter(prefix="/api/categories", tags=["分类"])


@router.get("", response_model=list[CategoryOut])
async def list_categories(session: AsyncSession = Depends(get_session)):
    rows = await session.scalars(select(Category).order_by(Category.kind, Category.id))
    return list(rows)


@router.post("", response_model=CategoryOut)
async def create_category(body: CategoryCreate, session: AsyncSession = Depends(get_session)):
    obj = Category(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    return obj


@router.delete("/{cid}")
async def delete_category(cid: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Category, cid)
    if not obj:
        raise HTTPException(404, "分类不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}