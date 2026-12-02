"""Tests for batch B18, the literals that say "KPI Store", written before kpi-store-literals.csv (validation first,
DSBP-DEC-0011).

* kpi-store-literals.csv equals a fresh run of classify.py on the release core, byte for byte, and its rows are
  exactly the core's literals that say "KPI Store", leaving out the description, which names KPI Store 1.2.
* The README's counts are read from its own lines and match the file: 46 literals on 28 processes, 79 occurrences,
  and the count per field.
* The README's other statements of the count (the intro, the heading and "So all 46 wait") give 46, and its
  "Still open" gives the 13 literals on 11 processes that say "KPI workstream" without "KPI Store", as the core does.
* The batch changes no text of the core: the release core is B17's build (B17's test makes the byte comparison), and
  no literal outside the description says "KPI Store 1.2".

Note of 2026-12-02: batch B45 (DSBP-DEC-0120) lifts Marketing steps into their parents' scope notes word for word, so
some of these literals now sit on the parents, with the same 79 occurrences. This test now reads the core as batch
B17 builds it, the core this record describes, and not the release core; B45's test checks the release core's count.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import re
import tempfile
from collections import Counter
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef

HERE = Path(__file__).resolve().parent
DSBP = HERE.parents[1]
_b17_spec = importlib.util.spec_from_file_location("b18_b17_build_candidate",
                                                    HERE.parent / "B17-core-header" / "build_candidate.py")
b17 = importlib.util.module_from_spec(_b17_spec)
_b17_spec.loader.exec_module(b17)
_BUILT = tempfile.mkdtemp(prefix="b18-")
CORE = Path(_BUILT) / "core.ttl"  # the core as B17 builds it, the core this record describes (note of 2026-12-02)
b17.build()[0].serialize(CORE, format="turtle")
CSV = HERE / "kpi-store-literals.csv"
README = HERE / "README.md"
CORE_IRI = URIRef("https://w3id.org/mpc/ontology/modules/core")

_spec = importlib.util.spec_from_file_location("b18_classify", HERE / "classify.py")
b18 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b18)

LITERALS, PROCESSES, OCCURRENCES = 46, 28, 79
WORKSTREAM_ONLY, WORKSTREAM_PROCESSES = 13, 11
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


def test_the_readme_states_the_count_everywhere():
    lines = README.read_text(encoding="utf-8").splitlines()
    intro = [l for l in lines if "other literals of the core say \"KPI Store\"" in l]
    assert len(intro) == 1 and re.search(r"found that (\d+) other literals", intro[0]).group(1) == str(LITERALS)
    heading = [l for l in lines if l.startswith("## What the ") and l.endswith(" literals mean")]
    assert heading == [f"## What the {LITERALS} literals mean"]
    wait = [l for l in lines if l.startswith("So all ") and " wait" in l]
    assert len(wait) == 1 and re.match(r"So all (\d+) wait", wait[0]).group(1) == str(LITERALS)


def test_the_workstream_only_literals_are_counted():
    g = graph()
    hits = [(s, p) for s, p, o in g
            if isinstance(o, Literal) and "KPI workstream" in str(o) and "KPI Store" not in str(o)]
    assert len(hits) == WORKSTREAM_ONLY
    assert len({s for s, _ in hits}) == WORKSTREAM_PROCESSES
    lines = README.read_text(encoding="utf-8").splitlines()
    still = [l for l in lines if l.startswith("- The record finds the string")]
    assert len(still) == 1
    m = re.search(r"(\d+) literals on (\d+) processes say \"KPI workstream\"", still[0])
    assert m and (int(m.group(1)), int(m.group(2))) == (WORKSTREAM_ONLY, WORKSTREAM_PROCESSES)
