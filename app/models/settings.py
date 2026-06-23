from __future__ import annotations

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.mixins import TimestampMixin


class AppSettings(TimestampMixin, Base):
    __tablename__ = "app_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    school_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    teacher_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    active_school_year: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    first_run_complete: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

