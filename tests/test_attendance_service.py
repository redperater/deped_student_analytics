from datetime import date

import pytest

from app.database import Base, engine, SessionLocal
from app.models import attendance as attendance_models  # noqa: F401
from app.models import gradebook  # noqa: F401
from app.models import import_history  # noqa: F401
from app.models import school_setup  # noqa: F401
from app.models import student  # noqa: F401
from app.services.attendance_service import (
    build_attendance_range_report,
    build_attendance_day,
    set_attendance_record,
    summarize_attendance_day,
)
from app.services.school_setup_service import create_school_year, create_section
from app.services.student_service import create_student


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def create_attendance_fixture(session):
    school_year = create_school_year(session, name="2026-2027", is_active=True)
    section = create_section(session, school_year_id=school_year.id, grade_level="Grade 6", name="Mabini")
    ana = create_student(session, section_id=section.id, lrn="123", last_name="Santos", first_name="Ana")
    ben = create_student(session, section_id=section.id, lrn="456", last_name="Reyes", first_name="Ben")
    return section, ana, ben


def test_attendance_record_can_be_created_and_updated_for_same_student_date():
    with SessionLocal() as session:
        section, ana, _ben = create_attendance_fixture(session)
        first = set_attendance_record(
            session,
            section_id=section.id,
            student_id=ana.id,
            attendance_date=date(2026, 6, 23),
            status="Present",
            remarks="On time",
        )
        updated = set_attendance_record(
            session,
            section_id=section.id,
            student_id=ana.id,
            attendance_date=date(2026, 6, 23),
            status="Late",
            remarks="Arrived after flag ceremony",
        )
        records = session.query(attendance_models.AttendanceRecord).all()

    assert first.id == updated.id
    assert updated.status == "Late"
    assert updated.remarks == "Arrived after flag ceremony"
    assert len(records) == 1


def test_invalid_attendance_status_is_rejected():
    with SessionLocal() as session:
        section, ana, _ben = create_attendance_fixture(session)

        with pytest.raises(ValueError, match="Attendance status is invalid"):
            set_attendance_record(
                session,
                section_id=section.id,
                student_id=ana.id,
                attendance_date=date(2026, 6, 23),
                status="Maybe",
            )


def test_attendance_day_lists_all_active_students_with_existing_records():
    with SessionLocal() as session:
        section, ana, _ben = create_attendance_fixture(session)
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ana.id,
            attendance_date=date(2026, 6, 23),
            status="Present",
        )
        day = build_attendance_day(session, section_id=section.id, attendance_date=date(2026, 6, 23))

    assert [row.student.lrn for row in day.rows] == ["456", "123"]
    assert day.rows[0].record is None
    assert day.rows[0].status == ""
    assert day.rows[1].record is not None
    assert day.rows[1].status == "Present"


def test_attendance_summary_counts_marked_rows_and_rate():
    with SessionLocal() as session:
        section, ana, ben = create_attendance_fixture(session)
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ana.id,
            attendance_date=date(2026, 6, 23),
            status="Present",
        )
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ben.id,
            attendance_date=date(2026, 6, 23),
            status="Absent",
        )
        day = build_attendance_day(session, section_id=section.id, attendance_date=date(2026, 6, 23))
        summary = summarize_attendance_day(day)

    assert summary.total_students == 2
    assert summary.marked == 2
    assert summary.present == 1
    assert summary.absent == 1
    assert summary.attendance_rate == 50


def test_attendance_range_report_summarizes_section_and_learners():
    with SessionLocal() as session:
        section, ana, ben = create_attendance_fixture(session)
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ana.id,
            attendance_date=date(2026, 6, 23),
            status="Present",
        )
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ben.id,
            attendance_date=date(2026, 6, 23),
            status="Absent",
        )
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ana.id,
            attendance_date=date(2026, 6, 24),
            status="Late",
        )
        set_attendance_record(
            session,
            section_id=section.id,
            student_id=ben.id,
            attendance_date=date(2026, 6, 24),
            status="Excused",
        )
        report = build_attendance_range_report(
            session,
            section_id=section.id,
            starts_on=date(2026, 6, 23),
            ends_on=date(2026, 6, 24),
        )

    assert report.summary.marked == 4
    assert report.summary.present == 1
    assert report.summary.late == 1
    assert report.summary.absent == 1
    assert report.summary.excused == 1
    assert report.summary.attendance_rate == 50
    assert report.date_count == 2
    assert [(row.student.lrn, row.marked, row.attendance_rate) for row in report.rows] == [
        ("456", 2, 0),
        ("123", 2, 100),
    ]


def test_attendance_range_report_rejects_inverted_dates():
    with SessionLocal() as session:
        section, _ana, _ben = create_attendance_fixture(session)

        with pytest.raises(ValueError, match="Start date cannot be after end date"):
            build_attendance_range_report(
                session,
                section_id=section.id,
                starts_on=date(2026, 6, 24),
                ends_on=date(2026, 6, 23),
            )
