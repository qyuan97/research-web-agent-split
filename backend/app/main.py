from __future__ import annotations

import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from typing import AsyncIterator

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

from app.config import settings
from app.exports.files import write_result_files
from app.schemas import CrawlJobRequest, JobRecord
from app.service import run_extraction
from app.storage.jobs import JobStore


BASE_DIR = Path(__file__).resolve().parent.parent
EXPORT_ROOT = BASE_DIR / "data" / "exports"
store = JobStore(settings.database_path)


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    store.init()
    yield


app = FastAPI(title="Research Web Agent", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.allowed_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def index() -> dict:
    return {
        "service": settings.app_name,
        "mode": "api-only",
        "endpoints": ["/health", "/api/jobs", "/api/jobs/{job_id}", "/api/jobs/{job_id}/exports/{filename}"],
    }


@app.get("/health")
async def health() -> dict:
    return {"ok": True, "service": settings.app_name}


async def _execute_job(job_id: str, request: CrawlJobRequest) -> None:
    store.update(job_id, "running")
    store.add_progress(job_id, "running", "Job started")
    try:
        result = await run_extraction(
            url=str(request.url),
            instruction=request.instruction,
            max_pages=request.max_pages,
            max_depth=request.max_depth,
            progress=lambda step, message, metadata=None: store.add_progress(job_id, step, message, metadata),
        )
        store.add_progress(job_id, "exports:start", "Writing downloadable result files")
        export_dir = EXPORT_ROOT / job_id
        exports = write_result_files(result, export_dir)
        exports = [
            item.copy(update={"url": "/api/jobs/%s/exports/%s" % (job_id, item.filename)})
            for item in exports
        ]
        store.add_progress(job_id, "exports:done", "Download files ready", {"files": [item.filename for item in exports]})
        store.add_progress(job_id, "done", "Job completed")
        store.update(job_id, "done", result=result, exports=exports)
    except Exception as exc:
        store.add_progress(job_id, "failed", "Job failed", {"error": str(exc)})
        store.update(job_id, "failed", error=str(exc))


@app.post("/api/jobs", response_model=JobRecord)
async def create_job(request: CrawlJobRequest, background_tasks: BackgroundTasks) -> JobRecord:
    store.init()
    job_id = uuid.uuid4().hex
    job = store.create(job_id, str(request.url), request.instruction)
    if request.run_inline:
        await _execute_job(job_id, request)
    else:
        background_tasks.add_task(_execute_job, job_id, request)
    refreshed = store.get(job_id)
    if not refreshed:
        raise HTTPException(status_code=500, detail="job disappeared")
    return refreshed


@app.get("/api/jobs/{job_id}", response_model=JobRecord)
async def get_job(job_id: str) -> JobRecord:
    store.init()
    job = store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return job


@app.get("/api/jobs/{job_id}/exports/{filename}")
async def download_export(job_id: str, filename: str) -> FileResponse:
    store.init()
    job = store.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    if filename not in {export.filename for export in job.exports}:
        raise HTTPException(status_code=404, detail="export file not found")
    path = EXPORT_ROOT / job_id / filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="export file not ready")
    media_type = "text/markdown" if filename.endswith(".md") else "text/csv"
    return FileResponse(path, media_type=media_type, filename=filename)
