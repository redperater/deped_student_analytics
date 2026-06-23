from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import Date, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import ArchiveMixin, TimestampMixin
from app.models.school_setup import Section


class Student(TimestampMixin, ArchiveMixin, Base):
    __tablename__ = "students"
    __table_args__ = (UniqueConstraint("section_id", "lrn"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id"), nullable=False)
    import_batch_id: Mapped[int | None] = mapped_column(ForeignKey("import_batches.id"), nullable=True)
    lrn: Mapped[str] = mapped_column(String(20), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[str] = mapped_column(String(100), default="", nullable=False)
    suffix: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    sex: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    birthdate: Mapped[date | None] = mapped_column(Date, nullable=True)
    grade_level: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    enrollment_status: Mapped[str] = mapped_column(String(40), default="Enrolled", nullable=False)
    height_cm: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    bmi: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    address: Mapped[str] = mapped_column(Text, default="", nullable=False)
    guardian_name: Mapped[str] = mapped_column(String(160), default="", nullable=False)
    guardian_contact: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    section: Mapped[Section] = relationship()

    @property
    def full_name(self) -> str:
        parts = [self.last_name + ",", self.first_name, self.middle_name, self.suffix]
        return " ".join(part for part in parts if part).strip()
