"""Application composition. Firestore access is lazy; no business services."""

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.admin import router as admin_router
from app.api.attendance import router as attendance_router
from app.api.auth import router as auth_router
from app.api.events import admin_router as admin_events_router
from app.api.events import public_router as public_events_router
from app.api.health import router as health_router
from app.api.judging import router as judging_router
from app.api.payments import router as payments_router
from app.api.registrations import router as registrations_router
from app.api.registrations import team_router
from app.api.results import router as results_router
from app.core.config import Settings
from app.db.session import FirestoreDatabase


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()
    application = FastAPI(
        title="OBSIDIAN API",
        version="0.1.0",
        description="OBSIDIAN symposium event management API.",
        docs_url=None if settings.app_env == "production" else "/docs",
        redoc_url=None,
        openapi_url=None if settings.app_env == "production" else "/openapi.json",
    )
    @application.exception_handler(RequestValidationError)
    async def validation_error(request, exc):
        # Pydantic input/context may contain request passwords. Return locations
        # and validation messages only, never the rejected request values.
        return JSONResponse(status_code=422, content={"detail": [
            {"type": error["type"], "loc": error["loc"], "msg": error["msg"]}
            for error in exc.errors()
        ]})

    application.state.database = FirestoreDatabase(settings)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Accept", "Authorization", "Content-Type"],
    )
    application.include_router(health_router)
    application.include_router(auth_router)
    application.include_router(public_events_router)
    application.include_router(admin_events_router)
    application.include_router(registrations_router)
    application.include_router(team_router)
    application.include_router(payments_router)
    application.include_router(judging_router)
    application.include_router(results_router)
    application.include_router(attendance_router)
    application.include_router(admin_router)
    @application.middleware("http")
    async def security_headers(request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("Cache-Control", "no-store")
        return response
    return application


app = create_app()
