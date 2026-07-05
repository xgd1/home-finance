"""SQLAlchemy ORM 模型。"""
from __future__ import annotations

from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


from .account import Account, Installment  # noqa: E402, F401
from .category import Category  # noqa: E402, F401
from .transaction import Transaction  # noqa: E402, F401
from .debt import Debt  # noqa: E402, F401
from .income import Income  # noqa: E402, F401
from .asset import Asset  # noqa: E402, F401
from .deposit import Deposit  # noqa: E402, F401