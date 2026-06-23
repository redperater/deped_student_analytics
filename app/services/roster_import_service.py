from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from io import BytesIO
from typing import Any

from openpyxl import load_workbook
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.school_setup import Section
from app.models.student import Student
from app.models.import_history import ImportBatch
from app.services.student_service import (
    VALID_ENROLLMENT_STATUSES,
    VALID_SEX_VALUES,
    calculate_bmi,
    clean_text,
    create_student,
)


EXPECTED_HEADERS = [
    "LRN",
    "Last Name",
    "First Name",
    "Middle Name",
    "Suffix",
    "Sex",
    "Birthdate",
    "Age",
    "Grade Level",
    "Section",
    "Height cm",
    "Weight kg",
    "BMI",
    "Address",
    "Guardian Name",
    "Guardian Contact",
    "Enrollment Status",
    "Notes",
]


@dataclass
class RowError:
    row_number: int
    field: str
    message: str


@dataclass
class ParsedStudentRow:
    row_number: int
    section_id: int
    lrn: str
    last_name: str
    first_name: str
    middle_name: str = ""
    suffix: str = ""
    sex: str = ""
    birthdate: date | None = None
    grade_level: str = ""
    enrollment_status: str = "Enrolled"
    height_cm: Decimal | None = None
    weight_kg: Decimal | None = None
    bmi: Decimal | None = None
    address: str = ""
    guardian_name: str = ""
    guardian_contact: str = ""
    notes: str = ""


@dataclass
class RosterImportPreview:
    accepted_rows: list[ParsedStudentRow] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)
    ignored_blank_rows: int = 0

    @property
    def has_errors(self) -> bool:
        return bool(self.errors)


def parse_roster_workbook(session: Session, content: bytes) -> RosterImportPreview:
    workbook = load_workbook(BytesIO(content), data_only=False)
    if "Student Roster" not in workbook.sheetnames:
        return RosterImportPreview(errors=[RowError(1, "Workbook", "Student Roster sheet is missing.")])

    sheet = workbook["Student Roster"]
    headers = [clean_text(sheet.cell(row=1, column=col).value) for col in range(1, len(EXPECTED_HEADERS) + 1)]
    if headers != EXPECTED_HEADERS:
        return RosterImportPreview(errors=[RowError(1, "Headers", "Template headers do not match the expected roster template.")])

    section_map = _section_map(session)
    existing_lrns = _existing_lrn_pairs(session)
    preview = RosterImportPreview()
    seen_lrns: set[tuple[int, str]] = set()

    last_teacher_row = _last_teacher_data_row(sheet)
    for row_number in range(2, last_teacher_row + 1):
        values = {header: sheet.cell(row=row_number, column=index).value for index, header in enumerate(EXPECTED_HEADERS, start=1)}
        if _is_blank_row(values):
            preview.ignored_blank_rows += 1
            continue

        row_errors: list[RowError] = []
        parsed = _parse_row(row_number, values, section_map, row_errors)
        if parsed is not None:
            lrn_key = (parsed.section_id, parsed.lrn)
            if lrn_key in existing_lrns:
                row_errors.append(RowError(row_number, "LRN", "LRN already exists in this section."))
            if lrn_key in seen_lrns:
                row_errors.append(RowError(row_number, "LRN", "Duplicate LRN within this import file."))
            seen_lrns.add(lrn_key)

        if row_errors:
            preview.errors.extend(row_errors)
        elif parsed is not None:
            preview.accepted_rows.append(parsed)

    return preview


def import_preview_rows(
    session: Session,
    rows: list[ParsedStudentRow],
    *,
    filename: str = "",
    error_count: int = 0,
    ignored_blank_count: int = 0,
) -> tuple[ImportBatch, list[Student]]:
    batch = ImportBatch(
        filename=clean_text(filename),
        status="Imported",
        accepted_count=len(rows),
        error_count=error_count,
        ignored_blank_count=ignored_blank_count,
    )
    session.add(batch)
    session.commit()
    session.refresh(batch)

    imported: list[Student] = []
    for row in rows:
        student = create_student(
            session,
            section_id=row.section_id,
            import_batch_id=batch.id,
            lrn=row.lrn,
            last_name=row.last_name,
            first_name=row.first_name,
            middle_name=row.middle_name,
            suffix=row.suffix,
            sex=row.sex,
            birthdate=row.birthdate,
            grade_level=row.grade_level,
            enrollment_status=row.enrollment_status,
            height_cm=row.height_cm,
            weight_kg=row.weight_kg,
            address=row.address,
            guardian_name=row.guardian_name,
            guardian_contact=row.guardian_contact,
            notes=row.notes,
        )
        imported.append(student)
    return batch, imported


def _section_map(session: Session) -> dict[str, Section]:
    sections = session.scalars(select(Section).where(Section.archived_at.is_(None))).all()
    return {f"{section.grade_level} - {section.name}": section for section in sections}


def _existing_lrn_pairs(session: Session) -> set[tuple[int, str]]:
    return set(session.execute(select(Student.section_id, Student.lrn).where(Student.archived_at.is_(None))).all())


def _is_blank_row(values: dict[str, Any]) -> bool:
    return all(values[field] in (None, "") or clean_text(values[field]) == "" for field in _teacher_entered_fields())


def _last_teacher_data_row(sheet) -> int:
    last_row = 1
    header_indexes = {header: index for index, header in enumerate(EXPECTED_HEADERS, start=1)}
    for row_number in range(2, sheet.max_row + 1):
        has_teacher_data = any(
            sheet.cell(row=row_number, column=header_indexes[field]).value not in (None, "")
            and clean_text(sheet.cell(row=row_number, column=header_indexes[field]).value) != ""
            for field in _teacher_entered_fields()
        )
        if has_teacher_data:
            last_row = row_number
    return last_row


def _teacher_entered_fields() -> list[str]:
    return [
        "LRN",
        "Last Name",
        "First Name",
        "Middle Name",
        "Suffix",
        "Sex",
        "Birthdate",
        "Grade Level",
        "Section",
        "Height cm",
        "Weight kg",
        "Address",
        "Guardian Name",
        "Guardian Contact",
        "Enrollment Status",
        "Notes",
    ]


def _parse_row(
    row_number: int,
    values: dict[str, Any],
    section_map: dict[str, Section],
    errors: list[RowError],
) -> ParsedStudentRow | None:
    lrn = clean_text(values["LRN"])
    last_name = clean_text(values["Last Name"])
    first_name = clean_text(values["First Name"])
    section_label = clean_text(values["Section"])
    grade_level = clean_text(values["Grade Level"])
    enrollment_status = clean_text(values["Enrollment Status"]) or "Enrolled"
    sex = clean_text(values["Sex"])

    _require(row_number, "LRN", lrn, errors)
    _require(row_number, "Last Name", last_name, errors)
    _require(row_number, "First Name", first_name, errors)
    _require(row_number, "Grade Level", grade_level, errors)
    _require(row_number, "Section", section_label, errors)
    _require(row_number, "Enrollment Status", enrollment_status, errors)

    section = section_map.get(section_label)
    if section_label and section is None:
        errors.append(RowError(row_number, "Section", "Section does not match app setup."))
    if sex not in VALID_SEX_VALUES:
        errors.append(RowError(row_number, "Sex", "Sex must be Female, Male, or blank."))
    if enrollment_status not in VALID_ENROLLMENT_STATUSES:
        errors.append(RowError(row_number, "Enrollment Status", "Enrollment status is invalid."))

    birthdate = _parse_date(row_number, "Birthdate", values["Birthdate"], errors)
    height_cm = _parse_positive_decimal(row_number, "Height cm", values["Height cm"], errors)
    weight_kg = _parse_positive_decimal(row_number, "Weight kg", values["Weight kg"], errors)

    if errors:
        return None

    assert section is not None
    return ParsedStudentRow(
        row_number=row_number,
        section_id=section.id,
        lrn=lrn,
        last_name=last_name,
        first_name=first_name,
        middle_name=clean_text(values["Middle Name"]),
        suffix=clean_text(values["Suffix"]),
        sex=sex,
        birthdate=birthdate,
        grade_level=grade_level,
        enrollment_status=enrollment_status,
        height_cm=height_cm,
        weight_kg=weight_kg,
        bmi=calculate_bmi(height_cm, weight_kg),
        address=clean_text(values["Address"]),
        guardian_name=clean_text(values["Guardian Name"]),
        guardian_contact=clean_text(values["Guardian Contact"]),
        notes=clean_text(values["Notes"]),
    )


def _require(row_number: int, field: str, value: str, errors: list[RowError]) -> None:
    if not value:
        errors.append(RowError(row_number, field, f"{field} is required."))


def _parse_date(row_number: int, field: str, value: Any, errors: list[RowError]) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        try:
            return datetime.strptime(value.strip(), "%Y-%m-%d").date()
        except ValueError:
            errors.append(RowError(row_number, field, "Use date format yyyy-mm-dd."))
            return None
    errors.append(RowError(row_number, field, "Use a valid date."))
    return None


def _parse_positive_decimal(row_number: int, field: str, value: Any, errors: list[RowError]) -> Decimal | None:
    if value in (None, ""):
        return None
    try:
        parsed = Decimal(str(value))
    except (InvalidOperation, ValueError):
        errors.append(RowError(row_number, field, f"{field} must be a number."))
        return None
    if parsed <= 0:
        errors.append(RowError(row_number, field, f"{field} must be greater than zero."))
        return None
    return parsed
