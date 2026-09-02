from fastapi import APIRouter
from app.api.v1.endpoints import auth, categories, dashboard, exports, folders, jobs, settings, sources

api_router = APIRouter()

api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(dashboard.router, prefix="/dashboard", tags=["Dashboard"])
api_router.include_router(sources.router, prefix="/sources", tags=["Sources & Scraping"])
api_router.include_router(jobs.router, prefix="/jobs", tags=["Jobs Management"])
api_router.include_router(folders.router, prefix="/folders", tags=["Folders"])
api_router.include_router(categories.router, prefix="/categories", tags=["Categories"])
api_router.include_router(exports.router, prefix="/exports", tags=["Exporters"])
api_router.include_router(settings.router, prefix="/settings", tags=["Platform Settings"])
