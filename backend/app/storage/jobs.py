from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from app.schemas import ExportFile, ExtractionResult, JobRecord, ProgressEvent


SCHEMA = """
CREATE TABLE IF NOT EXISTS jobs (
    id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    url TEXT NOT NULL,
    instruction TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    error TEXT,
    progress_json TEXT,
    exports_json TEXT,
    result_json TEXT
);
"""


class JobStore:
    def __init__(self, database_path: Path):
        self.database_path = database_path

    def init(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(str(self.database_path)) as conn:
            conn.execute(SCHEMA)
            columns = {row[1] for row in conn.execute("PRAGMA table_info(jobs)").fetchall()}
            if "progress_json" not in columns:
                conn.execute("ALTER TABLE jobs ADD COLUMN progress_json TEXT")
            if "exports_json" not in columns:
                conn.execute("ALTER TABLE jobs ADD COLUMN exports_json TEXT")

    def create(self, job_id: str, url: str, instruction: str) -> JobRecord:
        now = datetime.utcnow()
        progress = [
            ProgressEvent(
                step="created",
                message="Job accepted",
                created_at=now,
                metadata={"url": url},
            )
        ]
        with sqlite3.connect(str(self.database_path)) as conn:
            conn.execute(
                (
                    "INSERT INTO jobs (id, status, url, instruction, created_at, updated_at, progress_json) "
                    "VALUES (?, ?, ?, ?, ?, ?, ?)"
                ),
                (
                    job_id,
                    "queued",
                    url,
                    instruction,
                    now.isoformat(),
                    now.isoformat(),
                    json.dumps([event.model_dump() for event in progress], default=str),
                ),
            )
        return JobRecord(
            id=job_id,
            status="queued",
            url=url,
            instruction=instruction,
            created_at=now,
            updated_at=now,
            progress=progress,
        )

    def add_progress(
        self,
        job_id: str,
        step: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> None:
        now = datetime.utcnow()
        with sqlite3.connect(str(self.database_path)) as conn:
            row = conn.execute("SELECT progress_json FROM jobs WHERE id = ?", (job_id,)).fetchone()
            events: List[Dict[str, Any]] = json.loads(row[0]) if row and row[0] else []
            events.append(
                ProgressEvent(
                    step=step,
                    message=message,
                    created_at=now,
                    metadata=metadata or {},
                ).model_dump()
            )
            conn.execute(
                "UPDATE jobs SET progress_json = ?, updated_at = ? WHERE id = ?",
                (json.dumps(events, default=str), now.isoformat(), job_id),
            )

    def update(
        self,
        job_id: str,
        status: str,
        error: Optional[str] = None,
        result: Optional[ExtractionResult] = None,
        exports: Optional[List[ExportFile]] = None,
    ) -> None:
        result_json = result.model_dump_json() if result else None
        exports_json = json.dumps([item.model_dump() for item in exports], default=str) if exports is not None else None
        with sqlite3.connect(str(self.database_path)) as conn:
            conn.execute(
                "UPDATE jobs SET status = ?, error = ?, result_json = ?, exports_json = ?, updated_at = ? WHERE id = ?",
                (status, error, result_json, exports_json, datetime.utcnow().isoformat(), job_id),
            )

    def get(self, job_id: str) -> Optional[JobRecord]:
        with sqlite3.connect(str(self.database_path)) as conn:
            row = conn.execute(
                (
                    "SELECT id, status, url, instruction, created_at, updated_at, error, progress_json, result_json "
                    ", exports_json FROM jobs WHERE id = ?"
                ),
                (job_id,),
            ).fetchone()
        if not row:
            return None
        progress = [ProgressEvent.model_validate(item) for item in json.loads(row[7])] if row[7] else []
        result = ExtractionResult.model_validate(json.loads(row[8])) if row[8] else None
        exports = [ExportFile.model_validate(item) for item in json.loads(row[9])] if row[9] else []
        return JobRecord(
            id=row[0],
            status=row[1],
            url=row[2],
            instruction=row[3],
            created_at=datetime.fromisoformat(row[4]),
            updated_at=datetime.fromisoformat(row[5]),
            error=row[6],
            progress=progress,
            exports=exports,
            result=result,
        )
