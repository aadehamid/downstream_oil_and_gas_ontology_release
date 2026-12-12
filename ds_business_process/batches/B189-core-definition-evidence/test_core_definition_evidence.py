"""Verify the approved annotation changes and canonical bibliography placement."""

import argparse
import csv
import hashlib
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
HISTORICAL_CORE_FILES = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))["CORE_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
CHS = URIRef("https://www.chsinc.com/wp-content/uploads/2026/08/Branded-refined-fuels-terms-and-conditions.pdf")
ARCHIMATE = URIRef("https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf")
SHARED = {CHS, URIRef("https://www.omg.org/spec/BPMN/2.0.2/PDF"), ARCHIMATE}


BATCH = HERE.name
CORE_OUTPUT_HASHES = {
    "--out": "bd5b2af30bc8c3f40baf8a051172a67de7e32067aa5ca5a719842100392159b5",
    "--approved-out": "d69999dea7e0e9cb92ef404db72117af00d77b51fa608841765b06873706663b",
    "--term-map-out": "57185f61ebbe5af43c004afcabd940f41b40bcad567fbb11f2d7a0f4c5309f0e",
}
VALUE_STREAM_OUTPUT_HASHES = {
    "value-stream-shapes.ttl": "81ffd6230a77c8df9b2969a43a8d7ccd37f89d7a2c85e74acaaac419a498401c",
    "value-stream-approved.txt": "8ba2457ed89cd285afb32d01056e313d03abe2000eaf3fbb73f85b32537ad657",
    "value-stream-term-map.csv": "4e3b91d1dcf2338f7ad9c24dfe14fe25b6f0844fc0a816f8f551e6ecb25be7f5",
    "value-stream.ttl": "7af4f507cfe6ce018003fec15e41b206729c6e797f72fd633651709f20011307",
    "manifest.json": "d8f4c842068ce49f404b83cdcc65c5dfa4502daa128210d0a3467a49bdf093af",
}
PARTY_OUTPUT_HASHES = {
    "party-shapes.ttl": "8b67f5835aaeddaebb13373658a14860f6df2e1c0df46be48d380ad9710af190",
    "party-approved.txt": "edc637a064a806a4194f0def550137b90e0949766c616e7f2bf024ffdb130cc1",
    "party-term-map.csv": "7701ba6296212f226e53c6500c602adc2748b60f71d4794b314c52b32b0acddc",
    "manifest.json": "56cd399da950fbe7ea30cfa19ab53a18aecc0bd9f7d40f4dfa6fb826e5b0bc5b",
    "party.ttl": "f5c31b2850c1b96911ddc29f78d100492499b262821de953613279eb2a4817f5",
}


def test_core_value_stream_and_historical_party_replay(tmp_path):
    paths = {key.lstrip("-").replace("-", "_"): tmp_path / expected.name for key, expected in HISTORICAL_CORE_FILES.items()}
    BUILDER["WRITER"]["write_outputs"](BUILDER["build"](), argparse.Namespace(**paths), canonical_end=True)
    for key, expected in HISTORICAL_CORE_FILES.items():
        rebuilt = paths[key.lstrip("-").replace("-", "_")].read_bytes()
        if key in CORE_OUTPUT_HASHES:
            assert hashlib.sha256(rebuilt).hexdigest() == CORE_OUTPUT_HASHES[key], key
        else:
            assert rebuilt == expected.read_bytes(), key
    for module in ("party", "value-stream"):
        files = replay(module, *predecessor_outputs(module), through=BATCH)
        hashes = PARTY_OUTPUT_HASHES if module == "party" else VALUE_STREAM_OUTPUT_HASHES
        for path, data in files.items():
            if path.name in hashes:
                assert hashlib.sha256(data).hexdigest() == hashes[path.name], path
            else:
                assert (PROJECT / path).read_bytes() == data, path


def test_shared_records_keep_their_uris_and_dependents():
    old_core, _, _, _, _, facts, *_ = BUILDER["PREVIOUS"]["build"]()
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), old_core)
    old = {"core": old_core}
    previous = {"party": "B188-party-end-dates", "value-stream": "B177-value-stream-structure"}
    for module, batch in previous.items():
        outputs, paths = predecessor_outputs(module)
        rebuilt = replay(module, outputs, paths, through=batch)
        old[module] = Graph().parse(data=rebuilt[paths["module"].relative_to(PROJECT)], format="turtle")
    current = {"core": BUILDER["build"]()[0]}
    for module in ("party", "value-stream"):
        outputs, paths = predecessor_outputs(module)
        rebuilt = replay(module, outputs, paths, through=BATCH)
        current[module] = Graph().parse(data=rebuilt[paths["module"].relative_to(PROJECT)], format="turtle")

    for source in SHARED:
        former_record = set(old["value-stream"].predicate_objects(source))
        moved_record = set(current["core"].predicate_objects(source))
        if source == ARCHIMATE:
            locator, = current["core"].objects(source, DCTERMS.description)
            assert str(locator) == (
                "Document N221, 2022 edition. PDF page 2 covers relationships, "
                "including Composition, Flow and Triggering. Page 5 describes Value Stream and Capability."
            )
            moved_record.remove((DCTERMS.description, locator))
            former_record.remove((DCTERMS.description, old["value-stream"].value(source, DCTERMS.description)))
        assert moved_record == former_record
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
    for graph in (before, after):
        graph.remove((ARCHIMATE, DCTERMS.description, None))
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
