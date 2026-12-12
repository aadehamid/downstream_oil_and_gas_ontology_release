import csv
from pathlib import Path


BATCH = Path(__file__).resolve().parent
PROJECT = BATCH.parents[1]


def test_formal_sources_remain_attached_to_the_four_placements():
    with (BATCH / "sources.csv").open(encoding="utf-8", newline="") as stream:
        sources = {row["key"]: row["url"] for row in csv.DictReader(stream)}
    register = PROJECT / "research/peer-hierarchy-evidence.csv"
    with register.open(encoding="utf-8", newline="") as stream:
        placements = {row["process_id"]: row for row in csv.DictReader(stream)}

    expected = {
        "DSBP-P-000864": ("iscc-eu-205-ghg-emissions-v42",),
        "DSBP-P-000730": ("gri-11-oil-gas-2021-v11", "ifc-refinery-ehs-2016"),
        "DSBP-P-000731": (
            "api-2350-fifth-edition",
            "imo-oprc-1990-treaty",
            "ifc-refinery-ehs-2016",
            "ifc-petroleum-terminals-ehs-2007",
            "ipieca-iogp-spill-contingency",
            "gri-11-oil-gas-2021-v11",
        ),
        "DSBP-P-000732": ("gri-11-oil-gas-2021-v11", "gri-306-waste-2020", "ifc-refinery-ehs-2016"),
    }
    for process, keys in expected.items():
        urls = set(placements[process]["primary_urls"].split(" | "))
        assert {sources[key] for key in keys} <= urls, process
