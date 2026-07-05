"""账单导入路由。"""
from __future__ import annotations

from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..services.bill_import import parse_csv, parse_xlsx, import_parsed_rows

router = APIRouter(prefix="/api/import", tags=["账单导入"])


@router.post("")
async def import_bill(
    file: UploadFile = File(...),
    source: str = Form(...),  # 微信 / 支付宝 / 京东
    session: AsyncSession = Depends(get_session),
):
    if source not in ("微信", "支付宝", "京东"):
        raise HTTPException(400, "source 必须是 微信 / 支付宝 / 京东")

    content = await file.read()
    if not content:
        raise HTTPException(400, "文件为空")

    filename = (file.filename or "").lower()

    try:
        if filename.endswith(".xlsx"):
            rows = parse_xlsx(content, source)
        elif filename.endswith(".csv") or filename.endswith(".txt"):
            rows = parse_csv(content, source)
        else:
            # 尝试检测：xlsx 文件头是 PK
            if content[:2] == b"PK":
                rows = parse_xlsx(content, source)
            else:
                rows = parse_csv(content, source)
    except ValueError as e:
        raise HTTPException(400, str(e))
    except Exception as e:
        raise HTTPException(400, f"解析失败: {str(e)}")

    result = await import_parsed_rows(rows, session)
    return result