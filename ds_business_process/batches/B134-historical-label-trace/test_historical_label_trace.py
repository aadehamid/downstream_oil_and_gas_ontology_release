"""Verify trace coverage and avoid equating historical preferred labels with current aliases."""

from collections import Counter
import csv
from hashlib import sha256
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, SKOS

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
    assert Counter(row["label_role"] for row in latest) == {"alias": 75, "prior": 25, "alias-on-merge-survivor": 4}
    assert len(rows) == 298
    assert len({(row["predecessor_path"], row["data_row"]) for row in rows}) == len(rows)
    assert (HERE / "label-trace.csv").read_bytes() == BUILD["build"]().encode("utf-8")


def test_the_five_archives_match_exact_git_receipts_and_ledger():
    BUILD["verify_archive"]()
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
    current = BUILD["DS"]["process/DSBP-P-999999"]
    scheme = BUILD["DS"]["modules/core"]
    previous = BUILD["OLD_PROCESSES"] + "example"
    mapping = {previous: {"new_iri": str(current), "status": "relabeled"}}
    rows = [{"concept_slug": "example", "historical_label": "Example previous label"}]
    graph = Graph()
    graph.add((scheme, RDF.type, OWL.Ontology))
    graph.add((scheme, RDF.type, SKOS.ConceptScheme))
    graph.add((current, RDF.type, SKOS.Concept))
    graph.add((current, SKOS.inScheme, scheme))
    graph.add((current, SKOS.notation, Literal("DSBP-P-999999")))
    graph.add((current, BUILD["DS"].taxonomyLevel, Literal(2)))
    graph.add((current, SKOS.prefLabel, Literal("Example current label", lang="en")))
    label = Literal("Example previous label", lang="en")
    graph.add((current, BUILD["DS"].priorPreferredLabel, label))
    runner = BUILD["trace_rows"]
    assert list(runner("example.csv", rows, mapping, graph, {}))[0][-1] == "prior"
    graph.add((current, SKOS.altLabel, label))
    with pytest.raises(ValueError, match="Expected one verified label role"):
        list(runner("example.csv", rows, mapping, graph, {}))


@pytest.mark.parametrize("defect", ["source identity returns", "survivor alias missing", "excluded target assigned"])
def test_trace_refuses_a_broken_merge(defect):
    project = BUILD["PROJECT"]
    graph = Graph().parse(project / "ontology/core/core.ttl")
    merged = BUILD["read_merges"]()
    name = "label-dispositions-v1.2.csv"
    rows = BUILD["label_rows"](name)
    row = next(value for value in rows if BUILD["OLD_PROCESSES"] + value["concept_slug"] in merged)
    previous = BUILD["OLD_PROCESSES"] + row["concept_slug"]
    survivor = merged[previous]
    mapping = {previous: {"new_iri": "", "status": "excluded", "note": "Approved merge"}}
    runner = BUILD["trace_rows"]
    assert list(runner(name, [row], mapping, graph, merged))[0][-2:] == (survivor, "alias-on-merge-survivor")
    if defect == "source identity returns":
        graph.add((URIRef(previous), RDF.type, SKOS.Concept))
    elif defect == "survivor alias missing":
        label = Literal(row["historical_label"], lang="en")
        graph.remove((URIRef(survivor), SKOS.altLabel, label))
        graph.add((URIRef(survivor), SKOS.altLabel, Literal(str(label), lang="fr")))
    else:
        mapping[previous]["new_iri"] = survivor
    with pytest.raises(ValueError, match="Inconsistent excluded process|Expected one verified label role"):
        list(runner(name, [row], mapping, graph, merged))


def test_archive_verifier_refuses_a_bad_receipt(tmp_path, monkeypatch):
    history = (HERE / "history.csv").read_text(encoding="utf-8")
    (tmp_path / "history.csv").write_text(history.replace("100644", "100755", 1), encoding="utf-8")
    verify = BUILD["verify_archive"]
    monkeypatch.setitem(verify.__globals__, "HERE", tmp_path)
    with pytest.raises(ValueError, match="receipts differ"):
        verify()


def test_archive_rows_require_the_owner_exclusion_list():
    rows = TOOLS["collect"]([LEDGER])
    with pytest.raises(ValueError, match="owner's approved exclusion list"):
        TOOLS["verify_owner_exclusions"](rows, REPO, BASELINE, set())


def test_archive_verifier_refuses_an_unapproved_ledger_change(tmp_path, monkeypatch):
    text = LEDGER.read_text(encoding="utf-8")
    altered = tmp_path / LEDGER.name
    altered.write_text(text.replace("file exclusion awaits owner approval", "owner approved", 1), encoding="utf-8")
    verify = BUILD["verify_archive"]
    monkeypatch.setitem(verify.__globals__, "LEDGER", altered)
    with pytest.raises(ValueError, match="ledger differs"):
        verify()
