from __future__ import annotations

from datetime import date

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import ArchiveMixin, TimestampMixin


class SchoolYear(TimestampMixin, ArchiveMixin, Base):
    __tablename__ = "school_years"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(40), nullable=False, unique=True)
    starts_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    sections: Mapped[list[Section]] = relationship(back_populates="school_year")
    subjects: Mapped[list[Subject]] = relationship(back_populates="school_year")
    terms: Mapped[list[Term]] = relationship(back_populates="school_year")


class Section(TimestampMixin, ArchiveMixin, Base):
    __tablename__ = "sections"
    __table_args__ = (UniqueConstraint("school_year_id", "grade_level", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_year_id: Mapped[int] = mapped_column(ForeignKey("school_years.id"), nullable=False)
    grade_level: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)

    school_year: Mapped[SchoolYear] = relationship(back_populates="sections")


class Subject(TimestampMixin, ArchiveMixin, Base):
    __tablename__ = "subjects"
    __table_args__ = (UniqueConstraint("school_year_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_year_id: Mapped[int] = mapped_column(ForeignKey("school_years.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    code: Mapped[str] = mapped_column(String(40), default="", nullable=False)

    school_year: Mapped[SchoolYear] = relationship(back_populates="subjects")


class Term(TimestampMixin, ArchiveMixin, Base):
    __tablename__ = "terms"
    __table_args__ = (UniqueConstraint("school_year_id", "name"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_year_id: Mapped[int] = mapped_column(ForeignKey("school_years.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    starts_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    school_year: Mapped[SchoolYear] = relationship(back_populates="terms")

