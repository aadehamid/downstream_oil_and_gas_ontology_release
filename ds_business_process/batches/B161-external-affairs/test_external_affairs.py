"""Check the external affairs scopes and reproduce the working Core outputs."""

import hashlib
import json
from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import (
    BASELINE_CORE, evidence, load, read_map, require_public_bibliography,
)
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, archived_stubs

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
CORE = PROJECT / "ontology/core/core.ttl"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))

CORE_OUTPUTS = {
    "--out": CORE,
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_external_affairs_preserves_the_predecessor_and_cites_both_scopes():
    predecessor, _, approved, *_ = BUILDER["PREVIOUS"]["build"]()
    graph = Graph() + predecessor
    result = BUILDER["apply"](graph, approved)
    terms = BUILDER["TERMS"]
    parent = BUILDER["PARENT"]
    government = terms["DSBP-P-000901"]
    communications = terms["DSBP-P-000902"]
    assert not set(predecessor - graph)
    assert set(graph.subjects(SKOS.broader, parent)) == {
        terms["DSBP-P-000738"], government, communications,
    }
    assert graph.value(government, SKOS.prefLabel).toPython() == "Manage Government and Industry Relations"
    assert graph.value(communications, SKOS.prefLabel).toPython() == "Manage Public Communications"
    for term, source_count in ((government, 3), (communications, 4)):
        sources = set(graph.objects(term, DCTERMS.source))
        assert len(sources) == source_count
        assert set(map(str, sources)) <= result
        for source in sources:
            require_public_bibliography(graph, source)
    assert not evidence(predecessor, graph, [])


def test_chain_reproduces_the_reviewed_external_affairs_outputs(tmp_path):
    check_core_outputs(HERE / "build_candidate.py", CORE_OUTPUTS, tmp_path,
                       expected_commit="f6cf68d34ff908d5de98876be541c495c478b6a2")


def check_core_outputs(builder, outputs, tmp_path, *, expected_commit, check_current=False):
    manifest = json.loads((HERE / "core-replay-sha256.json").read_text(encoding="utf-8"))
    expected = manifest[expected_commit]
    assert set(expected) == {path.name for path in outputs.values()}

    args = [part for option, path in outputs.items() for part in (option, str(tmp_path / path.name))]
    subprocess.run([sys.executable, str(builder), *args], check=True)

    # Only the unused bibliography stubs approved by the archive decision may differ.
    rebuilt = load(tmp_path / CORE.name)
    baseline = load(BASELINE_CORE)
    fact_map = read_map(tmp_path / outputs["--fact-map-out"].name)
    for source in archived_stubs(read_map(ARCHIVE_MAP), fact_map, baseline, load(CORE)):
        iri = URIRef(source)
        assert set(rebuilt.predicate_objects(iri)) == set(baseline.predicate_objects(iri))
        assert not list(rebuilt.subject_predicates(iri))
        rebuilt.remove((iri, None, None))
    core_bytes = (rebuilt.serialize(format="turtle").rstrip() + "\n").encode("utf-8")

    for option, path in outputs.items():
        actual = core_bytes if option == "--out" else (tmp_path / path.name).read_bytes()
        assert hashlib.sha256(actual).hexdigest() == expected[path.name], path.name
        if check_current:
            assert actual == path.read_bytes(), path.name
