from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.attendance import AttendanceRecord
from app.models.school_setup import Section
from app.models.student import Student
from app.services.student_service import clean_text


ATTENDANCE_STATUSES = ("Present", "Absent", "Late", "Excused")


@dataclass(frozen=True)
class AttendanceRow:
    student: Student
    record: AttendanceRecord | None

    @property
    def status(self) -> str:
        return self.record.status if self.record is not None else ""

    @property
    def remarks(self) -> str:
        return self.record.remarks if self.record is not None else ""


@dataclass(frozen=True)
class AttendanceDay:
    section: Section
    attendance_date: date
    rows: list[AttendanceRow]


@dataclass(frozen=True)
class AttendanceSummary:
    total_students: int
    marked: int
    present: int
    late: int
    absent: int
    excused: int
    unmarked: int
    attendance_rate: int


@dataclass(frozen=True)
class LearnerAttendanceReportRow:
    student: Student
    present: int
    late: int
    absent: int
    excused: int
    marked: int
    unmarked: int
    attendance_rate: int


@dataclass(frozen=True)
class AttendanceRangeReport:
    section: Section
    starts_on: date
    ends_on: date
    date_count: int
    summary: AttendanceSummary
    rows: list[LearnerAttendanceReportRow]


def _validate_section_student(session: Session, *, section_id: int, student_id: int) -> Student:
    section = session.get(Section, section_id)
    if section is None or section.is_archived:
        raise ValueError("Section was not found.")

    student = session.get(Student, student_id)
    if student is None or student.is_archived or student.section_id != section_id:
        raise ValueError("Student was not found in this section.")
    return student


def set_attendance_record(
    session: Session,
    *,
    section_id: int,
    student_id: int,
    attendance_date: date,
    status: str,
    remarks: str = "",
) -> AttendanceRecord:
    _validate_section_student(session, section_id=section_id, student_id=student_id)
    status = clean_text(status)
    if status not in ATTENDANCE_STATUSES:
        raise ValueError("Attendance status is invalid.")

    record = session.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.student_id == student_id,
            AttendanceRecord.attendance_date == attendance_date,
        )
    )
    if record is None:
        record = AttendanceRecord(
            section_id=section_id,
            student_id=student_id,
            attendance_date=attendance_date,
            status=status,
            remarks=clean_text(remarks),
        )
        session.add(record)
    else:
        record.section_id = section_id
        record.status = status
        record.remarks = clean_text(remarks)

    session.commit()
    session.refresh(record)
    return record


def build_attendance_day(session: Session, *, section_id: int, attendance_date: date) -> AttendanceDay:
    section = session.get(Section, section_id)
    if section is None or section.is_archived:
        raise ValueError("Section was not found.")

    students = list(
        session.scalars(
            select(Student)
            .where(Student.section_id == section_id, Student.archived_at.is_(None))
            .order_by(Student.last_name, Student.first_name)
        )
    )
    records = list(
        session.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.section_id == section_id,
                AttendanceRecord.attendance_date == attendance_date,
            )
        )
    )
    by_student_id = {record.student_id: record for record in records}
    return AttendanceDay(
        section=section,
        attendance_date=attendance_date,
        rows=[AttendanceRow(student=student, record=by_student_id.get(student.id)) for student in students],
    )


def summarize_attendance_day(day: AttendanceDay) -> AttendanceSummary:
    counts = {status: 0 for status in ATTENDANCE_STATUSES}
    for row in day.rows:
        if row.status:
            counts[row.status] += 1

    marked = sum(counts.values())
    attended = counts["Present"] + counts["Late"]
    attendance_rate = round((attended / marked) * 100) if marked else 0
    total_students = len(day.rows)
    return AttendanceSummary(
        total_students=total_students,
        marked=marked,
        present=counts["Present"],
        late=counts["Late"],
        absent=counts["Absent"],
        excused=counts["Excused"],
        unmarked=total_students - marked,
        attendance_rate=attendance_rate,
    )


def build_attendance_range_report(
    session: Session,
    *,
    section_id: int,
    starts_on: date,
    ends_on: date,
) -> AttendanceRangeReport:
    if starts_on > ends_on:
        raise ValueError("Start date cannot be after end date.")

    section = session.get(Section, section_id)
    if section is None or section.is_archived:
        raise ValueError("Section was not found.")

    students = list(
        session.scalars(
            select(Student)
            .where(Student.section_id == section_id, Student.archived_at.is_(None))
            .order_by(Student.last_name, Student.first_name)
        )
    )
    records = list(
        session.scalars(
            select(AttendanceRecord).where(
                AttendanceRecord.section_id == section_id,
                AttendanceRecord.attendance_date >= starts_on,
                AttendanceRecord.attendance_date <= ends_on,
            )
        )
    )
    date_count = len({record.attendance_date for record in records})
    by_student_id = {
        student.id: {status: 0 for status in ATTENDANCE_STATUSES}
        for student in students
    }
    for record in records:
        if record.student_id in by_student_id and record.status in ATTENDANCE_STATUSES:
            by_student_id[record.student_id][record.status] += 1

    rows: list[LearnerAttendanceReportRow] = []
    for student in students:
        counts = by_student_id[student.id]
        marked = sum(counts.values())
        attended = counts["Present"] + counts["Late"]
        rows.append(
            LearnerAttendanceReportRow(
                student=student,
                present=counts["Present"],
                late=counts["Late"],
                absent=counts["Absent"],
                excused=counts["Excused"],
                marked=marked,
                unmarked=max(date_count - marked, 0),
                attendance_rate=round((attended / marked) * 100) if marked else 0,
            )
        )

    summary_counts = {status: sum(row.__dict__[status.lower()] for row in rows) for status in ATTENDANCE_STATUSES}
    marked = sum(summary_counts.values())
    attended = summary_counts["Present"] + summary_counts["Late"]
    summary = AttendanceSummary(
        total_students=len(students),
        marked=marked,
        present=summary_counts["Present"],
        late=summary_counts["Late"],
        absent=summary_counts["Absent"],
        excused=summary_counts["Excused"],
        unmarked=sum(row.unmarked for row in rows),
        attendance_rate=round((attended / marked) * 100) if marked else 0,
    )
    return AttendanceRangeReport(
        section=section,
        starts_on=starts_on,
        ends_on=ends_on,
        date_count=date_count,
        summary=summary,
        rows=rows,
    )
