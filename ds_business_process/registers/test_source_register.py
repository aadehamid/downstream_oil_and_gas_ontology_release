"""Tests for the combined source register, written before it (validation first, DSBP-DEC-0011).

* `sources.csv` and `sources.md` are what `build_source_register.py` writes from the lists it reads, byte for byte,
  so the register cannot drift from them.
* Every source the working core cites (`dcterms:source`) has a row, and each row's count of citing concepts is right.
* Each key and each address is on one row only.
* A source that is not fit to stand as evidence on its own is flagged: 1.2's partial, unverified, not-found and
  paywalled sources, and the source author's answers 1.2 cites.
* The build refuses a cited source that no list holds.
"""
from __future__ import annotations

import csv
import importlib.util
from collections import Counter
from pathlib import Path

import pytest
import rdflib
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent

_spec = importlib.util.spec_from_file_location("build_source_register", HERE / "build_source_register.py")
reg = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(reg)


@pytest.fixture(scope="module")
def core():
    g = rdflib.Graph()
    g.parse(reg.CORE, format="turtle")
    return g


@pytest.fixture(scope="module")
def rows(core):
    return reg.build_rows(core)


def test_files_are_what_the_script_writes(rows):
    csv_text, md_text = reg.render(rows)
    assert reg.OUT_CSV.read_text(encoding="utf-8") == csv_text, "sources.csv is stale: run build_source_register.py"
    assert reg.OUT_MD.read_text(encoding="utf-8") == md_text, "sources.md is stale: run build_source_register.py"


def test_every_cited_source_has_a_row_with_the_right_count(core, rows):
    cited = Counter()
    for s, o in set(core.subject_objects(DCTERMS.source)):
        cited[str(o)] += 1
    by_address = {}
    for r in rows:
        for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))]:
            by_address[a] = r
    missing = sorted(set(cited) - set(by_address))
    assert not missing, f"cited but in no list: {missing}"
    for r in rows:
        n = sum(cited[a] for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))])
        assert int(r["cited_by"]) == n, r["key"]


def test_keys_and_addresses_are_unique(rows):
    keys = Counter(r["key"] for r in rows)
    assert not [k for k, n in keys.items() if n > 1]
    addresses = Counter(a for r in rows for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))] if a)
    assert not [a for a, n in addresses.items() if n > 1]


def test_sources_unfit_alone_are_flagged(rows):
    for r in rows:
        unfit = r["status"] in {"partial", "unverified", "not-found", "verified-paywalled", "author's answer"}
        assert bool(r["flag"]) == unfit, r["key"]
    flagged = Counter(r["status"] for r in rows if r["flag"])
    assert flagged == Counter({"partial": 9, "unverified": 7, "verified-paywalled": 4, "not-found": 2,
                               "author's answer": 2})


def test_a_cited_source_in_no_list_is_refused(core):
    g = rdflib.Graph()
    for t in core:
        g.add(t)
    g.add((rdflib.URIRef("https://example.org/p"), DCTERMS.source, rdflib.URIRef("https://example.org/unlisted")))
    with pytest.raises(ValueError, match="unlisted"):
        reg.build_rows(g)


def test_csv_columns():
    with reg.OUT_CSV.open(newline="", encoding="utf-8") as fh:
        assert csv.DictReader(fh).fieldnames == reg.COLUMNS
