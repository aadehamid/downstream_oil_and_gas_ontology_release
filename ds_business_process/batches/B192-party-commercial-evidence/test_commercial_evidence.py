"""Keep the six Party definitions grounded in the reviewed evidence."""

import csv
from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDS_ON = ("B191-core-party-reference-evidence",)
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
TERMS = {DSBP[name] for name in ("Agreement", "accountFacet", "accountStatus", "framedBy", "siteType", "stageProcess")}


def test_party_commercial_evidence_replays_with_exact_changes():
    outputs, paths = predecessor_outputs("party")
    before = replay("party", outputs, paths, through=BUILDS_ON[0])
    after = replay("party", outputs, paths, through=HERE.name)
    module = paths["module"].relative_to(PROJECT)
    baseline = Graph().parse(data=before[module], format="turtle")
    current = Graph().parse(data=after[module], format="turtle")
    manifest = json.loads(after[module.with_name("manifest.json")])
    assert manifest["files"][module.name] == sha256(after[module]).hexdigest()
    assert manifest["triples"] == len(current)
    closure = current + Graph().parse(PROJECT / "ontology/core/core.ttl")
    with (HERE / "quotes.csv").open(newline="", encoding="utf-8") as source:
        quotes = list(csv.DictReader(source))
    expected = {(DSBP[row["term"]], URIRef(row["source"])) for row in quotes}
    assert {term for term, _ in expected} == TERMS
    assert all(row["section"].strip() and row["quote"].strip() for row in quotes)
    assert {(term, source) for term in TERMS for source in current.objects(term, DCTERMS.source)} == expected
    for _, source in expected:
        require_public_bibliography(closure, source)
    for term in TERMS:
        assert current.value(term, SKOS.definition, any=False) != baseline.value(term, SKOS.definition, any=False)
        for predicate in (SKOS.definition, SKOS.scopeNote, DCTERMS.source):
            baseline.remove((term, predicate, None))
            current.remove((term, predicate, None))
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as source:
        new_records = {URIRef(row["url"]) for row in csv.DictReader(source)}
    assert len(new_records) == 4
    for record in new_records:
        assert (record, RDF.type, DCTERMS.BibliographicResource) in current
        assert (record, None, None) not in baseline
        current.remove((record, None, None))
    assert isomorphic(current, baseline)
