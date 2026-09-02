import contextlib
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_router
from app.core.config import settings
from app.core.database import Base, engine


from sqlalchemy import text
from app.models.workspace import Workspace
from app.models.app_settings import AppSettings

DEFAULT_WORKSPACE_ID = "00000000-0000-0000-0000-000000000001"


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI):
    # Auto-create tables on startup
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

        # Ensure newly added columns exist in SQLite without requiring manual table rebuild
        for col, col_type in [
            ("workspace_id", "TEXT"),
            ("hiring_company", "VARCHAR(255)"),
            ("source_id", "INTEGER"),
            ("source_name_cached", "VARCHAR(255)"),
            ("source_url", "TEXT"),
        ]:
            try:
                await conn.execute(text(f"ALTER TABLE jobs ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        for col, col_type in [
            ("workspace_id", "TEXT"),
            ("domain", "VARCHAR(255)"),
            ("favicon_url", "TEXT"),
        ]:
            try:
                await conn.execute(text(f"ALTER TABLE sources ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        for table in ["folders", "categories", "smart_rules"]:
            try:
                await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN workspace_id TEXT"))
            except Exception:
                pass
        
        # Seed default workspace if not exists
        check_ws = await conn.execute(text(f"SELECT id FROM workspaces WHERE id = '{DEFAULT_WORKSPACE_ID}'"))
        if not check_ws.first():
            await conn.execute(text(
                f"INSERT INTO workspaces (id, name, description, created_at, updated_at) "
                f"VALUES ('{DEFAULT_WORKSPACE_ID}', 'Default Workspace', 'Primary workspace for all company portals, monitored sources, and jobs.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
            ))

        # Seed global default app settings if not exists
        check_settings = await conn.execute(text(f"SELECT id FROM app_settings WHERE workspace_id = '{DEFAULT_WORKSPACE_ID}'"))
        if not check_settings.first():
            await conn.execute(text(
                f"INSERT INTO app_settings (id, workspace_id, ai_enabled, ai_provider, selected_model, monthly_spend_limit_usd, current_month_spend_usd, updated_at) "
                f"VALUES ('{DEFAULT_WORKSPACE_ID}', '{DEFAULT_WORKSPACE_ID}', 0, '{settings.AI_PROVIDER}', '{settings.GEMINI_MODEL}', 25.0, 0.0, CURRENT_TIMESTAMP)"
            ))

        # Backfill any null workspace_id and hiring_company in existing tables
        for table in ["sources", "jobs", "folders", "categories", "smart_rules"]:
            try:
                await conn.execute(text(f"UPDATE {table} SET workspace_id = '{DEFAULT_WORKSPACE_ID}' WHERE workspace_id IS NULL"))
            except Exception:
                pass

        try:
            await conn.execute(text("UPDATE jobs SET hiring_company = company WHERE hiring_company IS NULL"))
        except Exception:
            pass

    yield
    await engine.dispose()


app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan,
)

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS] + ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Mount API Routers
app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(api_router, prefix="/api/backend/api/v1")
app.include_router(api_router, prefix="/api/backend/v1")


@app.get("/health", tags=["Health"])
@app.get("/api/backend/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "app": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0"
    }
