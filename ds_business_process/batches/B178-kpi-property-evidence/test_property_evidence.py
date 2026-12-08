"""Verify the KPI property evidence without changing the measure and process assertions."""

import csv
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "validation"))
from replay_structural_annotations import replay  # noqa: E402
DS = Namespace("https://w3id.org/ds-bp/ontology/")
DECISION = "DSBP-DEC-0309"


def test_the_review_updates_only_three_kpi_properties_and_their_evidence():
    spec = importlib.util.spec_from_file_location(
        "b178_baseline", HERE.parent / "B51-kpi-waiting-links/build_candidate.py"
    )
    b51 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b51)
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    input_files, module = b51.b35.build_with_graph(core)
    outputs = b51.build(input_files, core, module)
    reviewed = replay("kpi", outputs, b51.b35.OUT, through=HERE.name)
    baseline = Graph().parse(data=outputs["module"], format="turtle")
    ontology = PROJECT / "ontology/kpi/kpi.ttl"
    reviewed_module = reviewed[ontology.relative_to(PROJECT)]
    actual = Graph().parse(data=reviewed_module, format="turtle")
    with (HERE / "sources.csv").open(newline="") as stream:
        sources = {URIRef(row["url"]): row["title"] for row in csv.DictReader(stream)}
    assert len(sources) == 2
    assert set(actual.objects(DS.grain, DCTERMS.source)) == set(sources)
    for source, title in sources.items():
        assert actual.value(source, DCTERMS.title) == Literal(title, lang="en")
    assert actual.value(DS.grain, SKOS.definition) == Literal(
        "A text description of the level of detail at which the measure applies, including the time interval and dimensions when stated.",
        lang="en",
    )
    assert set(actual.objects(DS.informsProcess, DCTERMS.source)) == {
        URIRef("https://govinfo.gov/content/pkg/FR-2020-02-25/pdf/2020-02296.pdf")
    }
    assert "85 FR 10570" in actual.value(DS.informsProcess, SKOS.scopeNote)
    assert "MD&A" in actual.value(DS.informsProcess, SKOS.scopeNote)
    assert DECISION in actual.value(DS.notToBeConfusedWith, DCTERMS.bibliographicCitation)

    annotations = {SKOS.definition, SKOS.scopeNote, DCTERMS.source, DCTERMS.bibliographicCitation}
    terms = {DS.grain, DS.informsProcess, DS.notToBeConfusedWith}
    stripped = Graph()
    for s, p, o in actual:
        if s not in sources and not (s in terms and p in annotations):
            stripped.add((s, p, o))
    for term in terms:
        for predicate in annotations:
            baseline.remove((term, predicate, None))
    assert isomorphic(baseline, stripped)

    map_bytes = reviewed[Path("migration/kpi-term-map.csv")]
    current = {row["baseline_iri"]: row for row in csv.DictReader(map_bytes.decode().splitlines())}
    previous = {row["baseline_iri"]: row for row in csv.DictReader(outputs["map"].splitlines())}
    assert current.keys() == previous.keys()
    for iri, row in current.items():
        term = URIRef(row["new_iri"])
        if term in terms:
            assert row["status"] == ("modified" if term == DS.grain else "retained")
            assert DECISION in row["note"]
            assert row["new_iri"] == previous[iri]["new_iri"]
        else:
            assert row == previous[iri]

    manifest = json.loads(outputs["manifest"])
    manifest["decisions"].append(DECISION)
    manifest["triples"] = len(actual)
    manifest["files"][ontology.name] = hashlib.sha256(reviewed_module).hexdigest()
    assert json.loads(reviewed[Path("ontology/kpi/manifest.json")]) == manifest
