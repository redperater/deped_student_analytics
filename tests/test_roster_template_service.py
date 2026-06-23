from io import BytesIO

from openpyxl import load_workbook

from app.database import Base, engine, SessionLocal
from app.services.roster_template_service import ROSTER_COLUMNS, build_student_roster_template
from app.services.school_setup_service import create_school_year, create_section


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_roster_template_contains_expected_sheets_headers_and_sample_formulas():
    with SessionLocal() as session:
        school_year = create_school_year(session, name="2026-2027", is_active=True)
        create_section(
            session,
            school_year_id=school_year.id,
            grade_level="Grade 3",
            name="Sampaguita",
        )
        content = build_student_roster_template(session)

    workbook = load_workbook(BytesIO(content), data_only=False)
    assert workbook.sheetnames == ["Instructions", "Student Roster", "Lists"]
    assert workbook["Lists"].sheet_state == "hidden"

    roster = workbook["Student Roster"]
    headers = [roster.cell(row=1, column=col).value for col in range(1, len(ROSTER_COLUMNS) + 1)]
    assert headers == [column["header"] for column in ROSTER_COLUMNS]
    assert roster["A2"].value == "123456789012"
    assert roster["H2"].value.startswith("=IF")
    assert roster["M2"].value.startswith("=IF")


def test_roster_template_lists_configured_sections_for_dropdowns():
    with SessionLocal() as session:
        school_year = create_school_year(session, name="2026-2027", is_active=True)
        create_section(session, school_year_id=school_year.id, grade_level="Grade 3", name="Sampaguita")
        content = build_student_roster_template(session)

    workbook = load_workbook(BytesIO(content), data_only=False)
    lists = workbook["Lists"]

    assert lists["D2"].value == "Grade 3 - Sampaguita"
    assert any(validation.type == "list" for validation in workbook["Student Roster"].data_validations.dataValidation)
