"""Verify the scoped-sequence file trace and the applicable Core vocabulary decision."""

import csv
from hashlib import sha256
from io import StringIO
from pathlib import Path
import runpy

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import RDF, RDFS, SH, SKOS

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
REVISED = {"linksToAncestor", "evidenceBasis", "EvidenceBases"}
RETIRED_PREFIXES = (
    OLD_NODES, str(TERMS["sequence/"]), "https://w3id.org/ds-bp/sequence/",
    OLD_TERMS + "scope-unit/", str(TERMS["scope-unit/"]),
)


def original(path):
    return TOOLS["committed_blob"](REPO, BASELINE, path)


@pytest.fixture()
def history():
    with (HERE / "history.csv").open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert reader.fieldnames == ["predecessor_path", "sha256", "git_mode"]
        rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows), "Malformed receipt row"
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
    all_rows = TOOLS["collect"](sorted(LEDGER.parent.glob("*-files.csv")))
    ledger = [row for row in all_rows if row["path"].startswith(PREFIX)]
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


@pytest.mark.parametrize(("field", "value", "message"), [
    ("sha256", "0" * 64, "Historical digest differs"),
    ("git_mode", "000000", "Historical mode differs"),
    ("predecessor_path", PREFIX + "other.csv", "Historical paths differ"),
])
def test_changed_predecessor_receipts_are_refused(history, field, value, message):
    history[0][field] = value
    with pytest.raises(AssertionError, match=message):
        check_history(history)


def test_protected_source_rows_match_original_nodes_and_their_core_dispositions():
    records = list(csv.DictReader(StringIO(original(PREFIX + "scoped-sequences.csv").decode("utf-8"))))
    graph = Graph().parse(data=original(PREFIX + "scoped-sequences.ttl"), format="turtle")
    nodes = {OLD_NODES + row["node_slug"] for row in records}
    assert len(nodes) == len(records) == 17
    assert sum(bool(row["condition"]) for row in records) == 5
    assert {URIRef(node) for node in nodes} == set(graph.subjects(RDF.type, URIRef(OLD_TERMS + "ScopedSequence")))
    with (PROJECT / "migration/core-fact-map.csv").open(newline="", encoding="utf-8") as stream:
        mappings = [row for row in csv.DictReader(stream) if row["baseline_iri"].startswith(OLD_NODES)]
    assert len(mappings) == len(nodes) and {row["baseline_iri"] for row in mappings} == nodes
    for row in mappings:
        assert (row["status"], row["new_iri"]) == ("excluded", "")
        assert "DSBP-DEC-0093" in row["note"]


def check_retired_terms(graph, retired):
    alternate = {str(TERMS[term.removeprefix(OLD_TERMS)]) for term in retired}
    forbidden = retired | alternate
    assert not any(
        str(iri) in forbidden or str(iri).startswith(RETIRED_PREFIXES)
        for triple in graph for iri in triple if isinstance(iri, URIRef)
    ), "Retired sequence term or node in Core"
    for query in graph.objects(None, SH.select):
        assert not any(name in str(query) for name in forbidden), "Retired sequence term in a shape query"


@pytest.fixture()
def vocabulary():
    graph = Graph().parse(data=original(PREFIX + "vocabulary.ttl"), format="turtle")
    terms = {str(term) for term in graph.subjects(RDF.type, None) if str(term).startswith(OLD_TERMS)}
    revised = {OLD_TERMS + term for term in REVISED}
    assert len(terms) == 23 and revised <= terms
    return terms - revised, revised


def test_core_accounts_for_every_term_in_the_original_vocabulary(vocabulary):
    retired, revised = vocabulary
    with (PROJECT / "migration/core-term-map.csv").open(newline="", encoding="utf-8") as stream:
        by_iri = {row["baseline_iri"]: row for row in csv.DictReader(stream)}
    for iri in retired:
        row = by_iri[iri]
        assert (row["status"], row["new_iri"]) == ("excluded", "")
        assert "DSBP-DEC-0097" in row["note"]
    core = PROJECT / "ontology/core"
    graph = Graph().parse(core / "core.ttl")
    shapes = Graph().parse(core / "core-shapes.ttl")
    for iri in revised:
        row = by_iri[iri]
        term = TERMS[iri.removeprefix(OLD_TERMS)]
        assert (row["status"], row["new_iri"]) == ("modified", str(term))
        assert any(graph.objects(term, RDF.type))
    for term in (TERMS.linksToAncestor, TERMS.evidenceBasis):
        assert (term, RDFS.domain, TERMS.CanonicalFact) in graph
    assert (TERMS.EvidenceBases, RDF.type, SKOS.ConceptScheme) in graph
    stage = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    check_retired_terms(graph + shapes, retired)
    check_retired_terms(stage(graph) + shapes, retired)


@pytest.mark.parametrize("leak", [
    TERMS.ScopedSequence,
    TERMS["sequence/example"],
    TERMS["scope-unit/new"],
    TERMS["evidence-basis/source-confirmed"],
    URIRef(OLD_NODES + "old-example"),
])
def test_retired_sequence_terms_or_nodes_are_rejected(vocabulary, leak):
    retired, _ = vocabulary
    graph = Graph()
    graph.add((TERMS["process/example"], RDF.type, leak))
    with pytest.raises(AssertionError, match="Retired sequence term or node"):
        check_retired_terms(graph, retired)


def test_retired_term_is_rejected_in_a_shape_query(vocabulary):
    retired, _ = vocabulary
    graph = Graph()
    graph.add((TERMS["shape/example"], SH.select, Literal(
        f"SELECT $this WHERE {{ $this a <{TERMS.ScopedSequence}> }}",
    )))
    with pytest.raises(AssertionError, match="Retired sequence term in a shape query"):
        check_retired_terms(graph, retired)
