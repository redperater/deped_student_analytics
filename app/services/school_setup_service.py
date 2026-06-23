from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.school_setup import SchoolYear, Section, Subject, Term


def _clean(value: str) -> str:
    return " ".join((value or "").split())


def create_school_year(
    session: Session,
    *,
    name: str,
    starts_on: date | None = None,
    ends_on: date | None = None,
    is_active: bool = False,
) -> SchoolYear:
    name = _clean(name)
    if not name:
        raise ValueError("School year name is required.")

    if is_active:
        session.query(SchoolYear).update({SchoolYear.is_active: False})

    school_year = SchoolYear(name=name, starts_on=starts_on, ends_on=ends_on, is_active=is_active)
    session.add(school_year)
    session.commit()
    session.refresh(school_year)
    return school_year


def set_active_school_year(session: Session, school_year_id: int) -> SchoolYear:
    school_year = session.get(SchoolYear, school_year_id)
    if school_year is None or school_year.is_archived:
        raise ValueError("School year was not found.")

    session.query(SchoolYear).update({SchoolYear.is_active: False})
    school_year.is_active = True
    session.commit()
    session.refresh(school_year)
    return school_year


def create_section(session: Session, *, school_year_id: int, grade_level: str, name: str) -> Section:
    if session.get(SchoolYear, school_year_id) is None:
        raise ValueError("School year was not found.")
    grade_level = _clean(grade_level)
    name = _clean(name)
    if not grade_level or not name:
        raise ValueError("Grade level and section name are required.")

    section = Section(school_year_id=school_year_id, grade_level=grade_level, name=name)
    session.add(section)
    session.commit()
    session.refresh(section)
    return section


def create_subject(session: Session, *, school_year_id: int, name: str, code: str = "") -> Subject:
    if session.get(SchoolYear, school_year_id) is None:
        raise ValueError("School year was not found.")
    name = _clean(name)
    if not name:
        raise ValueError("Subject name is required.")

    subject = Subject(school_year_id=school_year_id, name=name, code=_clean(code))
    session.add(subject)
    session.commit()
    session.refresh(subject)
    return subject


def create_term(
    session: Session,
    *,
    school_year_id: int,
    name: str,
    order_index: int,
    starts_on: date | None = None,
    ends_on: date | None = None,
) -> Term:
    if session.get(SchoolYear, school_year_id) is None:
        raise ValueError("School year was not found.")
    name = _clean(name)
    if not name:
        raise ValueError("Term name is required.")
    if order_index < 1:
        raise ValueError("Term order must be 1 or greater.")

    term = Term(
        school_year_id=school_year_id,
        name=name,
        order_index=order_index,
        starts_on=starts_on,
        ends_on=ends_on,
    )
    session.add(term)
    session.commit()
    session.refresh(term)
    return term


def archive_school_year(session: Session, school_year_id: int) -> SchoolYear:
    school_year = session.get(SchoolYear, school_year_id)
    if school_year is None:
        raise ValueError("School year was not found.")
    school_year.archived_at = datetime.now()
    if school_year.is_active:
        school_year.is_active = False
    session.commit()
    session.refresh(school_year)
    return school_year


def list_active_school_years(session: Session) -> list[SchoolYear]:
    return list(
        session.scalars(
            select(SchoolYear).where(SchoolYear.archived_at.is_(None)).order_by(SchoolYear.name)
        )
    )

