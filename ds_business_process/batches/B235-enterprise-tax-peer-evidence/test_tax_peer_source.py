"""Keep the operator example visible without turning it into normative evidence."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTER = HERE.parents[1] / "registers/sources.csv"


def test_neste_is_indexed_as_corroborating_group_evidence():
    with REGISTER.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["key"] == "neste-2025-tax-footprint"]
    (source,) = rows
    assert source["listed_in"] == f"batches/{HERE.name}/sources.csv"
    assert source["publisher"] == "Neste" and source["kind"] == "operator report"
    assert "PDF pp. 5 to 7" in source["version"]
    assert source["status"] == "read" and source["cited_by"] == "0"
    assert source["address"] in (HERE / "README.md").read_text(encoding="utf-8")
