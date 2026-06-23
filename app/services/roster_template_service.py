from __future__ import annotations

from io import BytesIO

from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from sqlalchemy.orm import Session

from app.models.school_setup import Section


ROSTER_COLUMNS = [
    {"header": "LRN", "required": True, "width": 18},
    {"header": "Last Name", "required": True, "width": 18},
    {"header": "First Name", "required": True, "width": 18},
    {"header": "Middle Name", "required": False, "width": 18},
    {"header": "Suffix", "required": False, "width": 10},
    {"header": "Sex", "required": False, "width": 12},
    {"header": "Birthdate", "required": False, "width": 14},
    {"header": "Age", "required": False, "width": 10},
    {"header": "Grade Level", "required": True, "width": 14},
    {"header": "Section", "required": True, "width": 20},
    {"header": "Height cm", "required": False, "width": 12},
    {"header": "Weight kg", "required": False, "width": 12},
    {"header": "BMI", "required": False, "width": 10},
    {"header": "Address", "required": False, "width": 28},
    {"header": "Guardian Name", "required": False, "width": 22},
    {"header": "Guardian Contact", "required": False, "width": 18},
    {"header": "Enrollment Status", "required": True, "width": 18},
    {"header": "Notes", "required": False, "width": 30},
]


def _section_labels(session: Session) -> list[str]:
    sections = (
        session.query(Section)
        .filter(Section.archived_at.is_(None))
        .order_by(Section.grade_level, Section.name)
        .all()
    )
    return [f"{section.grade_level} - {section.name}" for section in sections] or ["Create sections in app setup first"]


def build_student_roster_template(session: Session) -> bytes:
    workbook = Workbook()
    instructions = workbook.active
    instructions.title = "Instructions"
    roster = workbook.create_sheet("Student Roster")
    lists = workbook.create_sheet("Lists")
    lists.sheet_state = "hidden"

    _build_instructions_sheet(instructions)
    _build_lists_sheet(lists, _section_labels(session))
    _build_roster_sheet(roster)

    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


def _build_instructions_sheet(sheet) -> None:
    sheet["A1"] = "Student Roster Import Template"
    sheet["A1"].font = Font(bold=True, size=16, color="075F50")
    sheet["A3"] = "How to use"
    sheet["A3"].font = Font(bold=True)
    instructions = [
        "Fill the Student Roster sheet. Required fields have a green header.",
        "Keep LRN as text. Do not format it as a number.",
        "Use dropdowns where provided for Sex, Section, and Enrollment Status.",
        "Height and weight are optional. BMI is a helper formula and will be recomputed by the app.",
        "Do not rename sheets or headers before upload.",
    ]
    for row, text in enumerate(instructions, start=4):
        sheet.cell(row=row, column=1, value=text)
    sheet.column_dimensions["A"].width = 92


def _build_lists_sheet(sheet, section_labels: list[str]) -> None:
    values = {
        "A": ["", "Female", "Male"],
        "B": ["Enrolled", "Transferred", "Dropped"],
        "C": sorted({label.split(" - ", 1)[0] for label in section_labels}),
        "D": section_labels,
    }
    headers = {
        "A": "Sex",
        "B": "Enrollment Status",
        "C": "Grade Level",
        "D": "Section",
    }
    for column, header in headers.items():
        sheet[f"{column}1"] = header
        sheet[f"{column}1"].font = Font(bold=True)
        for row, value in enumerate(values[column], start=2):
            sheet[f"{column}{row}"] = value


def _build_roster_sheet(sheet) -> None:
    header_fill = PatternFill("solid", fgColor="DFF4EE")
    optional_fill = PatternFill("solid", fgColor="EEF2F0")

    sheet.freeze_panes = "A2"
    sheet.auto_filter.ref = "A1:R1"

    for col_index, column in enumerate(ROSTER_COLUMNS, start=1):
        cell = sheet.cell(row=1, column=col_index, value=column["header"])
        cell.font = Font(bold=True, color="17201D")
        cell.fill = header_fill if column["required"] else optional_fill
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        sheet.column_dimensions[cell.column_letter].width = column["width"]
        if column["required"]:
            cell.comment = Comment("Required for import.", "DepEd Student Analytics")

    sample = [
        "123456789012",
        "Santos",
        "Ana",
        "Reyes",
        "",
        "Female",
        "2017-05-10",
        '=IF(G2="","",DATEDIF(G2,TODAY(),"Y"))',
        "Grade 3",
        "Grade 3 - Sampaguita",
        120,
        30,
        '=IF(OR(K2="",L2=""),"",ROUND(L2/((K2/100)^2),2))',
        "Sample address",
        "Maria Santos",
        "09171234567",
        "Enrolled",
        "Sample row only. Replace or delete before import.",
    ]
    for col_index, value in enumerate(sample, start=1):
        sheet.cell(row=2, column=col_index, value=value)

    for row in range(2, 502):
        sheet[f"H{row}"] = f'=IF(G{row}="","",DATEDIF(G{row},TODAY(),"Y"))'
        sheet[f"M{row}"] = f'=IF(OR(K{row}="",L{row}=""),"",ROUND(L{row}/((K{row}/100)^2),2))'
        sheet[f"A{row}"].number_format = "@"
        sheet[f"G{row}"].number_format = "yyyy-mm-dd"
        sheet[f"K{row}"].number_format = "0.00"
        sheet[f"L{row}"].number_format = "0.00"
        sheet[f"M{row}"].number_format = "0.00"
        sheet[f"P{row}"].number_format = "@"

    validations = [
        ("F2:F501", "Lists!$A$2:$A$4", "Choose Female, Male, or leave blank."),
        ("I2:I501", "Lists!$C$2:$C$100", "Choose a grade level from setup."),
        ("J2:J501", "Lists!$D$2:$D$200", "Choose a section from setup."),
        ("Q2:Q501", "Lists!$B$2:$B$4", "Choose an enrollment status."),
    ]
    for cell_range, formula, prompt in validations:
        validation = DataValidation(type="list", formula1=formula, allow_blank=True)
        validation.error = "Use a value from the dropdown list."
        validation.errorTitle = "Invalid value"
        validation.prompt = prompt
        validation.promptTitle = "Template help"
        sheet.add_data_validation(validation)
        validation.add(cell_range)
