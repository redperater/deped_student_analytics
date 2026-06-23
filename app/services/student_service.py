from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.school_setup import Section
from app.models.student import Student


VALID_ENROLLMENT_STATUSES = {"Enrolled", "Transferred", "Dropped", "Archived"}
VALID_SEX_VALUES = {"Male", "Female", ""}


def clean_text(value: str | None) -> str:
    return " ".join((value or "").split())


def calculate_bmi(height_cm: Decimal | float | int | None, weight_kg: Decimal | float | int | None) -> Decimal | None:
    if height_cm in (None, "") or weight_kg in (None, ""):
        return None
    height = Decimal(str(height_cm))
    weight = Decimal(str(weight_kg))
    if height <= 0 or weight <= 0:
        return None
    meters = height / Decimal("100")
    bmi = weight / (meters * meters)
    return bmi.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def create_student(
    session: Session,
    *,
    section_id: int,
    import_batch_id: int | None = None,
    lrn: str,
    last_name: str,
    first_name: str,
    middle_name: str = "",
    suffix: str = "",
    sex: str = "",
    birthdate: date | None = None,
    grade_level: str = "",
    enrollment_status: str = "Enrolled",
    height_cm: Decimal | float | int | None = None,
    weight_kg: Decimal | float | int | None = None,
    address: str = "",
    guardian_name: str = "",
    guardian_contact: str = "",
    notes: str = "",
) -> Student:
    section = session.get(Section, section_id)
    if section is None or section.is_archived:
        raise ValueError("Section was not found.")

    lrn = clean_text(lrn)
    last_name = clean_text(last_name)
    first_name = clean_text(first_name)
    sex = clean_text(sex)
    enrollment_status = clean_text(enrollment_status) or "Enrolled"

    if not lrn:
        raise ValueError("LRN is required.")
    if not last_name or not first_name:
        raise ValueError("First name and last name are required.")
    if sex not in VALID_SEX_VALUES:
        raise ValueError("Sex must be Male or Female.")
    if enrollment_status not in VALID_ENROLLMENT_STATUSES:
        raise ValueError("Enrollment status is invalid.")

    student = Student(
        section_id=section_id,
        import_batch_id=import_batch_id,
        lrn=lrn,
        last_name=last_name,
        first_name=first_name,
        middle_name=clean_text(middle_name),
        suffix=clean_text(suffix),
        sex=sex,
        birthdate=birthdate,
        grade_level=clean_text(grade_level) or section.grade_level,
        enrollment_status=enrollment_status,
        height_cm=Decimal(str(height_cm)) if height_cm not in (None, "") else None,
        weight_kg=Decimal(str(weight_kg)) if weight_kg not in (None, "") else None,
        address=clean_text(address),
        guardian_name=clean_text(guardian_name),
        guardian_contact=clean_text(guardian_contact),
        notes=clean_text(notes),
    )
    student.bmi = calculate_bmi(student.height_cm, student.weight_kg)
    session.add(student)
    session.commit()
    session.refresh(student)
    return student


def list_students(
    session: Session,
    *,
    section_id: int | None = None,
    search: str = "",
    include_archived: bool = False,
) -> list[Student]:
    stmt = select(Student)
    if not include_archived:
        stmt = stmt.where(Student.archived_at.is_(None))
    if section_id is not None:
        stmt = stmt.where(Student.section_id == section_id)
    search = clean_text(search)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(
            (Student.lrn.like(like))
            | (Student.last_name.like(like))
            | (Student.first_name.like(like))
            | (Student.middle_name.like(like))
        )
    stmt = stmt.order_by(Student.last_name, Student.first_name)
    return list(session.scalars(stmt))


def update_student(
    session: Session,
    student_id: int,
    *,
    section_id: int,
    lrn: str,
    last_name: str,
    first_name: str,
    middle_name: str = "",
    suffix: str = "",
    sex: str = "",
    birthdate: date | None = None,
    enrollment_status: str = "Enrolled",
    height_cm: Decimal | float | int | None = None,
    weight_kg: Decimal | float | int | None = None,
    address: str = "",
    guardian_name: str = "",
    guardian_contact: str = "",
    notes: str = "",
) -> Student:
    student = session.get(Student, student_id)
    if student is None:
        raise ValueError("Student was not found.")

    section = session.get(Section, section_id)
    if section is None or section.is_archived:
        raise ValueError("Section was not found.")

    lrn = clean_text(lrn)
    last_name = clean_text(last_name)
    first_name = clean_text(first_name)
    sex = clean_text(sex)
    enrollment_status = clean_text(enrollment_status) or "Enrolled"

    if not lrn:
        raise ValueError("LRN is required.")
    if not last_name or not first_name:
        raise ValueError("First name and last name are required.")
    if sex not in VALID_SEX_VALUES:
        raise ValueError("Sex must be Male or Female.")
    if enrollment_status not in VALID_ENROLLMENT_STATUSES:
        raise ValueError("Enrollment status is invalid.")

    duplicate = session.scalar(
        select(Student).where(
            Student.section_id == section_id,
            Student.lrn == lrn,
            Student.id != student_id,
            Student.archived_at.is_(None),
        )
    )
    if duplicate is not None:
        raise ValueError("LRN already exists in this section.")

    student.section_id = section_id
    student.lrn = lrn
    student.last_name = last_name
    student.first_name = first_name
    student.middle_name = clean_text(middle_name)
    student.suffix = clean_text(suffix)
    student.sex = sex
    student.birthdate = birthdate
    student.grade_level = section.grade_level
    student.enrollment_status = enrollment_status
    student.height_cm = Decimal(str(height_cm)) if height_cm not in (None, "") else None
    student.weight_kg = Decimal(str(weight_kg)) if weight_kg not in (None, "") else None
    student.bmi = calculate_bmi(student.height_cm, student.weight_kg)
    student.address = clean_text(address)
    student.guardian_name = clean_text(guardian_name)
    student.guardian_contact = clean_text(guardian_contact)
    student.notes = clean_text(notes)

    session.commit()
    session.refresh(student)
    return student


def archive_student(session: Session, student_id: int) -> Student:
    student = session.get(Student, student_id)
    if student is None:
        raise ValueError("Student was not found.")
    student.archived_at = datetime.now()
    session.commit()
    session.refresh(student)
    return student


def restore_student(session: Session, student_id: int) -> Student:
    student = session.get(Student, student_id)
    if student is None:
        raise ValueError("Student was not found.")
    student.archived_at = None
    session.commit()
    session.refresh(student)
    return student
