from __future__ import annotations

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.school_setup import Section, Subject, Term
from app.paths import APP_DIR
from app.services.school_setup_service import (
    create_school_year,
    create_section,
    create_subject,
    create_term,
    list_active_school_years,
)


router = APIRouter(prefix="/setup", tags=["setup"])
templates = Jinja2Templates(directory=APP_DIR / "templates")


@router.get("", response_class=HTMLResponse)
def setup_home(request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    school_years = list_active_school_years(session)
    sections = session.query(Section).filter(Section.archived_at.is_(None)).all()
    subjects = session.query(Subject).filter(Subject.archived_at.is_(None)).all()
    terms = session.query(Term).filter(Term.archived_at.is_(None)).order_by(Term.order_index).all()
    return templates.TemplateResponse(
        request,
        "setup.html",
        {
            "active_nav": "setup",
            "school_years": school_years,
            "sections": sections,
            "subjects": subjects,
            "terms": terms,
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("/school-years")
def add_school_year(
    name: str = Form(...),
    is_active: bool = Form(False),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        create_school_year(session, name=name, is_active=is_active)
    except Exception as exc:
        return RedirectResponse(f"/setup?error={str(exc)}", status_code=303)
    return RedirectResponse("/setup", status_code=303)


@router.post("/sections")
def add_section(
    school_year_id: int = Form(...),
    grade_level: str = Form(...),
    name: str = Form(...),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        create_section(session, school_year_id=school_year_id, grade_level=grade_level, name=name)
    except Exception as exc:
        return RedirectResponse(f"/setup?error={str(exc)}", status_code=303)
    return RedirectResponse("/setup", status_code=303)


@router.post("/subjects")
def add_subject(
    school_year_id: int = Form(...),
    name: str = Form(...),
    code: str = Form(""),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        create_subject(session, school_year_id=school_year_id, name=name, code=code)
    except Exception as exc:
        return RedirectResponse(f"/setup?error={str(exc)}", status_code=303)
    return RedirectResponse("/setup", status_code=303)


@router.post("/terms")
def add_term(
    school_year_id: int = Form(...),
    name: str = Form(...),
    order_index: int = Form(...),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        create_term(session, school_year_id=school_year_id, name=name, order_index=order_index)
    except Exception as exc:
        return RedirectResponse(f"/setup?error={str(exc)}", status_code=303)
    return RedirectResponse("/setup", status_code=303)

