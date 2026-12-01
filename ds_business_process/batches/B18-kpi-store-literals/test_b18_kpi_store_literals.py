"""Tests for batch B18, the literals that say "KPI Store", written before kpi-store-literals.csv (validation first,
DSBP-DEC-0011).

* kpi-store-literals.csv equals a fresh run of classify.py on the release core, byte for byte, and its rows are
  exactly the core's literals that say "KPI Store", leaving out the description, which names KPI Store 1.2.
* The README's counts are read from its own lines and match the file: 46 literals on 28 processes, 79 occurrences,
  and the count per field.
* The batch changes no text of the core: the release core is B17's build (B17's test makes the byte comparison), and
  no literal outside the description says "KPI Store 1.2".
"""
from __future__ import annotations

import csv
import importlib.util
import io
import re
from collections import Counter
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef

HERE = Path(__file__).resolve().parent
DSBP = HERE.parents[1]
CORE = DSBP / "ontology" / "core" / "core.ttl"
CSV = HERE / "kpi-store-literals.csv"
README = HERE / "README.md"
CORE_IRI = URIRef("https://w3id.org/mpc/ontology/modules/core")

_spec = importlib.util.spec_from_file_location("b18_classify", HERE / "classify.py")
b18 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b18)

LITERALS, PROCESSES, OCCURRENCES = 46, 28, 79
BY_FIELD = {"scopeNote": 27, "keyInputFlow": 6, "primaryOutputFlow": 6, "editorialNote": 4, "provenance": 3}


def graph() -> rdflib.Graph:
    g = rdflib.Graph()
    g.parse(CORE)
    return g


def read_rows(text: str) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(text)))


def test_the_file_equals_a_fresh_run():
    assert CSV.read_text(encoding="utf-8") == b18.write(CORE)


def test_the_rows_are_exactly_the_literals_that_say_kpi_store():
    g = graph()
    expected = Counter()
    for s, p, o in g:
        if isinstance(o, Literal) and "KPI Store" in str(o) and s != CORE_IRI:
            expected[(b18.local(s), b18.local(p))] += str(o).count("KPI Store")
    rows = read_rows(CSV.read_text(encoding="utf-8"))
    got = Counter({(r["id"], r["field"]): int(r["occurrences"]) for r in rows})
    assert len(rows) == len(got), "one row per literal"
    assert got == expected
    assert all(r["id"].startswith("DSBP-P-") for r in rows), "every literal is on a process"


def test_the_counts():
    rows = read_rows(CSV.read_text(encoding="utf-8"))
    assert len(rows) == LITERALS
    assert len({r["id"] for r in rows}) == PROCESSES
    assert sum(int(r["occurrences"]) for r in rows) == OCCURRENCES
    assert Counter(r["field"] for r in rows) == BY_FIELD


def test_the_readme_states_the_counts():
    lines = README.read_text(encoding="utf-8").splitlines()
    table = {}
    for line in lines:
        m = re.fullmatch(r"\| (\w+) \| (\d+) \|", line)
        if m:
            table[m.group(1)] = int(m.group(2))
    assert table == {**BY_FIELD, "all": LITERALS}
    summary = [l for l in lines if l.startswith("The ") and "literals are on" in l]
    assert summary == [f"The {LITERALS} literals are on {PROCESSES} processes and say \"KPI Store\" {OCCURRENCES} times."]
    still = [l for l in lines if l.startswith("- The ") and "wait for the batch that migrates the KPI Store" in l]
    assert len(still) == 1
    assert re.search(rf"The {LITERALS} literals on {PROCESSES} processes, {OCCURRENCES} occurrences,", still[0])
    kinds = [l for l in lines if re.match(r"\| \([abc]\) ", l)]
    assert len(kinds) == 3 and all(l.split(" | ")[1] == "0" for l in kinds)


def test_no_literal_says_kpi_store_1_2_outside_the_description():
    g = graph()
    for s, p, o in g:
        if isinstance(o, Literal) and "KPI Store 1.2" in str(o):
            assert s == CORE_IRI, (s, p)
