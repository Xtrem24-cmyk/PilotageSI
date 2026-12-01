from __future__ import annotations

from datetime import datetime

from sqlalchemy import func, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column


class TimestampMixin:
    cree_le: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    maj_le: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), onupdate=func.now()
    )
