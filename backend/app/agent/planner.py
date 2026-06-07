from __future__ import annotations

import re
from typing import Iterable, List
from urllib.parse import urlparse

from app.schemas import ExtractionPlan


PERSON_HINTS = ("人头", "每个人", "人员", "person", "people", "profile", "appointee")
TABLE_HINTS = ("表", "table", "tables", "分类")


def _same_host_paths(start_url: str, links: Iterable[str]) -> List[str]:
    start_host = urlparse(start_url).netloc
    paths: List[str] = []
    for link in links:
        parsed = urlparse(link)
        if parsed.netloc and parsed.netloc != start_host:
            continue
        if parsed.path:
            paths.append(parsed.path)
    return paths


def _common_detail_pattern(paths: List[str]) -> List[str]:
    candidates = [path for path in paths if path.count("/") >= 2]
    for marker in ("/appointees/", "/people/", "/person/", "/profiles/", "/officials/", "/members/"):
        if any(marker in path for path in candidates):
            return [marker]
    return []


def build_rule_based_plan(user_request: str, start_url: str, links: Iterable[str]) -> ExtractionPlan:
    request_lower = user_request.lower()
    wants_people = any(hint in request_lower for hint in PERSON_HINTS)
    wants_tables = any(hint in request_lower for hint in TABLE_HINTS)
    table_count_match = re.search(r"(\d+)\s*(?:张|个)?\s*表", user_request)
    max_tables = int(table_count_match.group(1)) if table_count_match else None

    paths = _same_host_paths(start_url, links)
    follow_patterns = _common_detail_pattern(paths)

    if wants_people:
        entity_name = "person"
    else:
        entity_name = "record"

    output_mode = "entity_tables" if wants_people and wants_tables else "flat_records"
    confidence = 0.75 if follow_patterns or wants_people or wants_tables else 0.45

    return ExtractionPlan(
        objective=user_request,
        entity_name=entity_name,
        output_mode=output_mode,
        follow_link_patterns=follow_patterns,
        max_tables_per_entity=max_tables,
        confidence=confidence,
        rationale="Rule-based bootstrap plan. DeepSeek can refine it when DEEPSEEK_API_KEY is configured.",
    )
