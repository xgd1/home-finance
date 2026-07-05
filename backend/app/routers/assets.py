"""物品资产路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, desc
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.asset import Asset, AssetCondition
from ..schemas.asset import AssetCreate, AssetOut

router = APIRouter(prefix="/api/assets", tags=["物品资产"])


def _to_out(row: Asset) -> dict:
    d = {c.name: getattr(row, c.name) for c in row.__table__.columns}
    d["depreciation"] = row.depreciation
    d["depreciation_pct"] = row.depreciation_pct
    d["days_held"] = row.days_held
    d["years_held"] = row.years_held
    # Enum -> 值
    if d.get("condition"):
        d["condition"] = row.condition.value if hasattr(row.condition, "value") else str(row.condition)
    return d


@router.get("", response_model=list[AssetOut])
async def list_assets(
    archived: bool = Query(False, description="是否包含已归档"),
    session: AsyncSession = Depends(get_session),
):
    q = select(Asset).order_by(desc(Asset.purchase_price))
    if not archived:
        q = q.where(Asset.archived == False)  # noqa: E712
    rows = await session.scalars(q)
    return [_to_out(r) for r in rows]


@router.post("", response_model=AssetOut)
async def create_asset(body: AssetCreate, session: AsyncSession = Depends(get_session)):
    obj = Asset(**body.model_dump())
    session.add(obj)
    await session.commit()
    await session.refresh(obj)
    return _to_out(obj)


@router.put("/{aid}", response_model=AssetOut)
async def update_asset(aid: int, body: AssetCreate, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Asset, aid)
    if not obj:
        raise HTTPException(404, "物品不存在")
    for k, v in body.model_dump().items():
        setattr(obj, k, v)
    await session.commit()
    await session.refresh(obj)
    return _to_out(obj)


@router.delete("/{aid}")
async def delete_asset(aid: int, session: AsyncSession = Depends(get_session)):
    obj = await session.get(Asset, aid)
    if not obj:
        raise HTTPException(404, "物品不存在")
    await session.delete(obj)
    await session.commit()
    return {"ok": True}


@router.get("/summary")
async def assets_summary(session: AsyncSession = Depends(get_session)):
    """物品资产汇总。"""
    rows = list(await session.scalars(
        select(Asset).where(Asset.archived == False)  # noqa: E712
    ))

    by_category: dict[str, dict] = {}
    total_purchase = 0.0
    total_current = 0.0
    by_condition: dict[str, dict] = {}

    for r in rows:
        c = r.category or "其他"
        cond = r.condition.value if hasattr(r.condition, "value") else str(r.condition)

        by_category.setdefault(c, {"count": 0, "purchase": 0.0, "current": 0.0})
        by_category[c]["count"] += 1
        by_category[c]["purchase"] += r.purchase_price
        by_category[c]["current"] += r.current_value

        by_condition.setdefault(cond, {"count": 0, "purchase": 0.0, "current": 0.0})
        by_condition[cond]["count"] += 1
        by_condition[cond]["purchase"] += r.purchase_price
        by_condition[cond]["current"] += r.current_value

        total_purchase += r.purchase_price
        total_current += r.current_value

    return {
        "total_count": len(rows),
        "total_purchase": round(total_purchase, 2),
        "total_current": round(total_current, 2),
        "total_depreciation": round(total_purchase - total_current, 2),
        "by_category": {k: {
            "count": v["count"],
            "purchase": round(v["purchase"], 2),
            "current": round(v["current"], 2),
            "depreciation": round(v["purchase"] - v["current"], 2),
        } for k, v in by_category.items()},
        "by_condition": {k: {
            "count": v["count"],
            "purchase": round(v["purchase"], 2),
            "current": round(v["current"], 2),
        } for k, v in by_condition.items()},
    }