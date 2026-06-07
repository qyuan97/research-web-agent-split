from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, HttpUrl


class CrawlJobRequest(BaseModel):
    url: HttpUrl
    instruction: str = Field(..., min_length=3)
    max_pages: int = Field(default=8, ge=1, le=50)
    max_depth: int = Field(default=1, ge=0, le=3)
    max_chars_per_chunk: int = Field(default=6000, ge=1000, le=20000)
    run_inline: bool = Field(default=False)


class LinkCandidate(BaseModel):
    url: str
    text: str = ""


class CrawledDocument(BaseModel):
    url: str
    title: str = ""
    markdown: str = ""
    html: str = ""
    links: List[LinkCandidate] = Field(default_factory=list)
    status_code: Optional[int] = None
    error: Optional[str] = None


class DocumentChunk(BaseModel):
    source_url: str
    index: int
    text: str


class ExtractionPlan(BaseModel):
    objective: str
    entity_name: str = "record"
    output_mode: Literal["flat_records", "entity_tables"] = "flat_records"
    follow_link_patterns: List[str] = Field(default_factory=list)
    fields: List[str] = Field(default_factory=list)
    table_titles: List[str] = Field(default_factory=list)
    max_tables_per_entity: Optional[int] = None
    confidence: float = Field(default=0.5, ge=0.0, le=1.0)
    rationale: str = ""


class ExtractedRow(BaseModel):
    cells: List[str]
    source_url: str
    source_section: str = ""
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)


class ExtractedTable(BaseModel):
    title: str
    headers: List[str]
    rows: List[ExtractedRow]
    source_url: str
    source_section: str = ""


class EntityResult(BaseModel):
    name: str
    url: str
    tables: List[ExtractedTable] = Field(default_factory=list)
    fields: Dict[str, Any] = Field(default_factory=dict)


class ExtractionResult(BaseModel):
    plan: ExtractionPlan
    documents: List[CrawledDocument] = Field(default_factory=list)
    entities: List[EntityResult] = Field(default_factory=list)
    tables: List[ExtractedTable] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)


class ProgressEvent(BaseModel):
    step: str
    message: str
    created_at: datetime
    metadata: Dict[str, Any] = Field(default_factory=dict)


class ExportFile(BaseModel):
    filename: str
    label: str
    media_type: str
    url: str = ""


class JobRecord(BaseModel):
    id: str
    status: Literal["queued", "running", "done", "failed"]
    url: str
    instruction: str
    created_at: datetime
    updated_at: datetime
    error: Optional[str] = None
    progress: List[ProgressEvent] = Field(default_factory=list)
    exports: List[ExportFile] = Field(default_factory=list)
    result: Optional[ExtractionResult] = None
