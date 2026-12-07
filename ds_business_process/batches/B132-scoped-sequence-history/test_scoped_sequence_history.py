"""Verify the scoped-sequence file trace and the applicable Core vocabulary decision."""

import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import RDF

from ds_business_process.validation.dsbp_checks import read_terms

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
TOOLS = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
REPO, BASELINE = TOOLS["REPO"], TOOLS["BASELINE"]
PREFIX = "business_architecture/ontology/step4/scoped-sequence/"
FILES = {"build.py", "scoped-sequences.csv", "scoped-sequences.ttl", "shapes.ttl", "vocabulary.ttl"}
LEDGER = PROJECT / "migration/scoped-sequence-history-files.csv"
SUCCESSOR = (HERE / "README.md").relative_to(REPO).as_posix()
OLD_TERMS = "https://w3id.org/mpc/ontology/modules/core/"
OLD_NODES = "https://w3id.org/mpc/ontology/sequence/"
TERMS = Namespace("https://w3id.org/ds-bp/ontology/")
RETIRED = {
    "ScopedSequence", "ScopeUnits", "earlierProcess", "laterProcess", "sequenceScope",
    "sequenceCondition", "refinesSequence", "sourceRow",
}


def original(path):
    return TOOLS["committed_blob"](REPO, BASELINE, path)


@pytest.fixture()
def history():
    with (HERE / "history.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["predecessor_path", "sha256", "git_mode"]
        rows = list(reader)
    return rows


def check_history(rows):
    modes = {path: mode for path, mode in TOOLS["baseline_modes"](REPO).items() if path.startswith(PREFIX)}
    assert set(modes) == {PREFIX + name for name in FILES}
    assert len(rows) == len(modes) and {row["predecessor_path"] for row in rows} == set(modes), "Historical paths differ"
    for row in rows:
        path = row["predecessor_path"]
        assert row["git_mode"].encode("ascii") == modes[path], "Historical mode differs"
        assert row["sha256"] == sha256(original(path)).hexdigest(), "Historical digest differs"


def test_each_retired_artifact_has_one_auditable_disposition(history):
    check_history(history)
    originals = {row["predecessor_path"] for row in history}
    ledger = TOOLS["collect"]([LEDGER])
    resolved, missing, findings = TOOLS["audit"](ledger, originals, REPO)
    assert not missing and not findings
    assert resolved == ledger and len(ledger) == len(originals)
    for row in ledger:
        assert (row["target_path"], row["disposition"], row["kind"]) == (SUCCESSOR, "superseded", "excluded")
        assert row["basis"] == "DSBP-DEC-0261 (file exclusion awaits owner approval)"
        assert not any(row[field] for field in TOOLS["COLUMNS"][-4:])
    document = (HERE / "README.md").read_text(encoding="utf-8")
    assert BASELINE in document and "for the owner's exclusion review" in document
    output = document + LEDGER.read_text(encoding="utf-8") + (HERE / "history.csv").read_text(encoding="utf-8")
    assert not any(pattern.search(output) for _, pattern, _ in read_terms()), "Company term in sequence history"


def test_a_changed_predecessor_digest_is_refused(history):
    history[0]["sha256"] = "0" * 64
    with pytest.raises(AssertionError, match="Historical digest differs"):
        check_history(history)


def test_protected_source_rows_match_the_original_sequence_nodes():
    records = list(csv.DictReader(StringIO(original(PREFIX + "scoped-sequences.csv").decode("utf-8"))))
    graph = Graph().parse(data=original(PREFIX + "scoped-sequences.ttl"), format="turtle")
    nodes = {URIRef(OLD_NODES + row["node_slug"]) for row in records}
    assert records and len(nodes) == len(records)
    assert nodes == set(graph.subjects(RDF.type, URIRef(OLD_TERMS + "ScopedSequence")))


def check_retired_terms(graph, retired):
    alternate = {str(TERMS[term.removeprefix(OLD_TERMS)]) for term in retired}
    assert not any(
        str(iri) in retired or str(iri) in alternate or str(iri).startswith(OLD_NODES)
        for triple in graph for iri in triple if isinstance(iri, URIRef)
    ), "Retired sequence term or node in Core"


def test_the_owner_retired_these_terms_from_current_core():
    with (PROJECT / "migration/core-term-map.csv").open(newline="", encoding="utf-8") as stream:
        by_iri = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    scope_values = {iri for iri in by_iri if iri.startswith(OLD_TERMS + "scope-unit/")}
    assert len(scope_values) == 10
    retired = {OLD_TERMS + term for term in RETIRED} | scope_values
    for iri in retired:
        row = by_iri[iri]
        assert (row["status"], row["new_iri"]) == ("excluded", "")
        assert "DSBP-DEC-0097" in row["note"]
    core = PROJECT / "ontology/core"
    graph = Graph().parse(core / "core.ttl") + Graph().parse(core / "core-shapes.ttl")
    check_retired_terms(graph, retired)
    graph.add((TERMS["process/example"], RDF.type, TERMS.ScopedSequence))
    with pytest.raises(AssertionError, match="Retired sequence term or node"):
        check_retired_terms(graph, retired)
