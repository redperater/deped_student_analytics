from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.school_setup import Section
from app.paths import APP_DIR
from app.services.attendance_service import (
    ATTENDANCE_STATUSES,
    build_attendance_day,
    set_attendance_record,
    summarize_attendance_day,
)


router = APIRouter(prefix="/attendance", tags=["attendance"])
templates = Jinja2Templates(directory=APP_DIR / "templates")


def _list_sections(session: Session) -> list[Section]:
    return (
        session.query(Section)
        .filter(Section.archived_at.is_(None))
        .order_by(Section.grade_level, Section.name)
        .all()
    )


@router.get("", response_class=HTMLResponse)
def attendance_home(
    request: Request,
    section_id: int | None = None,
    attendance_date: date | None = None,
    session: Session = Depends(get_session),
) -> HTMLResponse:
    sections = _list_sections(session)
    selected_section_id = section_id or (sections[0].id if sections else None)
    selected_date = attendance_date or date.today()
    day = None
    summary = None
    error = request.query_params.get("error", "")

    if selected_section_id is not None:
        try:
            day = build_attendance_day(session, section_id=selected_section_id, attendance_date=selected_date)
            summary = summarize_attendance_day(day)
        except Exception as exc:
            error = str(exc)

    return templates.TemplateResponse(
        request,
        "attendance/index.html",
        {
            "active_nav": "attendance",
            "sections": sections,
            "selected_section_id": selected_section_id,
            "selected_date": selected_date,
            "day": day,
            "summary": summary,
            "statuses": ATTENDANCE_STATUSES,
            "error": error,
            "saved": request.query_params.get("saved", ""),
        },
    )


@router.post("")
async def save_attendance_day(
    request: Request,
    section_id: int = Form(...),
    attendance_date: date = Form(...),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        day = build_attendance_day(session, section_id=section_id, attendance_date=attendance_date)
        form = await request.form()
        for row in day.rows:
            status = str(form.get(f"status_{row.student.id}", "")).strip()
            remarks = str(form.get(f"remarks_{row.student.id}", "")).strip()
            if status:
                set_attendance_record(
                    session,
                    section_id=section_id,
                    student_id=row.student.id,
                    attendance_date=attendance_date,
                    status=status,
                    remarks=remarks,
                )
    except Exception as exc:
        return RedirectResponse(
            f"/attendance?section_id={section_id}&attendance_date={attendance_date.isoformat()}&error={str(exc)}",
            status_code=303,
        )
    return RedirectResponse(
        f"/attendance?section_id={section_id}&attendance_date={attendance_date.isoformat()}&saved=Attendance saved.",
        status_code=303,
    )
