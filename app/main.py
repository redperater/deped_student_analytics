from __future__ import annotations

from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, Response
from fastapi.staticfiles import StaticFiles

from app.database import init_db
from app.paths import APP_DIR, ensure_app_directories
from app.routes.attendance import router as attendance_router
from app.routes.dashboard import dashboard
from app.routes.gradebook import router as gradebook_router
from app.routes.reports import router as reports_router
from app.routes.setup import router as setup_router
from app.routes.students import router as students_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_app_directories()
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title="DepEd Student Analytics",
        version="0.1.0",
        description="Offline-first local student analytics app for teachers.",
        lifespan=lifespan,
    )
    app.mount("/static", StaticFiles(directory=APP_DIR / "static"), name="static")
    app.add_api_route("/", dashboard, methods=["GET"], response_class=HTMLResponse)
    app.add_api_route("/favicon.ico", lambda: Response(status_code=204), methods=["GET"])
    app.include_router(setup_router)
    app.include_router(students_router)
    app.include_router(gradebook_router)
    app.include_router(attendance_router)
    app.include_router(reports_router)
    return app


app = create_app()


if __name__ == "__main__":
    uvicorn.run("app.main:app", host="127.0.0.1", port=8010, reload=False)
