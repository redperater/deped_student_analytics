from __future__ import annotations

from decimal import Decimal

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.mixins import TimestampMixin
from app.models.school_setup import SchoolYear, Section, Subject, Term
from app.models.student import Student


class Gradebook(TimestampMixin, Base):
    __tablename__ = "gradebooks"
    __table_args__ = (UniqueConstraint("school_year_id", "section_id", "subject_id", "term_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    school_year_id: Mapped[int] = mapped_column(ForeignKey("school_years.id"), nullable=False)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id"), nullable=False)
    subject_id: Mapped[int] = mapped_column(ForeignKey("subjects.id"), nullable=False)
    term_id: Mapped[int] = mapped_column(ForeignKey("terms.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(40), default="Open", nullable=False)

    school_year: Mapped[SchoolYear] = relationship()
    section: Mapped[Section] = relationship()
    subject: Mapped[Subject] = relationship()
    term: Mapped[Term] = relationship()
    assessments: Mapped[list[Assessment]] = relationship(back_populates="gradebook", order_by="Assessment.sort_order")


class Assessment(TimestampMixin, Base):
    __tablename__ = "assessments"
    __table_args__ = (UniqueConstraint("gradebook_id", "title"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    gradebook_id: Mapped[int] = mapped_column(ForeignKey("gradebooks.id"), nullable=False)
    title: Mapped[str] = mapped_column(String(120), nullable=False)
    component: Mapped[str] = mapped_column(String(40), nullable=False)
    max_score: Mapped[Decimal] = mapped_column(Numeric(7, 2), nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    is_locked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    gradebook: Mapped[Gradebook] = relationship(back_populates="assessments")


class GradePolicy(TimestampMixin, Base):
    __tablename__ = "grade_policies"
    __table_args__ = (UniqueConstraint("gradebook_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    gradebook_id: Mapped[int] = mapped_column(ForeignKey("gradebooks.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(120), default="Default grade policy", nullable=False)
    written_work_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("30.00"), nullable=False)
    performance_task_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("50.00"), nullable=False)
    quarterly_assessment_weight: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=Decimal("20.00"), nullable=False)

    gradebook: Mapped[Gradebook] = relationship()


class Score(TimestampMixin, Base):
    __tablename__ = "scores"
    __table_args__ = (UniqueConstraint("assessment_id", "student_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    assessment_id: Mapped[int] = mapped_column(ForeignKey("assessments.id"), nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("students.id"), nullable=False)
    score: Mapped[Decimal | None] = mapped_column(Numeric(7, 2), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="valid", nullable=False)

    assessment: Mapped[Assessment] = relationship()
    student: Mapped[Student] = relationship()


class GradeEvent(TimestampMixin, Base):
    __tablename__ = "grade_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    gradebook_id: Mapped[int] = mapped_column(ForeignKey("gradebooks.id"), nullable=False)
    assessment_id: Mapped[int | None] = mapped_column(ForeignKey("assessments.id"), nullable=True)
    student_id: Mapped[int | None] = mapped_column(ForeignKey("students.id"), nullable=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    message: Mapped[str] = mapped_column(Text, default="", nullable=False)

    gradebook: Mapped[Gradebook] = relationship()
    assessment: Mapped[Assessment | None] = relationship()
    student: Mapped[Student | None] = relationship()
