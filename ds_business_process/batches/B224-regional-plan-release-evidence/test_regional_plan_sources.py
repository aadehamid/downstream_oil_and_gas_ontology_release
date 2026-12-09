"""Check the publisher records for regional planning and execution evidence."""

import csv
from pathlib import Path


HERE = Path(__file__).resolve().parent


def test_regional_sources_preserve_the_distinct_document_versions_and_locators():
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as stream:
        evidence = {row["key"]: row for row in csv.DictReader(stream)}
    with (HERE.parents[1] / "registers/sources.csv").open(encoding="utf-8", newline="") as stream:
        register = {row["key"]: row for row in csv.DictReader(stream)}

    assert {key: row["version"] for key, row in evidence.items()} == {
        "ecuador-petroecuador-import-program-audit": "Report DNAI-AI-0230-2018, printed pp. 24–25",
        "petroperu-distribution-responsibilities-2021": "May 2021, Memorando GGRL-1438-2021, articles 117 and 118(a)",
        "india-cag-primary-logistics-audit-2022": "Report No. 13 of 2022, sections 3.1 C and 3.4, printed pp. 9 and 16",
    }
    for key, capture in evidence.items():
        recorded = register[key]
        assert recorded["address"] == capture["url"]
        assert recorded["publisher"] == capture["publisher"]
        assert recorded["version"] == capture["version"]
        assert recorded["listed_in"] == f"batches/{HERE.name}/sources.csv"
