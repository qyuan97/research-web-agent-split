from app.agent.planner import build_rule_based_plan
from app.agent.chunking import chunk_document
from app.agent.extractor import extract_tables_from_html


def test_rule_based_plan_detects_people_and_table_target_from_chinese_request():
    plan = build_rule_based_plan(
        user_request="按人头爬取，每个人按照网站分类的表爬取7张表",
        start_url="https://projects.propublica.org/trump-team-financial-disclosures/",
        links=[
            "https://projects.propublica.org/trump-team-financial-disclosures/appointees/alexander-woodcock/",
            "https://projects.propublica.org/trump-team-financial-disclosures/about/",
        ],
    )

    assert plan.entity_name == "person"
    assert plan.max_tables_per_entity == 7
    assert plan.follow_link_patterns == ["/appointees/"]
    assert plan.output_mode == "entity_tables"


def test_chunk_document_preserves_source_and_respects_size_limit():
    chunks = chunk_document(
        url="https://example.test/report",
        text="\n\n".join([f"section {index} " + ("x" * 120) for index in range(8)]),
        max_chars=260,
    )

    assert len(chunks) > 1
    assert all(chunk.source_url == "https://example.test/report" for chunk in chunks)
    assert all(len(chunk.text) <= 260 for chunk in chunks)
    assert chunks[0].index == 0


def test_extract_tables_from_html_returns_headers_rows_and_source_section():
    html = """
    <html>
      <body>
        <section id="assets">
          <h2>Employment Assets</h2>
          <table>
            <tr><th>Asset</th><th>Value</th></tr>
            <tr><td>Example Fund</td><td>$1,000</td></tr>
          </table>
        </section>
      </body>
    </html>
    """

    tables = extract_tables_from_html("https://example.test/person", html)

    assert len(tables) == 1
    assert tables[0].title == "Employment Assets"
    assert tables[0].headers == ["Asset", "Value"]
    assert tables[0].rows[0].cells == ["Example Fund", "$1,000"]
    assert tables[0].source_url == "https://example.test/person"


def test_extract_tables_from_html_uses_known_section_id_as_table_title():
    html = """
    <section id="dsid-2">
      <table>
        <tr><th>Asset</th><th>Value</th></tr>
        <tr><td>Example Fund</td><td>$1,000</td></tr>
      </table>
    </section>
    """

    tables = extract_tables_from_html("https://example.test/person", html)

    assert tables[0].title == "Employment Assets"
    assert tables[0].source_section == "dsid-2"
