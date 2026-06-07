from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional
from urllib.parse import urlparse

from app.agent.extractor import extract_tables_from_html
from app.agent.llm import DeepSeekPlanner
from app.agent.planner import build_rule_based_plan
from app.schemas import CrawledDocument, EntityResult, ExtractionResult
from app.tools.crawler import crawl_url


def _same_host(url: str, candidate: str) -> bool:
    return urlparse(url).netloc == urlparse(candidate).netloc


def _matches_patterns(url: str, patterns: List[str]) -> bool:
    path = urlparse(url).path
    return any(pattern in path for pattern in patterns)


def _entity_name_from_document(document: CrawledDocument) -> str:
    if document.title:
        return document.title
    path = urlparse(document.url).path.rstrip("/").split("/")[-1]
    return path.replace("-", " ").title() if path else document.url


ProgressCallback = Callable[[str, str, Optional[Dict[str, Any]]], None]


def _emit(
    progress: Optional[ProgressCallback],
    step: str,
    message: str,
    metadata: Optional[Dict[str, Any]] = None,
) -> None:
    if progress:
        progress(step, message, metadata or {})


async def run_extraction(
    url: str,
    instruction: str,
    max_pages: int,
    max_depth: int,
    progress: Optional[ProgressCallback] = None,
) -> ExtractionResult:
    _emit(progress, "crawl:entry:start", "Fetching entry page", {"url": url})
    entry = await crawl_url(url)
    _emit(
        progress,
        "crawl:entry:done",
        "Entry page fetched",
        {"url": entry.url, "links": len(entry.links), "error": entry.error},
    )

    _emit(progress, "plan:start", "Building extraction plan", {"instruction": instruction})
    link_urls = [link.url for link in entry.links]
    fallback_plan = build_rule_based_plan(instruction, url, link_urls)
    plan = await DeepSeekPlanner().refine_plan(instruction, url, entry, fallback_plan)
    _emit(
        progress,
        "plan:done",
        "Extraction plan ready",
        {
            "entity": plan.entity_name,
            "mode": plan.output_mode,
            "patterns": plan.follow_link_patterns,
            "confidence": plan.confidence,
        },
    )

    documents: List[CrawledDocument] = [entry]
    if max_depth > 0 and plan.follow_link_patterns:
        _emit(progress, "links:start", "Selecting follow-up pages", {"patterns": plan.follow_link_patterns})
        candidates = []
        seen = {entry.url}
        for link in entry.links:
            if len(candidates) >= max_pages - 1:
                break
            if link.url in seen:
                continue
            if _same_host(entry.url, link.url) and _matches_patterns(link.url, plan.follow_link_patterns):
                seen.add(link.url)
                candidates.append(link.url)
        _emit(progress, "links:done", "Follow-up pages selected", {"count": len(candidates)})
        for candidate in candidates:
            _emit(progress, "crawl:page:start", "Fetching follow-up page", {"url": candidate})
            documents.append(await crawl_url(candidate))
            _emit(progress, "crawl:page:done", "Follow-up page fetched", {"url": candidate})

    tables = []
    entities: List[EntityResult] = []
    warnings: List[str] = []
    _emit(progress, "extract:start", "Extracting tables from crawled pages", {"documents": len(documents)})
    for document in documents:
        if document.error:
            warnings.append("%s: %s" % (document.url, document.error))
            _emit(progress, "extract:skip", "Skipping failed document", {"url": document.url, "error": document.error})
            continue
        doc_tables = extract_tables_from_html(document.url, document.html)
        if plan.max_tables_per_entity:
            doc_tables = doc_tables[: plan.max_tables_per_entity]
        if plan.output_mode == "entity_tables" and document.url != entry.url:
            entities.append(EntityResult(name=_entity_name_from_document(document), url=document.url, tables=doc_tables))
        else:
            tables.extend(doc_tables)
        _emit(
            progress,
            "extract:page:done",
            "Page extraction finished",
            {"url": document.url, "tables": len(doc_tables)},
        )

    if plan.output_mode == "entity_tables" and not entities and tables:
        entities.append(EntityResult(name=_entity_name_from_document(entry), url=entry.url, tables=tables))

    public_documents = [
        document.copy(
            update={
                "html": "",
                "markdown": document.markdown[:4000],
                "links": document.links[:100],
            }
        )
        for document in documents
    ]
    _emit(
        progress,
        "result:done",
        "Structured result ready",
        {"documents": len(public_documents), "entities": len(entities), "tables": len(tables)},
    )
    return ExtractionResult(plan=plan, documents=public_documents, entities=entities, tables=tables, warnings=warnings)
