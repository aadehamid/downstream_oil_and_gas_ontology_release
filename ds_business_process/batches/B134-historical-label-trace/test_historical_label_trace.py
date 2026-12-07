"""Verify trace coverage and avoid equating historical preferred labels with current aliases."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import read_terms

HERE = Path(__file__).resolve().parent
BUILD = runpy.run_path(str(HERE / "build_trace.py"))
TOOLS = BUILD["FILES_MAP"]
REPO, BASELINE = BUILD["REPO"], BUILD["BASELINE"]
ORIGINAL_DIR = BUILD["ORIGINAL_DIR"]
LEDGER = BUILD["PROJECT"] / "migration/historical-label-trace-files.csv"


def test_every_table_row_has_a_verified_role():
    with (HERE / "label-trace.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == list(BUILD["TRACE_FIELDS"])
        rows = list(reader)
    latest = (row for row in rows if row["predecessor_path"].endswith("label-dispositions-v1.2.csv"))
    assert Counter(row["label_role"] for row in latest) == {"alias": 75, "prior": 25, "excluded-process": 4}
    assert len(rows) == 298
    assert len({(row["predecessor_path"], row["data_row"]) for row in rows}) == len(rows)
    assert (HERE / "label-trace.csv").read_bytes() == BUILD["build"]().encode("utf-8")


def test_the_five_archives_match_exact_git_receipts_and_ledger():
    with (HERE / "history.csv").open(newline="", encoding="utf-8") as stream:
        receipts = list(csv.DictReader(stream))
    modes = {path: mode for path, mode in TOOLS["baseline_modes"](REPO).items() if path.startswith(ORIGINAL_DIR)}
    assert len(receipts) == len(modes) == 5
    assert {item["predecessor_path"] for item in receipts} == set(modes)
    for item in receipts:
        path = item["predecessor_path"]
        assert modes[path].decode("ascii") == item["git_mode"]
        assert sha256(TOOLS["committed_blob"](REPO, BASELINE, path)).hexdigest() == item["sha256"]
    ledger = TOOLS["collect"]([LEDGER])
    resolved, missing, findings = TOOLS["audit"](ledger, set(modes), REPO)
    assert not missing and not findings
    assert resolved == ledger and len(resolved) == 5
    successor = (HERE / "README.md").relative_to(REPO).as_posix()
    for row in resolved:
        assert (row["target_path"], row["disposition"], row["kind"]) == (successor, "superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0262 (file exclusion awaits owner approval)"
        assert not any(row[field] for field in TOOLS["COLUMNS"][-4:])
    combined = "".join(path.read_text(encoding="utf-8") for path in (
        HERE / "README.md", HERE / "history.csv", HERE / "label-trace.csv", LEDGER,
    ))
    assert not any(pattern.search(combined) for _, pattern, _ in read_terms()), "Company term in label trace"


def test_trace_keeps_prior_labels_distinct_and_refuses_ambiguous_matches():
    current = URIRef("https://example.org/process")
    previous = BUILD["OLD_PROCESSES"] + "example"
    mapping = {previous: {"new_iri": str(current), "status": "relabeled"}}
    rows = [{"concept_slug": "example", "historical_label": "Example previous label"}]
    graph = Graph()
    graph.add((current, SKOS.prefLabel, Literal("Example current label", lang="en")))
    label = Literal("Example previous label", lang="en")
    graph.add((current, BUILD["DS"].priorPreferredLabel, label))
    runner = BUILD["trace_rows"]
    assert list(runner("example.csv", rows, mapping, graph))[0][-1] == "prior"
    graph.add((current, SKOS.altLabel, label))
    with pytest.raises(ValueError, match="Expected one verified label role"):
        list(runner("example.csv", rows, mapping, graph))
