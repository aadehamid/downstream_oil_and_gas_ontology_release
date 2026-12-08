"""Verify Party's reviewed source boundaries and the single withdrawn PIDX assertion."""

import csv
from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDS_ON = ("B189-core-definition-evidence",)
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
PIDX = URIRef("https://pidx.org/wp-content/uploads/product-codes/PIDX-ProductCodes-Latest.xlsx")
TERMS = {DSBP[name] for name in (
    "CustomerClass", "classifiedAs", "creditTerms", "operatingModel",
    "pidxProductFamily", "suppliedByTerminal", "suppliedFrom",
)}


def test_party_classifications_replay_and_preserve_the_model():
    outputs, paths = predecessor_outputs("party")
    baseline = replay("party", outputs, paths, through=BUILDS_ON[0])
    rebuilt = replay("party", outputs, paths, through=HERE.name)
    for path, data in rebuilt.items():
        assert (PROJECT / path).read_bytes() == data, path
    shapes = paths["shapes"].relative_to(PROJECT)
    assert baseline[shapes] == rebuilt[shapes]
    module = paths["module"].relative_to(PROJECT)
    before = Graph().parse(data=baseline[module], format="turtle")
    after = Graph().parse(data=rebuilt[module], format="turtle")
    old_assignments = set(before.subject_objects(DSBP.pidxProductFamily))
    assignments = set(after.subject_objects(DSBP.pidxProductFamily))
    ulsd = DSBP["product/ulsd"]
    assert len(old_assignments) == 9
    assert assignments == old_assignments - {(ulsd, Literal("S"))}
    assert set(after.objects(ulsd, DSBP.pidxProductFamily)) == {Literal("V")}
    scope = str(after.value(DSBP.pidxProductFamily, SKOS.scopeNote, any=False))
    assert "retrieved 2026-12-08" in scope
    assert "© PIDX, Inc. 2023." in scope
    assert "www.pidx.org/license" in scope

    closure = after + Graph().parse(PROJECT / "ontology/core/core.ttl")
    pairs = {(str(term).removeprefix(str(DSBP)), str(source))
             for term in TERMS for source in after.objects(term, DCTERMS.source)}
    assert len(pairs) == len(TERMS)
    with (HERE / "quotes.csv").open(encoding="utf-8", newline="") as source:
        quotes = list(csv.DictReader(source))
    assert {(row["term"], row["source"]) for row in quotes} == pairs
    assert all(row["section"].strip() and row["quote"].strip() for row in quotes)
    for term in TERMS:
        source = after.value(term, DCTERMS.source, any=False)
        require_public_bibliography(closure, source)
        assert after.value(term, SKOS.definition, any=False) != before.value(term, SKOS.definition, any=False)
        for predicate in (SKOS.definition, SKOS.scopeNote, DCTERMS.source):
            after.remove((term, predicate, None))
            before.remove((term, predicate, None))
    before.remove((ulsd, DSBP.pidxProductFamily, Literal("S")))
    after.remove((PIDX, None, None))
    assert isomorphic(before, after)
