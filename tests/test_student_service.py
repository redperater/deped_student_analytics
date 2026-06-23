from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy.exc import IntegrityError

from app.database import Base, engine, SessionLocal
from app.models import import_history  # noqa: F401
from app.services.school_setup_service import create_school_year, create_section
from app.services.student_service import (
    archive_student,
    calculate_bmi,
    create_student,
    list_students,
    restore_student,
    update_student,
)


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def create_section_fixture(session):
    school_year = create_school_year(session, name="2026-2027", is_active=True)
    return create_section(
        session,
        school_year_id=school_year.id,
        grade_level="Grade 3",
        name="Sampaguita",
    )


def test_bmi_is_calculated_from_height_and_weight():
    assert calculate_bmi(120, 30) == Decimal("20.83")


def test_student_can_be_created_with_profile_fields():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        student = create_student(
            session,
            section_id=section.id,
            lrn=" 123456789012 ",
            last_name="Santos",
            first_name="Ana",
            middle_name="Reyes",
            sex="Female",
            birthdate=date(2017, 5, 10),
            height_cm=120,
            weight_kg=30,
            guardian_name="Maria Santos",
            guardian_contact="09171234567",
        )

    assert student.lrn == "123456789012"
    assert student.full_name == "Santos, Ana Reyes"
    assert student.grade_level == "Grade 3"
    assert student.bmi == Decimal("20.83")


def test_duplicate_lrn_is_rejected_within_same_section():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        create_student(session, section_id=section.id, lrn="123", last_name="One", first_name="Learner")
        with pytest.raises(IntegrityError):
            create_student(session, section_id=section.id, lrn="123", last_name="Two", first_name="Learner")


def test_student_list_can_search_by_name_or_lrn():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        create_student(session, section_id=section.id, lrn="111", last_name="Santos", first_name="Ana")
        create_student(session, section_id=section.id, lrn="222", last_name="Dela Cruz", first_name="Ben")
        results = list_students(session, search="Ana")
        lrn_results = list_students(session, search="222")

    assert [student.lrn for student in results] == ["111"]
    assert [student.last_name for student in lrn_results] == ["Dela Cruz"]


def test_student_can_be_archived_and_restored():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        student = create_student(session, section_id=section.id, lrn="123", last_name="Santos", first_name="Ana")
        archive_student(session, student.id)
        active_students = list_students(session)
        archived_students = list_students(session, include_archived=True)
        restore_student(session, student.id)
        restored_students = list_students(session)

    assert active_students == []
    assert [student.id for student in archived_students] == [student.id]
    assert [student.id for student in restored_students] == [student.id]


def test_student_profile_can_be_updated():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        student = create_student(session, section_id=section.id, lrn="123", last_name="Santos", first_name="Ana")
        updated = update_student(
            session,
            student.id,
            section_id=section.id,
            lrn=" 123456789999 ",
            last_name="Reyes",
            first_name="Anna",
            middle_name="Mae",
            sex="Female",
            birthdate=date(2016, 4, 2),
            enrollment_status="Transferred",
            height_cm=130,
            weight_kg=32,
            address="Updated address",
            guardian_name="Lina Reyes",
            guardian_contact="09991234567",
            notes="Needs follow-up",
        )

    assert updated.lrn == "123456789999"
    assert updated.full_name == "Reyes, Anna Mae"
    assert updated.enrollment_status == "Transferred"
    assert updated.bmi == Decimal("18.93")
    assert updated.guardian_name == "Lina Reyes"


def test_student_update_rejects_duplicate_lrn_in_target_section():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        first = create_student(session, section_id=section.id, lrn="111", last_name="Santos", first_name="Ana")
        second = create_student(session, section_id=section.id, lrn="222", last_name="Reyes", first_name="Ben")

        with pytest.raises(ValueError, match="LRN already exists in this section"):
            update_student(
                session,
                second.id,
                section_id=section.id,
                lrn=first.lrn,
                last_name=second.last_name,
                first_name=second.first_name,
            )


def test_required_student_fields_are_validated():
    with SessionLocal() as session:
        section = create_section_fixture(session)
        with pytest.raises(ValueError, match="LRN is required"):
            create_student(session, section_id=section.id, lrn=" ", last_name="Santos", first_name="Ana")
        with pytest.raises(ValueError, match="First name and last name are required"):
            create_student(session, section_id=section.id, lrn="123", last_name="", first_name="Ana")
