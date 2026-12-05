"""Check coverage and scope of the business-domain evidence amendment."""
import csv
import importlib.util
from collections import Counter
from pathlib import Path
import sys

import pytest
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as checks

spec = importlib.util.spec_from_file_location("b64_builder", HERE / "build_candidate.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


def read_evidence():
    with (HERE / "source-evidence.csv").open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def test_reuses_three_independent_records_per_domain_without_changes_to_their_meaning():
    graph = checks.load(builder.WORKING_CORE)
    expected = {
        (URIRef(builder.DOMAIN_PREFIX + row["domain"]), DCTERMS.source, URIRef(row["source"]))
        for row in read_evidence()
    }
    published = set(graph)
    assert expected <= published
    for triple in expected:
        graph.remove(triple)
    predecessor = set(graph)
    builder.enrich(graph)
    assert set(graph) == published
    assert set(graph) - predecessor == expected
    assert Counter(str(term).rsplit("/", 1)[-1] for term, _, _ in expected) == {
        "commercial": 3, "marketing": 3, "it-services": 3,
    }
    assert all(not checks._public(graph, source) for _, _, source in expected)
    baseline = checks.load(checks.BASELINE_CORE)
    rows = checks.read_map(HERE.parents[1] / "migration/core-process-map.csv")
    assert checks.evidence(baseline, graph, rows) == []


def test_source_record_must_exist_before_any_citation_is_written():
    graph = checks.load(builder.WORKING_CORE)
    missing = URIRef("https://www.sec.gov/Archives/edgar/data/1035002/000162828026011499/vlo-20251231.htm")
    graph.remove((missing, None, None))
    original = set(graph)
    with pytest.raises(ValueError, match="already be registered"):
        builder.enrich(graph)
    assert set(graph) == original


@pytest.mark.parametrize("problem, message", [
    ("duplicate", "Duplicate issuer"),
    ("invalid issuer", "verified independent issuer"),
    ("missing date", "public source metadata"),
    ("mismatched publisher", "publisher does not match"),
    ("wrong scheme", "Unknown business-domain concept"),
    ("invalid date", "Invalid evidence access date"),
    ("missing issuer", "three independent filing issuers"),
])
def test_invalid_evidence_leaves_the_graph_unchanged(problem, message):
    graph = checks.load(builder.WORKING_CORE)
    rows = read_evidence()
    row = rows[0]
    source = URIRef(row["source"])
    if problem == "duplicate":
        rows.append(dict(row))
    elif problem == "invalid issuer":
        row["source"] = "https://www.sec.gov/Archives/edgar/data/1/000000000000000001/x.htm"
        graph.add((URIRef(row["source"]), RDF.type, DCTERMS.BibliographicResource))
    elif problem == "missing date":
        graph.remove((source, checks.DSBP.accessDate, None))
    elif problem == "mismatched publisher":
        graph.set((source, DCTERMS.publisher, Literal("Non-matching publisher")))
    elif problem == "wrong scheme":
        graph.remove((URIRef(builder.DOMAIN_PREFIX + row["domain"]), SKOS.inScheme, None))
    elif problem == "invalid date":
        row["checked"] = "2026-02-30"
    elif problem == "missing issuer":
        rows.pop()
    before = set(graph)
    with pytest.raises(ValueError, match=message):
        builder.enrich(graph, rows)
    assert set(graph) == before
