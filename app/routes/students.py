from __future__ import annotations

from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, Request, UploadFile
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.import_history import ImportBatch
from app.models.school_setup import Section
from app.models.student import Student
from app.paths import APP_DIR
from app.services.import_preview_store import get_preview, pop_preview, save_preview
from app.services.roster_import_service import import_preview_rows, parse_roster_workbook
from app.services.roster_template_service import build_student_roster_template
from app.services.student_service import archive_student, create_student, list_students, restore_student, update_student


router = APIRouter(prefix="/students", tags=["students"])
templates = Jinja2Templates(directory=APP_DIR / "templates")


@router.get("/template.xlsx")
def download_template(session: Session = Depends(get_session)) -> Response:
    content = build_student_roster_template(session)
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="student_roster_template.xlsx"'},
    )


@router.get("", response_class=HTMLResponse)
def roster(
    request: Request,
    section_id: int | None = None,
    search: str = "",
    include_archived: bool = False,
    session: Session = Depends(get_session),
) -> HTMLResponse:
    sections = session.query(Section).filter(Section.archived_at.is_(None)).order_by(Section.grade_level, Section.name).all()
    import_batches = session.query(ImportBatch).order_by(ImportBatch.created_at.desc()).limit(5).all()
    students = list_students(
        session,
        section_id=section_id,
        search=search,
        include_archived=include_archived,
    )
    return templates.TemplateResponse(
        request,
        "students/roster.html",
        {
            "active_nav": "students",
            "sections": sections,
            "students": students,
            "import_batches": import_batches,
            "selected_section_id": section_id,
            "search": search,
            "include_archived": include_archived,
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("")
def add_student(
    section_id: int = Form(...),
    lrn: str = Form(...),
    last_name: str = Form(...),
    first_name: str = Form(...),
    middle_name: str = Form(""),
    suffix: str = Form(""),
    sex: str = Form(""),
    birthdate: date | None = Form(None),
    enrollment_status: str = Form("Enrolled"),
    height_cm: Decimal | None = Form(None),
    weight_kg: Decimal | None = Form(None),
    address: str = Form(""),
    guardian_name: str = Form(""),
    guardian_contact: str = Form(""),
    notes: str = Form(""),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        create_student(
            session,
            section_id=section_id,
            lrn=lrn,
            last_name=last_name,
            first_name=first_name,
            middle_name=middle_name,
            suffix=suffix,
            sex=sex,
            birthdate=birthdate,
            enrollment_status=enrollment_status,
            height_cm=height_cm,
            weight_kg=weight_kg,
            address=address,
            guardian_name=guardian_name,
            guardian_contact=guardian_contact,
            notes=notes,
        )
    except Exception as exc:
        return RedirectResponse(f"/students?error={str(exc)}", status_code=303)
    return RedirectResponse(f"/students?section_id={section_id}", status_code=303)


@router.post("/{student_id}/archive")
def archive(student_id: int, session: Session = Depends(get_session)) -> RedirectResponse:
    archive_student(session, student_id)
    return RedirectResponse("/students", status_code=303)


@router.post("/{student_id}/restore")
def restore(student_id: int, session: Session = Depends(get_session)) -> RedirectResponse:
    restore_student(session, student_id)
    return RedirectResponse("/students?include_archived=true", status_code=303)


@router.get("/import", response_class=HTMLResponse)
def import_form(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request,
        "students/import.html",
        {"active_nav": "students", "error": request.query_params.get("error", "")},
    )


@router.post("/import/preview", response_class=HTMLResponse)
async def preview_import(
    request: Request,
    file: UploadFile = File(...),
    session: Session = Depends(get_session),
) -> HTMLResponse:
    if not file.filename.lower().endswith(".xlsx"):
        return templates.TemplateResponse(
            request,
            "students/import.html",
            {"active_nav": "students", "error": "Upload an .xlsx roster template."},
            status_code=400,
        )
    content = await file.read()
    preview = parse_roster_workbook(session, content)
    token = save_preview(preview, filename=file.filename)
    return templates.TemplateResponse(
        request,
        "students/import_preview.html",
        {"active_nav": "students", "preview": preview, "token": token, "filename": file.filename},
    )


@router.post("/import/confirm")
def confirm_import(token: str = Form(...), session: Session = Depends(get_session)) -> RedirectResponse:
    stored = pop_preview(token)
    if stored is None:
        return RedirectResponse("/students/import?error=Import preview expired. Please upload the file again.", status_code=303)
    preview = stored.preview
    if preview.has_errors:
        return RedirectResponse("/students/import?error=Fix import errors before confirming.", status_code=303)
    import_preview_rows(
        session,
        preview.accepted_rows,
        filename=stored.filename,
        error_count=len(preview.errors),
        ignored_blank_count=preview.ignored_blank_rows,
    )
    return RedirectResponse("/students", status_code=303)


@router.get("/{student_id}/edit", response_class=HTMLResponse)
def edit_student_form(
    student_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> Response:
    student = session.get(Student, student_id)
    if student is None:
        return RedirectResponse("/students?error=Student was not found.", status_code=303)
    sections = session.query(Section).filter(Section.archived_at.is_(None)).order_by(Section.grade_level, Section.name).all()
    return templates.TemplateResponse(
        request,
        "students/edit.html",
        {"active_nav": "students", "student": student, "sections": sections, "error": ""},
    )


@router.post("/{student_id}/edit")
def edit_student(
    student_id: int,
    request: Request,
    section_id: int = Form(...),
    lrn: str = Form(...),
    last_name: str = Form(...),
    first_name: str = Form(...),
    middle_name: str = Form(""),
    suffix: str = Form(""),
    sex: str = Form(""),
    birthdate: date | None = Form(None),
    enrollment_status: str = Form("Enrolled"),
    height_cm: Decimal | None = Form(None),
    weight_kg: Decimal | None = Form(None),
    address: str = Form(""),
    guardian_name: str = Form(""),
    guardian_contact: str = Form(""),
    notes: str = Form(""),
    session: Session = Depends(get_session),
) -> Response:
    try:
        update_student(
            session,
            student_id,
            section_id=section_id,
            lrn=lrn,
            last_name=last_name,
            first_name=first_name,
            middle_name=middle_name,
            suffix=suffix,
            sex=sex,
            birthdate=birthdate,
            enrollment_status=enrollment_status,
            height_cm=height_cm,
            weight_kg=weight_kg,
            address=address,
            guardian_name=guardian_name,
            guardian_contact=guardian_contact,
            notes=notes,
        )
    except Exception as exc:
        student = session.get(Student, student_id)
        if student is None:
            return RedirectResponse("/students?error=Student was not found.", status_code=303)
        sections = session.query(Section).filter(Section.archived_at.is_(None)).order_by(Section.grade_level, Section.name).all()
        return templates.TemplateResponse(
            request,
            "students/edit.html",
            {"active_nav": "students", "student": student, "sections": sections, "error": str(exc)},
            status_code=400,
        )
    return RedirectResponse(f"/students?section_id={section_id}", status_code=303)
