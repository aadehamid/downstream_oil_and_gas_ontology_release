"""Verify the frozen generated Market Data graph and its publication."""

from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import module_moved, module_terms, read_map, source_records

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
WORKING = "business_architecture/ontology/market-data/market-data.ttl"
PUBLISHED = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
TARGET = "ds_business_process/ontology/market-data/market-data.ttl"


@pytest.fixture(scope="module")
def evidence():
    tools = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
    repo, commit = tools["REPO"], tools["BASELINE"]
    tools["verify_commit"](repo, commit)
    earlier, published, manifest = [
        tools["committed_blob"](repo, commit, path)
        for path in (WORKING, PUBLISHED, PUBLISHED.replace("market-data.ttl", "manifest.json"))
    ]
    assert sha256(published).hexdigest() == json.loads(manifest)["files"]["market-data.ttl"]
    header = earlier.splitlines()[:3]
    assert b"Built by build_market_data.py from regions.csv" in header[1]
    assert b"Do not edit by hand." in header[2]
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    for path, contents in ((WORKING, earlier), (PUBLISHED, published)):
        assert f"| `{path}` | `{sha256(contents).hexdigest()}` |" in readme
    rows = read_map(PROJECT / "migration/market-data-term-map.csv")
    rows += read_map(PROJECT / "migration/market-data-source-map.csv")
    graphs = [Graph().parse(data=contents, format="turtle") for contents in (earlier, published)]
    return tools, graphs, rows, Graph().parse(repo / TARGET)


def verify_graphs(earlier, published, candidate, rows):
    assert (len(earlier), len(published)) == (1231, 1403)
    assert not any(isinstance(part, BNode) for triple in published for part in triple)
    assert all(triple in published for triple in earlier), "Working graph has a triple outside the frozen publication."

    earlier_keys = {str(term) for term in (module_terms(earlier, OLD) | source_records(earlier))}
    published_keys = {str(term) for term in (module_terms(published, OLD) | source_records(published))}
    assert (len(earlier_keys), len(published_keys)) == (127, 157)
    earlier_rows = [row for row in rows if row["baseline_iri"] in earlier_keys]
    assert module_moved(earlier, earlier_rows, candidate, [], OLD) == []
    assert module_moved(published, rows, candidate, [], OLD) == []


def test_frozen_generated_graph_is_contained_in_the_publication(evidence):
    _, graphs, rows, candidate = evidence
    verify_graphs(*graphs, candidate, rows)


def test_frozen_generated_graph_cannot_claim_the_editable_source_disposition(evidence):
    tools, *_ = evidence
    ledger = PROJECT / "migration/market-data-files.csv"
    selected = [row for row in tools["collect"]([ledger]) if row["path"] == WORKING]
    assert not any(row["disposition"] == "migrate-generalized" and row["target_path"] == TARGET
                   for row in selected)


def test_check_rejects_noncontained_rdf_at_equal_counts(evidence):
    _, (original, published), rows, candidate = evidence
    earlier = Graph() + original
    earlier.remove(next(iter(earlier)))
    earlier.add((URIRef("https://example.org/invalid"), SKOS.definition, Literal("Unexpected assertion")))
    with pytest.raises(AssertionError, match="outside the frozen publication"):
        verify_graphs(earlier, published, candidate, rows)


def test_check_rejects_a_missing_term_when_row_count_matches(evidence):
    _, (earlier, published), rows, candidate = evidence
    keys = {str(term) for term in module_terms(earlier, OLD)}
    index = next(i for i, row in enumerate(rows) if row["baseline_iri"] in keys)
    replacement = next(row for i, row in enumerate(rows) if i != index and row["baseline_iri"] in keys)
    broken = [*rows[:index], replacement, *rows[index + 1:]]
    with pytest.raises(AssertionError):
        verify_graphs(earlier, published, candidate, broken)
