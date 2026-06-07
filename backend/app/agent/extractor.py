from __future__ import annotations

from typing import List

from bs4 import BeautifulSoup

from app.schemas import ExtractedRow, ExtractedTable


KNOWN_SECTION_TITLES = {
    "dsid-1": "Roles Outside Government",
    "dsid-2": "Employment Assets",
    "dsid-3": "Employment Agreements",
    "dsid-4": "Compensation",
    "dsid-5": "Spouse's Assets",
    "dsid-6": "Other Assets and Income",
    "dsid-8": "Liabilities",
}


def clean_text(value: str) -> str:
    return " ".join((value or "").split())


def _table_section(table):
    return table.find_parent(["section", "article", "div"]) or table.parent


def _section_id(table) -> str:
    section = table.find_parent("section")
    if section and section.get("id"):
        return str(section.get("id"))
    parent = _table_section(table)
    if parent and parent.get("id"):
        return str(parent.get("id"))
    return ""


def _section_title(table) -> str:
    parent = _table_section(table)
    if parent:
        heading = parent.find(["h1", "h2", "h3", "h4"])
        if heading:
            return clean_text(heading.get_text(" "))
    caption = table.find("caption")
    if caption:
        return clean_text(caption.get_text(" "))
    section_id = _section_id(table)
    if section_id in KNOWN_SECTION_TITLES:
        return KNOWN_SECTION_TITLES[section_id]
    if section_id:
        return section_id
    return "Table"


def extract_tables_from_html(source_url: str, html: str) -> List[ExtractedTable]:
    soup = BeautifulSoup(html or "", "html.parser")
    extracted: List[ExtractedTable] = []

    for table in soup.find_all("table"):
        headers: List[str] = []
        rows: List[ExtractedRow] = []
        title = _section_title(table)
        section_id = _section_id(table) or title
        for tr in table.find_all("tr"):
            cells = [clean_text(cell.get_text(" ")) for cell in tr.find_all(["th", "td"])]
            if not cells or not any(cells):
                continue
            if not headers and tr.find_all("th"):
                headers = cells
                continue
            rows.append(
                ExtractedRow(
                    cells=cells,
                    source_url=source_url,
                    source_section=section_id,
                    confidence=1.0,
                )
            )

        max_columns = max([len(headers)] + [len(row.cells) for row in rows]) if rows or headers else 0
        if max_columns == 0:
            continue
        if not headers:
            headers = ["Column %s" % (index + 1) for index in range(max_columns)]
        elif len(headers) < max_columns:
            headers = headers + ["Extra %s" % (index + 1) for index in range(max_columns - len(headers))]

        extracted.append(
            ExtractedTable(
                title=title,
                headers=headers,
                rows=rows,
                source_url=source_url,
                source_section=section_id,
            )
        )
    return extracted
