"""收支分类模型。"""
from __future__ import annotations

import enum
from sqlalchemy import String, Integer, Enum, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from . import Base


class CategoryKind(str, enum.Enum):
    expense = "支出"
    income = "收入"


class Category(Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("name", "kind", name="uq_category_name_kind"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(50), nullable=False)
    kind: Mapped[CategoryKind] = mapped_column(Enum(CategoryKind), nullable=False)

    def __repr__(self) -> str:
        return f"<Category {self.name} ({self.kind.value})>"