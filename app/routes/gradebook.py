from __future__ import annotations

from decimal import Decimal

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import get_session
from app.models.gradebook import Gradebook
from app.models.school_setup import SchoolYear, Section, Subject, Term
from app.paths import APP_DIR
from app.services.gradebook_service import (
    BulkScoreInput,
    build_score_grid,
    bulk_save_scores,
    create_assessment,
    create_gradebook,
    list_assessments,
    list_gradebooks,
    list_recent_grade_events,
    save_score,
    update_grade_policy,
)


router = APIRouter(prefix="/gradebook", tags=["gradebook"])
templates = Jinja2Templates(directory=APP_DIR / "templates")


class BulkScoreCellPayload(BaseModel):
    row: int
    col: int
    student_id: int
    assessment_id: int
    score: str = ""


class BulkScorePayload(BaseModel):
    cells: list[BulkScoreCellPayload]
    overflow_count: int = 0


@router.get("", response_class=HTMLResponse)
def gradebook_home(request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    school_years = session.query(SchoolYear).filter(SchoolYear.archived_at.is_(None)).order_by(SchoolYear.name).all()
    sections = session.query(Section).filter(Section.archived_at.is_(None)).order_by(Section.grade_level, Section.name).all()
    subjects = session.query(Subject).filter(Subject.archived_at.is_(None)).order_by(Subject.name).all()
    terms = session.query(Term).filter(Term.archived_at.is_(None)).order_by(Term.order_index).all()
    return templates.TemplateResponse(
        request,
        "gradebook/index.html",
        {
            "active_nav": "gradebook",
            "school_years": school_years,
            "sections": sections,
            "subjects": subjects,
            "terms": terms,
            "gradebooks": list_gradebooks(session),
            "error": request.query_params.get("error", ""),
        },
    )


@router.post("")
def add_gradebook(
    school_year_id: int = Form(...),
    section_id: int = Form(...),
    subject_id: int = Form(...),
    term_id: int = Form(...),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        gradebook = create_gradebook(
            session,
            school_year_id=school_year_id,
            section_id=section_id,
            subject_id=subject_id,
            term_id=term_id,
        )
    except Exception as exc:
        return RedirectResponse(f"/gradebook?error={str(exc)}", status_code=303)
    return RedirectResponse(f"/gradebook/{gradebook.id}", status_code=303)


@router.get("/{gradebook_id}", response_class=HTMLResponse)
def gradebook_detail(gradebook_id: int, request: Request, session: Session = Depends(get_session)) -> Response:
    gradebook = session.get(Gradebook, gradebook_id)
    if gradebook is None:
        return RedirectResponse("/gradebook?error=Gradebook was not found.", status_code=303)
    grid = build_score_grid(session, gradebook_id)
    return templates.TemplateResponse(
        request,
        "gradebook/detail.html",
        {
            "active_nav": "gradebook",
            "gradebook": gradebook,
            "assessments": list_assessments(session, gradebook_id),
            "grid": grid,
            "policy": grid.policy,
            "events": list_recent_grade_events(session, gradebook_id),
            "error": request.query_params.get("error", ""),
            "saved": request.query_params.get("saved", ""),
        },
    )


@router.post("/{gradebook_id}/policy")
def update_policy(
    gradebook_id: int,
    name: str = Form(...),
    written_work_weight: Decimal = Form(...),
    performance_task_weight: Decimal = Form(...),
    quarterly_assessment_weight: Decimal = Form(...),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        update_grade_policy(
            session,
            gradebook_id,
            name=name,
            written_work_weight=written_work_weight,
            performance_task_weight=performance_task_weight,
            quarterly_assessment_weight=quarterly_assessment_weight,
        )
    except Exception as exc:
        return RedirectResponse(f"/gradebook/{gradebook_id}?error={str(exc)}", status_code=303)
    return RedirectResponse(f"/gradebook/{gradebook_id}?saved=Policy saved.", status_code=303)


@router.post("/{gradebook_id}/assessments")
def add_assessment(
    gradebook_id: int,
    title: str = Form(...),
    component: str = Form(...),
    max_score: Decimal = Form(...),
    sort_order: int = Form(1),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        create_assessment(
            session,
            gradebook_id=gradebook_id,
            title=title,
            component=component,
            max_score=max_score,
            sort_order=sort_order,
        )
    except Exception as exc:
        return RedirectResponse(f"/gradebook/{gradebook_id}?error={str(exc)}", status_code=303)
    return RedirectResponse(f"/gradebook/{gradebook_id}", status_code=303)


@router.post("/{gradebook_id}/scores")
def update_score(
    gradebook_id: int,
    assessment_id: int = Form(...),
    student_id: int = Form(...),
    score: str = Form(""),
    session: Session = Depends(get_session),
) -> RedirectResponse:
    try:
        save_score(session, assessment_id=assessment_id, student_id=student_id, score=score)
    except Exception as exc:
        return RedirectResponse(f"/gradebook/{gradebook_id}?error={str(exc)}", status_code=303)
    return RedirectResponse(f"/gradebook/{gradebook_id}?saved=Score saved.", status_code=303)


@router.post("/{gradebook_id}/scores/bulk")
def update_scores_bulk(
    gradebook_id: int,
    payload: BulkScorePayload,
    session: Session = Depends(get_session),
) -> JSONResponse:
    result = bulk_save_scores(
        session,
        gradebook_id=gradebook_id,
        cells=[
            BulkScoreInput(
                row=cell.row,
                col=cell.col,
                student_id=cell.student_id,
                assessment_id=cell.assessment_id,
                score=cell.score,
            )
            for cell in payload.cells
        ],
    )
    return JSONResponse(
        {
            "accepted": result.accepted,
            "rejected": result.rejected + payload.overflow_count,
            "unchanged": result.unchanged,
            "overflow_count": payload.overflow_count,
            "errors": [
                {
                    "row": error.row,
                    "col": error.col,
                    "student_id": error.student_id,
                    "assessment_id": error.assessment_id,
                    "message": error.message,
                }
                for error in result.errors
            ],
        }
    )
