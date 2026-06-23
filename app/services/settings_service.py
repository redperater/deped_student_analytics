from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.settings import AppSettings


def get_settings(session: Session) -> AppSettings:
    settings = session.get(AppSettings, 1)
    if settings is None:
        settings = AppSettings(id=1)
        session.add(settings)
        session.commit()
        session.refresh(settings)
    return settings


def update_settings(
    session: Session,
    *,
    school_name: str | None = None,
    teacher_name: str | None = None,
    active_school_year: str | None = None,
    first_run_complete: bool | None = None,
) -> AppSettings:
    settings = get_settings(session)
    if school_name is not None:
        settings.school_name = school_name.strip()
    if teacher_name is not None:
        settings.teacher_name = teacher_name.strip()
    if active_school_year is not None:
        settings.active_school_year = active_school_year.strip()
    if first_run_complete is not None:
        settings.first_run_complete = first_run_complete
    session.commit()
    session.refresh(settings)
    return settings

