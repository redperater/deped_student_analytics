from __future__ import annotations

from pathlib import Path


APP_DIR = Path(__file__).resolve().parent
PROJECT_DIR = APP_DIR.parent
APP_DATA_DIR = PROJECT_DIR / "app_data"
DATABASE_DIR = APP_DATA_DIR / "database"
UPLOADS_DIR = APP_DATA_DIR / "uploads"
REPORTS_DIR = APP_DATA_DIR / "reports"
BACKUPS_DIR = APP_DATA_DIR / "backups"
EXPORTS_DIR = APP_DATA_DIR / "exports"
DATABASE_PATH = DATABASE_DIR / "deped_student_analytics.sqlite"


def ensure_app_directories() -> None:
    for path in [
        DATABASE_DIR,
        UPLOADS_DIR / "students",
        UPLOADS_DIR / "imports",
        REPORTS_DIR,
        BACKUPS_DIR / "automatic",
        BACKUPS_DIR / "manual",
        EXPORTS_DIR,
    ]:
        path.mkdir(parents=True, exist_ok=True)

