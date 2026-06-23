from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app.database import get_session
from app.paths import APP_DIR
from app.services.settings_service import get_settings


router = APIRouter()
templates = Jinja2Templates(directory=APP_DIR / "templates")


@router.get("/", response_class=HTMLResponse)
def dashboard(request: Request, session: Session = Depends(get_session)) -> HTMLResponse:
    settings = get_settings(session)
    setup_items = [
        {"label": "School year", "done": bool(settings.active_school_year)},
        {"label": "Teacher profile", "done": bool(settings.teacher_name)},
        {"label": "Student roster", "done": False},
        {"label": "Grading policy", "done": False},
    ]
    return templates.TemplateResponse(
        request,
        "dashboard.html",
        {
            "settings": settings,
            "setup_items": setup_items,
            "active_nav": "dashboard",
        },
    )

