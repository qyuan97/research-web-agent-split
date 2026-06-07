from app.exports.files import write_result_files
from app.schemas import (
    EntityResult,
    ExtractedRow,
    ExtractedTable,
    ExtractionPlan,
    ExtractionResult,
)


def test_write_result_files_creates_dynamic_csvs_by_table_type(tmp_path):
    result = ExtractionResult(
        plan=ExtractionPlan(
            objective="按人头爬取，每个人按照网站分类的表爬取7张表",
            entity_name="person",
            output_mode="entity_tables",
            max_tables_per_entity=7,
        ),
        entities=[
            EntityResult(
                name="Jane Example",
                url="https://example.test/people/jane/",
                tables=[
                    ExtractedTable(
                        title="Employment Assets",
                        headers=["Asset", "Value"],
                        rows=[
                            ExtractedRow(
                                cells=["Example Fund", "$1,000"],
                                source_url="https://example.test/people/jane/",
                                source_section="Employment Assets",
                            )
                        ],
                        source_url="https://example.test/people/jane/",
                        source_section="Employment Assets",
                    ),
                    ExtractedTable(
                        title="Liabilities",
                        headers=["Creditor", "Amount"],
                        rows=[
                            ExtractedRow(
                                cells=["Example Bank", "$2,000"],
                                source_url="https://example.test/people/jane/",
                                source_section="Liabilities",
                            )
                        ],
                        source_url="https://example.test/people/jane/",
                        source_section="Liabilities",
                    ),
                ],
            )
        ],
    )

    files = write_result_files(result, tmp_path)

    assert [file.filename for file in files] == [
        "entities.csv",
        "employment_assets.csv",
        "liabilities.csv",
        "data_dictionary.md",
    ]
    assert (tmp_path / "entities.csv").read_text(encoding="utf-8-sig").splitlines()[0] == (
        "entity_rank,entity_name,profile_url,table_count,row_count"
    )
    assets = (tmp_path / "employment_assets.csv").read_text(encoding="utf-8-sig")
    assert assets.splitlines()[0] == "entity_rank,entity_name,profile_url,row_number,source_url,asset,value"
    assert "Example Fund" in assets
    liabilities = (tmp_path / "liabilities.csv").read_text(encoding="utf-8-sig")
    assert "creditor,amount" in liabilities
    assert "Example Bank" in liabilities
    assert "动态字段解释" in (tmp_path / "data_dictionary.md").read_text(encoding="utf-8")


def test_write_result_files_prefers_requested_fields_when_available(tmp_path):
    result = ExtractionResult(
        plan=ExtractionPlan(
            objective="只要资产名称",
            entity_name="person",
            output_mode="entity_tables",
            fields=["asset"],
        ),
        entities=[
            EntityResult(
                name="Jane Example",
                url="https://example.test/people/jane/",
                tables=[
                    ExtractedTable(
                        title="Employment Assets",
                        headers=["Asset", "Value"],
                        rows=[
                            ExtractedRow(
                                cells=["Example Fund", "$1,000"],
                                source_url="https://example.test/people/jane/",
                            )
                        ],
                        source_url="https://example.test/people/jane/",
                    )
                ],
            )
        ],
    )

    write_result_files(result, tmp_path)

    assets = (tmp_path / "employment_assets.csv").read_text(encoding="utf-8-sig")
    assert assets.splitlines()[0] == "entity_rank,entity_name,profile_url,row_number,source_url,asset"
    assert "$1,000" not in assets
