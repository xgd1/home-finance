"""分类 schemas。"""
from __future__ import annotations

from pydantic import BaseModel
from ..models.category import CategoryKind


class CategoryBase(BaseModel):
    name: str
    kind: CategoryKind


class CategoryCreate(CategoryBase):
    pass


class CategoryOut(CategoryBase):
    id: int

    class Config:
        from_attributes = True