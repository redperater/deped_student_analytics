from datetime import date

import pytest

from app.database import Base, engine, SessionLocal
from app.services.school_setup_service import (
    archive_school_year,
    create_school_year,
    create_section,
    create_subject,
    create_term,
    list_active_school_years,
    set_active_school_year,
)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_school_year_can_be_created_and_marked_active():
    with SessionLocal() as session:
        school_year = create_school_year(
            session,
            name=" 2026-2027 ",
            starts_on=date(2026, 6, 1),
            ends_on=date(2027, 3, 31),
            is_active=True,
        )

    assert school_year.name == "2026-2027"
    assert school_year.is_active is True
    assert school_year.starts_on == date(2026, 6, 1)


def test_only_one_school_year_is_active():
    with SessionLocal() as session:
        first = create_school_year(session, name="2026-2027", is_active=True)
        second = create_school_year(session, name="2027-2028", is_active=True)
        session.refresh(first)

    assert first.is_active is False
    assert second.is_active is True


def test_active_school_year_can_be_changed():
    with SessionLocal() as session:
        first = create_school_year(session, name="2026-2027", is_active=True)
        second = create_school_year(session, name="2027-2028")
        updated = set_active_school_year(session, second.id)
        session.refresh(first)

    assert first.is_active is False
    assert updated.is_active is True


def test_section_subject_and_term_belong_to_school_year():
    with SessionLocal() as session:
        school_year = create_school_year(session, name="2026-2027")
        section = create_section(
            session,
            school_year_id=school_year.id,
            grade_level="Grade 3",
            name="Sampaguita",
        )
        subject = create_subject(
            session,
            school_year_id=school_year.id,
            name="Mathematics",
            code="MATH",
        )
        term = create_term(
            session,
            school_year_id=school_year.id,
            name="Quarter 1",
            order_index=1,
        )

    assert section.school_year_id == school_year.id
    assert subject.school_year_id == school_year.id
    assert term.school_year_id == school_year.id


def test_empty_setup_names_are_rejected():
    with SessionLocal() as session:
        with pytest.raises(ValueError, match="School year name is required"):
            create_school_year(session, name=" ")


def test_archived_school_year_is_not_listed_as_active():
    with SessionLocal() as session:
        school_year = create_school_year(session, name="2026-2027", is_active=True)
        archive_school_year(session, school_year.id)
        active_years = list_active_school_years(session)
        session.refresh(school_year)

    assert school_year.is_archived is True
    assert school_year.is_active is False
    assert active_years == []

