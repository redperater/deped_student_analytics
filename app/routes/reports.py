from __future__ import annotations

from datetime import date, timedelta

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.school_setup import Section
from app.paths import APP_DIR
from app.services.attendance_service import build_attendance_range_report


router = APIRouter(prefix="/reports", tags=["reports"])
templates = Jinja2Templates(directory=APP_DIR / "templates")


def _list_sections(session: Session) -> list[Section]:
    return (
        session.query(Section)
        .filter(Section.archived_at.is_(None))
        .order_by(Section.grade_level, Section.name)
        .all()
    )


@router.get("", response_class=HTMLResponse)
def reports_home(
    request: Request,
    section_id: int | None = None,
    starts_on: date | None = None,
    ends_on: date | None = None,
    session: Session = Depends(get_session),
) -> HTMLResponse:
    sections = _list_sections(session)
    selected_section_id = section_id or (sections[0].id if sections else None)
    selected_end = ends_on or date.today()
    selected_start = starts_on or (selected_end - timedelta(days=6))
    report = None
    error = request.query_params.get("error", "")

    if selected_section_id is not None:
        try:
            report = build_attendance_range_report(
                session,
                section_id=selected_section_id,
                starts_on=selected_start,
                ends_on=selected_end,
            )
        except Exception as exc:
            error = str(exc)

    return templates.TemplateResponse(
        request,
        "reports/index.html",
        {
            "active_nav": "reports",
            "sections": sections,
            "selected_section_id": selected_section_id,
            "starts_on": selected_start,
            "ends_on": selected_end,
            "report": report,
            "error": error,
        },
    )
