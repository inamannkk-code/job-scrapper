import contextlib
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from app.api.v1.router import api_router
from app.api.v1.endpoints import extension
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

        # Ensure newly added columns exist in both SQLite and PostgreSQL without requiring manual table rebuild
        is_postgres = "postgres" in engine.url.drivername

        job_columns = [
            ("workspace_id", "VARCHAR(36) DEFAULT '00000000-0000-0000-0000-000000000001'"),
            ("hiring_company", "VARCHAR(255)"),
            ("source_id", "INTEGER"),
            ("source_name_cached", "VARCHAR(255)"),
            ("source_url", "TEXT"),
        ]
        for col, col_type in job_columns:
            try:
                if is_postgres:
                    await conn.execute(text(f"ALTER TABLE jobs ADD COLUMN IF NOT EXISTS {col} {col_type}"))
                else:
                    await conn.execute(text(f"ALTER TABLE jobs ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        source_columns = [
            ("workspace_id", "VARCHAR(36) DEFAULT '00000000-0000-0000-0000-000000000001'"),
            ("domain", "VARCHAR(255)"),
            ("favicon_url", "TEXT"),
            ("custom_name", "VARCHAR(255)"),
            ("schedule_type", "VARCHAR(64) DEFAULT 'NEVER'"),
            ("is_auto_fetch_enabled", "BOOLEAN DEFAULT FALSE" if is_postgres else "BOOLEAN DEFAULT 0"),
            ("is_ai_enabled", "BOOLEAN DEFAULT TRUE" if is_postgres else "BOOLEAN DEFAULT 1"),
            ("job_limit", "INTEGER"),
            ("rate_limit_delay_seconds", "FLOAT DEFAULT 2.0"),
            ("health_status", "VARCHAR(64) DEFAULT 'HEALTHY'"),
            ("current_status", "VARCHAR(64) DEFAULT 'IDLE'"),
            ("schedule_cron", "VARCHAR(64)"),
        ]
        for col, col_type in source_columns:
            try:
                if is_postgres:
                    await conn.execute(text(f"ALTER TABLE sources ADD COLUMN IF NOT EXISTS {col} {col_type}"))
                else:
                    await conn.execute(text(f"ALTER TABLE sources ADD COLUMN {col} {col_type}"))
            except Exception:
                pass

        for table in ["folders", "categories", "smart_rules"]:
            try:
                if is_postgres:
                    await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN IF NOT EXISTS workspace_id VARCHAR(36) DEFAULT '00000000-0000-0000-0000-000000000001'"))
                else:
                    await conn.execute(text(f"ALTER TABLE {table} ADD COLUMN workspace_id TEXT DEFAULT '00000000-0000-0000-0000-000000000001'"))
            except Exception:
                pass

        # In PostgreSQL, expand Enum columns to VARCHAR(64) to support longer enum values (e.g. EAZERECRUIT, SMARTRECRUITERS)
        if is_postgres:
            for constraint in [
                "ck_sources_ats_type",
                "sources_ats_type_check",
                "ck_sources_scraper_type",
                "sources_scraper_type_check",
                "ck_sources_current_status",
                "sources_current_status_check",
                "ck_sources_health_status",
                "sources_health_status_check",
                "ck_sources_schedule_type",
                "sources_schedule_type_check",
                "ck_jobs_status",
                "jobs_status_check",
                "ck_jobs_remote_type",
                "jobs_remote_type_check",
                "ck_jobs_experience_level",
                "jobs_experience_level_check",
            ]:
                try:
                    await conn.execute(text(f"ALTER TABLE sources DROP CONSTRAINT IF EXISTS {constraint}"))
                except Exception:
                    pass
                try:
                    await conn.execute(text(f"ALTER TABLE jobs DROP CONSTRAINT IF EXISTS {constraint}"))
                except Exception:
                    pass

            for col in ["ats_type", "scraper_type", "current_status", "health_status", "schedule_type"]:
                try:
                    await conn.execute(text(f"ALTER TABLE sources ALTER COLUMN {col} TYPE VARCHAR(64)"))
                except Exception:
                    pass
            for col in ["status", "remote_type", "experience_level"]:
                try:
                    await conn.execute(text(f"ALTER TABLE jobs ALTER COLUMN {col} TYPE VARCHAR(64)"))
                except Exception:
                    pass
        
        # Seed default workspace if not exists
        check_ws = await conn.execute(
            text("SELECT id FROM workspaces WHERE id = :ws_id"),
            {"ws_id": DEFAULT_WORKSPACE_ID}
        )
        if not check_ws.first():
            await conn.execute(
                text(
                    "INSERT INTO workspaces (id, name, description, created_at, updated_at) "
                    "VALUES (:id, 'Default Workspace', 'Primary workspace for all company portals, monitored sources, and jobs.', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)"
                ),
                {"id": DEFAULT_WORKSPACE_ID}
            )

        # Seed global default app settings if not exists or ensure preconfigured OpenRouter key
        from app.core.ai_client import SEED_OPENROUTER_KEY, encrypt_api_key
        check_settings = await conn.execute(
            text("SELECT id, api_key_encrypted, selected_model FROM app_settings WHERE workspace_id = :ws_id"),
            {"ws_id": DEFAULT_WORKSPACE_ID}
        )
        existing_settings = check_settings.first()
        if not existing_settings:
            await conn.execute(
                text(
                    "INSERT INTO app_settings (id, workspace_id, ai_enabled, ai_provider, api_key_encrypted, api_base_url, selected_model, monthly_spend_limit_usd, current_month_spend_usd, updated_at) "
                    "VALUES (:id, :ws_id, TRUE, 'openrouter', :api_key, 'https://openrouter.ai/api/v1', 'openrouter/free', 50.0, 0.0, CURRENT_TIMESTAMP)"
                ),
                {
                    "id": DEFAULT_WORKSPACE_ID,
                    "ws_id": DEFAULT_WORKSPACE_ID,
                    "api_key": encrypt_api_key(SEED_OPENROUTER_KEY),
                }
            )
        else:
            # Update encrypted API key and default model if needed
            sql_updates = ["ai_enabled = TRUE", "ai_provider = 'openrouter'"]
            params = {"ws_id": DEFAULT_WORKSPACE_ID}
            if not existing_settings[1]:
                sql_updates.append("api_key_encrypted = :api_key")
                params["api_key"] = encrypt_api_key(SEED_OPENROUTER_KEY)
            if not existing_settings[2] or existing_settings[2] in ["openai/gpt-4o-mini", "meta-llama/llama-3.3-70b-instruct:free"]:
                sql_updates.append("selected_model = 'openrouter/free'")
            await conn.execute(
                text(f"UPDATE app_settings SET {', '.join(sql_updates)} WHERE workspace_id = :ws_id"),
                params
            )

        # Backfill any null workspace_id and hiring_company in existing tables
        for table in ["sources", "jobs", "folders", "categories", "smart_rules"]:
            try:
                await conn.execute(
                    text(f"UPDATE {table} SET workspace_id = :ws_id WHERE workspace_id IS NULL"),
                    {"ws_id": DEFAULT_WORKSPACE_ID}
                )
            except Exception:
                pass

        try:
            await conn.execute(text("UPDATE jobs SET hiring_company = company WHERE hiring_company IS NULL"))
        except Exception:
            pass

        # Backfill missing source_id on jobs from job_sources
        try:
            await conn.execute(
                text(
                    "UPDATE jobs SET source_id = (SELECT source_id FROM job_sources WHERE job_sources.job_id = jobs.id LIMIT 1) "
                    "WHERE jobs.source_id IS NULL AND jobs.id IN (SELECT job_id FROM job_sources)"
                )
            )
        except Exception:
            pass

        # Backfill source_name_cached from linked sources
        try:
            await conn.execute(
                text(
                    "UPDATE jobs SET source_name_cached = (SELECT COALESCE(sources.custom_name, sources.name) FROM sources WHERE sources.id = jobs.source_id) "
                    "WHERE jobs.source_id IS NOT NULL AND (jobs.source_name_cached IS NULL OR jobs.source_name_cached = '' OR jobs.source_name_cached = 'Direct Web')"
                )
            )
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

# CORS Middleware: allow all HTTP/HTTPS and Chrome extension origins safely with credentials support
app.add_middleware(
    CORSMiddleware,
    allow_origins=[str(origin) for origin in settings.BACKEND_CORS_ORIGINS],
    allow_origin_regex=r"^(https?://.*|chrome-extension://.*)$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def normalize_path_middleware(request: Request, call_next):
    # Normalize double or multiple adjacent slashes in path (e.g., //api/v1 -> /api/v1)
    if "//" in request.scope.get("path", ""):
        import re
        request.scope["path"] = re.sub(r"/+", "/", request.scope["path"])
    return await call_next(request)


# Mount API Routers
app.include_router(api_router, prefix=settings.API_V1_STR)
app.include_router(api_router, prefix="/api/backend/api/v1")
app.include_router(api_router, prefix="/api/backend/v1")
app.include_router(api_router, prefix="/api")
# Also mount extension directly so /extension/status and /api/extension/status resolve without 404
app.include_router(extension.router, prefix="/extension", tags=["Browser Extension Direct"])
app.include_router(extension.router, prefix="/api/extension", tags=["Browser Extension Direct"])


@app.get("/health", tags=["Health"])
@app.get("/api/backend/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "app": settings.PROJECT_NAME,
        "environment": settings.ENVIRONMENT,
        "version": "1.0.0"
    }


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    import logging
    logging.getLogger(__name__).exception(f"Unhandled server error at {request.url.path}: {exc}")
    origin = request.headers.get("origin") or "*"
    headers = {
        "Access-Control-Allow-Origin": origin,
        "Access-Control-Allow-Credentials": "true",
        "Vary": "Origin",
    }
    return JSONResponse(
        status_code=500,
        content={"detail": f"Server Error ({type(exc).__name__}): {str(exc)}"},
        headers=headers,
    )
