"""Check the publisher evidence and the final replay of the corrected catalogue."""
import csv
from datetime import datetime, timezone
import json
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]


def read_csv(name):
    with (HERE / name).open(newline="", encoding="utf-8") as stream:
        return list(csv.DictReader(stream))


def test_versions_and_cftc_sources_match_the_reference_graphs():
    sources = {row["url"]: row for row in read_csv("sources.csv")}
    editions = {row["url"]: row for row in read_csv("publication-versions.csv")}
    evidence = {row["url"]: row for row in read_csv("cftc-report-evidence.csv")}
    receipts = json.loads((HERE / "cftc-dataset-version-receipt.json").read_bytes())
    assert len(sources) == 27
    assert len(editions) == 25
    assert set(sources) == set(editions) | set(evidence)
    assert {row["publisher_url"] for row in receipts} == set(evidence)
    graphs = {module: Graph().parse(PROJECT / f"ontology/{module}/{module}.ttl")
              for module in ("kpi", "party", "market-data")}
    for address, source in sources.items():
        iri = URIRef(address)
        versions = [list(graph.objects(iri, DCTERMS.hasVersion)) for graph in graphs.values()
                    if (iri, DCTERMS.hasVersion, None) in graph]
        assert versions == [[Literal(source["version"], lang="en")]], address
    for address, edition in editions.items():
        assert edition["version"] == sources[address]["version"]
        assert edition["publisher_evidence"].startswith("https://")
        assert edition["metadata_read_date"] >= sources[address]["access_date"]
    for receipt in receipts:
        address = receipt["publisher_url"]
        edition = datetime.fromtimestamp(receipt["viewLastModified"], timezone.utc).date()
        assert evidence[address]["version"] == f"Dataset metadata modified {edition}"
        assert sources[address]["version"] == evidence[address]["version"]
        assert evidence[address]["passage"] == receipt["description"]
        measure = URIRef("https://w3id.org/ds-bp/ontology/measure/DSBP-M-000159")
        assert (measure, DCTERMS.source, URIRef(address)) in graphs["kpi"]


def test_final_replay_reproduces_the_working_graphs():
    for module in ("kpi", "party"):
        files = replay(module, *predecessor_outputs(module))
        assert all((PROJECT / path).read_bytes() == content for path, content in files.items())
