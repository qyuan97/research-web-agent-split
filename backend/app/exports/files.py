from __future__ import annotations

import csv
import re
from collections import OrderedDict
from pathlib import Path
from typing import Iterable, List, Sequence

from app.schemas import EntityResult, ExportFile, ExtractedTable, ExtractionResult


DICTIONARY_FILENAME = "data_dictionary.md"


def _csv_writer(path: Path):
    handle = path.open("w", newline="", encoding="utf-8-sig")
    return handle, csv.writer(handle)


def _entities(result: ExtractionResult) -> List[EntityResult]:
    if result.entities:
        return result.entities
    if result.tables:
        return [EntityResult(name="Entry page", url=result.tables[0].source_url, tables=result.tables)]
    return []


def _safe_column(value: str, fallback: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", value.strip()).strip("_").lower()
    return cleaned or fallback


def _safe_filename(value: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]+", "_", value.strip()).strip("_").lower()
    return (cleaned or "dataset")[:90] + ".csv"


def _unique(values: Iterable[str]) -> List[str]:
    seen: OrderedDict[str, None] = OrderedDict()
    for value in values:
        if value not in seen:
            seen[value] = None
    return list(seen)


def _table_groups(entities: Sequence[EntityResult]) -> OrderedDict[str, List[tuple[int, EntityResult, ExtractedTable]]]:
    groups: OrderedDict[str, List[tuple[int, EntityResult, ExtractedTable]]] = OrderedDict()
    for entity_rank, entity in enumerate(entities, start=1):
        for table in entity.tables:
            title = table.title or "Records"
            groups.setdefault(title, []).append((entity_rank, entity, table))
    return groups


def _headers_for_group(
    items: Sequence[tuple[int, EntityResult, ExtractedTable]],
    requested_fields: Sequence[str],
) -> List[str]:
    headers: List[str] = []
    for _, _, table in items:
        for index, header in enumerate(table.headers, start=1):
            headers.append(_safe_column(header, "column_%s" % index))
    unique_headers = _unique(headers)
    if not requested_fields:
        return unique_headers
    requested = [_safe_column(field, field) for field in requested_fields]
    filtered = [
        header
        for header in unique_headers
        if any(field in header or header in field for field in requested)
    ]
    return filtered or unique_headers


def _row_value(table: ExtractedTable, row_cells: Sequence[str], output_header: str) -> str:
    for index, header in enumerate(table.headers):
        if _safe_column(header, "column_%s" % (index + 1)) == output_header:
            return row_cells[index] if index < len(row_cells) else ""
    return ""


def _write_entities_csv(entities: Sequence[EntityResult], export_dir: Path) -> ExportFile:
    filename = "entities.csv"
    handle, writer = _csv_writer(export_dir / filename)
    with handle:
        writer.writerow(["entity_rank", "entity_name", "profile_url", "table_count", "row_count"])
        for rank, entity in enumerate(entities, start=1):
            writer.writerow(
                [
                    rank,
                    entity.name,
                    entity.url,
                    len(entity.tables),
                    sum(len(table.rows) for table in entity.tables),
                ]
            )
    return ExportFile(filename=filename, label="Entities", media_type="text/csv")


def _write_table_group_csv(
    title: str,
    items: Sequence[tuple[int, EntityResult, ExtractedTable]],
    export_dir: Path,
    requested_fields: Sequence[str],
) -> ExportFile:
    filename = _safe_filename(title)
    headers = _headers_for_group(items, requested_fields)
    base_headers = ["entity_rank", "entity_name", "profile_url", "row_number", "source_url"]
    handle, writer = _csv_writer(export_dir / filename)
    with handle:
        writer.writerow([*base_headers, *headers])
        for entity_rank, entity, table in items:
            if not table.rows:
                writer.writerow([entity_rank, entity.name, entity.url, 0, table.source_url, *([""] * len(headers))])
                continue
            for row_number, row in enumerate(table.rows, start=1):
                writer.writerow(
                    [
                        entity_rank,
                        entity.name,
                        entity.url,
                        row_number,
                        row.source_url or table.source_url,
                        *[_row_value(table, row.cells, header) for header in headers],
                    ]
                )
    return ExportFile(filename=filename, label=title, media_type="text/csv")


def _write_data_dictionary(
    result: ExtractionResult,
    entities: Sequence[EntityResult],
    files: Sequence[ExportFile],
    export_dir: Path,
) -> ExportFile:
    table_count = sum(len(entity.tables) for entity in entities)
    row_count = sum(len(table.rows) for entity in entities for table in entity.tables)
    file_lines = "\n".join("- `%s`：%s" % (file.filename, file.label) for file in files)
    dictionary = export_dir / DICTIONARY_FILENAME
    dictionary.write_text(
        """# Research Web Agent 数据说明

## 统计信息

- 抽取目标：`{objective}`
- 实体类型：`{entity}`
- 实体数量：`{entity_count}`
- 表格数量：`{table_count}`
- 主明细行数：`{row_count}`

## 本次生成的文件

{file_lines}
- `{dictionary}`：本说明文件。

## 通用字段解释

- `entity_rank`：本次结果中的实体顺序。
- `entity_name`：实体名称。
- `profile_url`：实体来源页面。
- `row_number`：当前行在该 CSV 对应表格内的行号；空表为 `0`。
- `source_url`：该行数据来源页面。

## 动态字段解释

除通用字段外，每个表格类 CSV 会根据网页表头自动生成字段。例如网页表头是 `Asset`、`Value`，对应 CSV 字段会是 `asset`、`value`。字段数量和名称由本次输入任务与实际抽取到的表格决定，并非固定模板。
""".format(
            objective=result.plan.objective,
            entity=result.plan.entity_name,
            entity_count=len(entities),
            table_count=table_count,
            row_count=row_count,
            file_lines=file_lines or "- 无 CSV 文件",
            dictionary=DICTIONARY_FILENAME,
        ),
        encoding="utf-8",
    )
    return ExportFile(filename=DICTIONARY_FILENAME, label="Data dictionary", media_type="text/markdown")


def write_result_files(result: ExtractionResult, export_dir: Path) -> List[ExportFile]:
    export_dir.mkdir(parents=True, exist_ok=True)
    entities = _entities(result)
    files: List[ExportFile] = []

    if entities:
        files.append(_write_entities_csv(entities, export_dir))

    for title, items in _table_groups(entities).items():
        files.append(_write_table_group_csv(title, items, export_dir, result.plan.fields))

    files.append(_write_data_dictionary(result, entities, files, export_dir))
    return files
