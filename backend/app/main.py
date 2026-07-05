"""FastAPI 主入口。"""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .config import get_settings
from .database import init_db
from .routers import (
    accounts, categories, transactions, debts, incomes,
    deposits, import_bill, dashboard, assets,
)


@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    yield


app = FastAPI(
    title="家庭财务系统",
    version="0.1.0",
    lifespan=lifespan,
)

_settings = get_settings()
app.add_middleware(
    CORSMiddleware,
    allow_origins=_settings.cors_origins.split(","),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# API 路由
app.include_router(accounts.router)
app.include_router(categories.router)
app.include_router(transactions.router)
app.include_router(debts.router)
app.include_router(incomes.router)
app.include_router(deposits.router)
app.include_router(import_bill.router)
app.include_router(dashboard.router)
app.include_router(assets.router)


@app.get("/api/health")
async def health():
    return {"status": "ok"}


# 前端静态文件
# Docker 部署时通过 volume 挂载到 backend/app/static
# 本地开发时从项目根的 frontend/static 读取
from pathlib import Path
_static = Path(__file__).parent / "static"
if not _static.exists():
    # __file__ = backend/app/main.py → 项目根 = .parent.parent.parent
    _static = Path(__file__).parent.parent.parent / "frontend" / "static"
if _static.exists():
    app.mount("/", StaticFiles(directory=str(_static), html=True), name="static")