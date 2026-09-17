import asyncio
import json
import time
from typing import Any, Dict, List, Optional
from app.core.config import settings

# In-memory store fallback for zero-dependency standalone execution
_IN_MEMORY_TELEMETRY: Dict[str, Dict[str, Any]] = {}
_ACTIVE_RUNS: Dict[str, Dict[str, Any]] = {}
_STOP_REQUESTS: set = set()


class TelemetryTracker:
    @classmethod
    async def get_redis_client(cls):
        try:
            import redis.asyncio as aioredis
            return aioredis.from_url(settings.REDIS_URL, decode_responses=True)
        except Exception:
            return None

    @classmethod
    async def update_progress(
        cls,
        run_id: str,
        source_id: int,
        source_name: str,
        status: str = "RUNNING",
        elapsed_seconds: int = 0,
        pages_scanned: int = 1,
        current_job_title: Optional[str] = None,
        jobs_discovered: int = 0,
        jobs_matching: int = 0,
        jobs_new: int = 0,
        jobs_duplicate: int = 0,
        errors_count: int = 0,
    ):
        data = {
            "run_id": str(run_id),
            "source_id": source_id,
            "source_name": source_name,
            "status": status,
            "elapsed_seconds": elapsed_seconds,
            "pages_scanned": pages_scanned,
            "current_job_title": current_job_title,
            "jobs_discovered": jobs_discovered,
            "jobs_matching": jobs_matching,
            "jobs_new": jobs_new,
            "jobs_duplicate": jobs_duplicate,
            "errors_count": errors_count,
            "updated_at": time.time(),
        }

        # Store in-memory with multi-key index for instant client lookup
        _IN_MEMORY_TELEMETRY[str(run_id)] = data
        _IN_MEMORY_TELEMETRY[str(source_id)] = data
        _IN_MEMORY_TELEMETRY[f"source_{source_id}"] = data
        if status == "RUNNING":
            _ACTIVE_RUNS[str(run_id)] = data
            _ACTIVE_RUNS[str(source_id)] = data
        else:
            _ACTIVE_RUNS.pop(str(run_id), None)
            _ACTIVE_RUNS.pop(str(source_id), None)

        # Store in Redis if available
        client = await cls.get_redis_client()
        if client:
            try:
                key = f"scrape_run:{run_id}:progress"
                await client.set(key, json.dumps(data), ex=3600)
                await client.close()
            except Exception:
                pass

    @classmethod
    async def get_progress(cls, run_id: str) -> Optional[Dict[str, Any]]:
        client = await cls.get_redis_client()
        if client:
            try:
                key = f"scrape_run:{run_id}:progress"
                raw = await client.get(key)
                await client.close()
                if raw:
                    return json.loads(raw)
            except Exception:
                pass

        return _IN_MEMORY_TELEMETRY.get(str(run_id))

    @classmethod
    async def list_active_runs(cls) -> List[Dict[str, Any]]:
        return list(_ACTIVE_RUNS.values())

    @classmethod
    def request_stop(cls, identifier: Any) -> None:
        """Flags a source_id or run_id to stop execution."""
        _STOP_REQUESTS.add(str(identifier))

    @classmethod
    def is_stopped(cls, identifier: Any) -> bool:
        """Checks if a stop has been requested for a source_id or run_id."""
        return str(identifier) in _STOP_REQUESTS

    @classmethod
    def clear_stop(cls, identifier: Any) -> None:
        """Clears the stop flag when starting a fresh run."""
        _STOP_REQUESTS.discard(str(identifier))

