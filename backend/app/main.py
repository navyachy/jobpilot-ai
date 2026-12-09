"""FastAPI application entrypoint for JobPilot AI."""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes.applications import router as applications_router
from app.api.routes.discovery import router as discovery_router
from app.api.routes.health import router as health_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.matching import router as matching_router
from app.api.routes.me import router as me_router
from app.api.routes.preferences import router as preferences_router
from app.api.routes.profile import router as profile_router
from app.api.routes.resumes import router as resumes_router
from app.core.config import get_settings

settings = get_settings()

app = FastAPI(
    title="JobPilot AI API",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(health_router)
app.include_router(me_router)
app.include_router(jobs_router)
app.include_router(profile_router)
app.include_router(resumes_router)
app.include_router(discovery_router)
app.include_router(preferences_router)
app.include_router(matching_router)
app.include_router(applications_router)