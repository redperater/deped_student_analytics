from io import BytesIO

from openpyxl import load_workbook

from app.database import Base, engine, SessionLocal
from app.services.roster_import_service import parse_roster_workbook
from app.services.roster_import_service import import_preview_rows
from app.services.roster_template_service import build_student_roster_template
from app.services.school_setup_service import create_school_year, create_section
from app.services.student_service import create_student


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def build_workbook_bytes(session, row_updates=None):
    content = build_student_roster_template(session)
    workbook = load_workbook(BytesIO(content), data_only=False)
    sheet = workbook["Student Roster"]
    if row_updates:
        for cell, value in row_updates.items():
            sheet[cell] = value
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def create_setup(session):
    school_year = create_school_year(session, name="2026-2027", is_active=True)
    return create_section(session, school_year_id=school_year.id, grade_level="Grade 3", name="Sampaguita")


def test_valid_roster_template_row_is_accepted():
    with SessionLocal() as session:
        section = create_setup(session)
        content = build_workbook_bytes(session)
        preview = parse_roster_workbook(session, content)

    assert preview.errors == []
    assert len(preview.accepted_rows) == 1
    row = preview.accepted_rows[0]
    assert row.section_id == section.id
    assert row.lrn == "123456789012"
    assert row.bmi == row.bmi.quantize(row.bmi)


def test_blank_rows_are_ignored():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(
            session,
            {
                "A2": None,
                "B2": None,
                "C2": None,
                "D2": None,
                "E2": None,
                "F2": None,
                "G2": None,
                "I2": None,
                "J2": None,
                "K2": None,
                "L2": None,
                "N2": None,
                "O2": None,
                "P2": None,
                "Q2": None,
                "R2": None,
                "A3": "987654321098",
                "B3": "Reyes",
                "C3": "Ben",
                "I3": "Grade 3",
                "J3": "Grade 3 - Sampaguita",
                "Q3": "Enrolled",
            },
        )
        preview = parse_roster_workbook(session, content)

    assert [row.lrn for row in preview.accepted_rows] == ["987654321098"]
    assert preview.errors == []
    assert preview.ignored_blank_rows == 1


def test_trailing_formula_rows_are_not_counted_as_ignored_blanks():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(session)
        preview = parse_roster_workbook(session, content)

    assert len(preview.accepted_rows) == 1
    assert preview.errors == []
    assert preview.ignored_blank_rows == 0


def test_missing_required_fields_report_row_level_errors():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(session, {"A2": None, "B2": None})
        preview = parse_roster_workbook(session, content)

    assert [(error.row_number, error.field) for error in preview.errors] == [(2, "LRN"), (2, "Last Name")]
    assert preview.accepted_rows == []


def test_unknown_section_is_reported():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(session, {"J2": "Grade 3 - Unknown"})
        preview = parse_roster_workbook(session, content)

    assert [(error.row_number, error.field, error.message) for error in preview.errors] == [
        (2, "Section", "Section does not match app setup.")
    ]


def test_invalid_height_and_weight_are_reported():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(session, {"K2": -1, "L2": "heavy"})
        preview = parse_roster_workbook(session, content)

    assert (2, "Height cm", "Height cm must be greater than zero.") in [
        (error.row_number, error.field, error.message) for error in preview.errors
    ]
    assert (2, "Weight kg", "Weight kg must be a number.") in [
        (error.row_number, error.field, error.message) for error in preview.errors
    ]


def test_existing_lrn_in_same_section_is_reported():
    with SessionLocal() as session:
        section = create_setup(session)
        create_student(session, section_id=section.id, lrn="123456789012", last_name="Existing", first_name="Learner")
        content = build_workbook_bytes(session)
        preview = parse_roster_workbook(session, content)

    assert [(error.row_number, error.field, error.message) for error in preview.errors] == [
        (2, "LRN", "LRN already exists in this section.")
    ]


def test_duplicate_lrn_inside_import_file_is_reported():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(
            session,
            {
                "A3": "123456789012",
                "B3": "Reyes",
                "C3": "Ben",
                "I3": "Grade 3",
                "J3": "Grade 3 - Sampaguita",
                "Q3": "Enrolled",
            },
        )
        preview = parse_roster_workbook(session, content)

    assert len(preview.accepted_rows) == 1
    assert [(error.row_number, error.field, error.message) for error in preview.errors] == [
        (3, "LRN", "Duplicate LRN within this import file.")
    ]


def test_accepted_preview_rows_can_be_imported():
    with SessionLocal() as session:
        create_setup(session)
        content = build_workbook_bytes(session)
        preview = parse_roster_workbook(session, content)
        batch, imported = import_preview_rows(
            session,
            preview.accepted_rows,
            filename="student_roster_template.xlsx",
            error_count=len(preview.errors),
            ignored_blank_count=preview.ignored_blank_rows,
        )

    assert batch.filename == "student_roster_template.xlsx"
    assert batch.accepted_count == 1
    assert [student.lrn for student in imported] == ["123456789012"]
    assert imported[0].import_batch_id == batch.id
