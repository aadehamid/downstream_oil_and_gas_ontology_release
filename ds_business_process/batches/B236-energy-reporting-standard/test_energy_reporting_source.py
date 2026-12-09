"""Keep the exact UN statistical recommendation identifiable in the register."""
import csv
from pathlib import Path

HERE = Path(__file__).resolve().parent
REGISTER = HERE.parents[1] / "registers/sources.csv"


def test_un_ires_preserves_document_symbol_and_scope():
    with REGISTER.open(newline="", encoding="utf-8") as stream:
        rows = [row for row in csv.DictReader(stream) if row["key"] == "un-ires-2018"]
    (source,) = rows
    assert source["listed_in"] == f"batches/{HERE.name}/sources.csv"
    assert "ST/ESA/STAT/SER.M/93" in source["version"] and "7.46" in source["version"]
    assert source["kind"] == "international statistical recommendations"
    assert source["status"] == "read" and source["cited_by"] == "0"
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    assert source["address"] in readme and "ST/ESA/STAT/SER.M/93" in readme
