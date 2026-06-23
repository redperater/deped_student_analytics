from app.database import Base, engine, SessionLocal
from app.services.settings_service import get_settings, update_settings


def setup_function():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)


def test_settings_are_created_with_defaults():
    with SessionLocal() as session:
        settings = get_settings(session)

    assert settings.id == 1
    assert settings.school_name == ""
    assert settings.first_run_complete is False


def test_settings_can_be_updated():
    with SessionLocal() as session:
        settings = update_settings(
            session,
            school_name="Sample Elementary School",
            teacher_name="Teacher One",
            active_school_year="2026-2027",
            first_run_complete=True,
        )

    assert settings.school_name == "Sample Elementary School"
    assert settings.teacher_name == "Teacher One"
    assert settings.active_school_year == "2026-2027"
    assert settings.first_run_complete is True

