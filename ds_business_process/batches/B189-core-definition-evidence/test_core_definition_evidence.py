"""Verify the approved annotation changes and canonical bibliography placement."""

import argparse
import csv
from pathlib import Path
import runpy

from rdflib import Graph, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map, require_public_bibliography
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDS_ON = ("B184-core-relationship-bibliography", "B177-value-stream-structure", "B188-party-end-dates")
RELEASE_FILES = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))["CORE_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
CHS = URIRef("https://www.chsinc.com/wp-content/uploads/2026/08/Branded-refined-fuels-terms-and-conditions.pdf")
SHARED = {
    CHS,
    URIRef("https://www.omg.org/spec/BPMN/2.0.2/PDF"),
    URIRef("https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf"),
}


def test_current_core_and_shared_modules_replay(tmp_path):
    paths = {key.lstrip("-").replace("-", "_"): tmp_path / expected.name for key, expected in RELEASE_FILES.items()}
    BUILDER["WRITER"]["write_outputs"](BUILDER["build"](), argparse.Namespace(**paths), canonical_end=True)
    for key, expected in RELEASE_FILES.items():
        assert paths[key.lstrip("-").replace("-", "_")].read_bytes() == expected.read_bytes(), key
    for module in ("party", "value-stream"):
        files = replay(module, *predecessor_outputs(module))
        assert all((PROJECT / path).read_bytes() == data for path, data in files.items())


def test_shared_records_keep_their_uris_and_dependents():
    old_core, _, _, _, _, facts, *_ = BUILDER["PREVIOUS"]["build"]()
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), old_core)
    old = {"core": old_core}
    previous = {"party": "B188-party-end-dates", "value-stream": "B177-value-stream-structure"}
    for module, batch in previous.items():
        outputs, paths = predecessor_outputs(module)
        rebuilt = replay(module, outputs, paths, through=batch)
        old[module] = Graph().parse(data=rebuilt[paths["module"].relative_to(PROJECT)], format="turtle")
    current = {module: Graph().parse(PROJECT / "ontology" / module / f"{module}.ttl")
               for module in old}

    for source in SHARED:
        assert set(current["core"].predicate_objects(source)) == set(old["value-stream"].predicate_objects(source))
        assert (source, RDF.type, DCTERMS.BibliographicResource) in current["core"]
        assert not set(current["value-stream"].predicate_objects(source))
        assert set(current["value-stream"].subjects(DCTERMS.source, source)) == set(
            old["value-stream"].subjects(DCTERMS.source, source)
        )
        require_public_bibliography(current["core"], source)

    reviewed = Graph().parse(HERE / "core-definition-evidence.ttl")
    terms = set(reviewed.subjects(SKOS.definition))
    assert len(terms) == 23
    for term in terms:
        assert set(current["core"].objects(term, SKOS.definition)) == set(reviewed.objects(term, SKOS.definition))
        for source in reviewed.objects(term, DCTERMS.source):
            require_public_bibliography(current["core"], source)
    assert set(current["party"].objects(DSBP.scopedToProduct, DCTERMS.source)) == {CHS}
    assert str(current["party"].value(DSBP.scopedToProduct, SKOS.definition)) == (
        "Links an agreement to a product covered by its terms."
    )
    before = sum(old.values(), Graph())
    after = sum(current.values(), Graph())
    for term in terms | {DSBP.scopedToProduct}:
        for predicate in (SKOS.definition, SKOS.scopeNote, DCTERMS.source):
            before.remove((term, predicate, None))
            after.remove((term, predicate, None))
    for source in reviewed.subjects(RDF.type, DCTERMS.BibliographicResource):
        if source not in SHARED:
            after.remove((source, None, None))
    assert isomorphic(before, after)


def test_each_reviewed_citation_has_a_publisher_excerpt():
    reviewed = Graph().parse(HERE / "core-definition-evidence.ttl")
    expected = {(str(term).removeprefix(str(DSBP)), str(source))
                for term, source in reviewed.subject_objects(DCTERMS.source)}
    expected.add(("scopedToProduct", str(CHS)))
    with (HERE / "quotes.csv").open(encoding="utf-8", newline="") as source:
        rows = list(csv.DictReader(source))
    assert len(rows) == len(expected)
    assert {(row["term"], row["source"]) for row in rows} == expected
    assert all(row["section"].strip() and row["quote"].strip() for row in rows)
