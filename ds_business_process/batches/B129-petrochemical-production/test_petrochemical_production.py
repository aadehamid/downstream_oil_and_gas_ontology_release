"""Verify the new process boundaries and the full Core build."""

import csv
from pathlib import Path
import runpy
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
P = Namespace("https://w3id.org/ds-bp/ontology/process/")
AREA = P["DSBP-P-000713"]
BASE = P["DSBP-P-000891"]
DERIVATIVES = P["DSBP-P-000892"]
CORE_SCHEME = URIRef("https://w3id.org/mpc/ontology/modules/core")
DS = Namespace("https://w3id.org/ds-bp/ontology/")
QUESTION = "q86-petrochemical-production"
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def replay(graph):
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    return competency_questions(prepare(graph), PROJECT / "regression/queries", PROJECT / "regression/answers", [QUESTION])


def test_petrochemical_production_has_two_scoped_processes():
    graph = Graph().parse(RELEASE_FILES["--out"])
    for process in (BASE, DERIVATIVES):
        assert set(graph.objects(process, SKOS.broader)) == {AREA}
        sources = set(graph.objects(process, DCTERMS.source))
        assert len(sources) == 3
        for source in sources:
            assert (source, RDF.type, DCTERMS.BibliographicResource) in graph
            for predicate in (DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DS.accessDate):
                assert graph.value(source, predicate, any=False) is not None
    note = graph.value(DERIVATIVES, SKOS.scopeNote, any=False)
    assert "purchased or internally supplied intermediates" in str(note)
    assert replay(graph) == []


def test_competency_query_rejects_putting_derivative_production_under_base_production():
    graph = Graph().parse(RELEASE_FILES["--out"])
    graph.set((DERIVATIVES, SKOS.broader, BASE))
    assert any("1 missing, 0 not expected" in problem for problem in replay(graph))


@pytest.mark.parametrize("retired", [BASE, AREA])
@pytest.mark.parametrize("flag", [Literal(True), Literal("1", datatype=XSD.boolean, normalize=False)])
def test_production_question_excludes_deprecated_processes(retired, flag):
    graph = Graph().parse(RELEASE_FILES["--out"])
    graph.add((retired, OWL.deprecated, flag))
    assert replay(graph)


def test_production_question_excludes_other_children_and_requires_core_scheme():
    graph = Graph().parse(RELEASE_FILES["--out"])
    child = P["sample-sourcing-process"]
    for predicate, value in graph.predicate_objects(BASE):
        graph.add((child, predicate, value))
    graph.set((child, SKOS.prefLabel, Literal("Source petrochemical feedstock", lang="en")))
    assert not replay(graph)
    graph.set((BASE, SKOS.inScheme, DS["example-scheme"]))
    assert any("1 missing" in problem for problem in replay(graph))


@pytest.mark.parametrize(("defect", "message"), [
    ("existing subject", "Expected only the approved"),
    ("missing parent", "absent from the working Core"),
    ("missing source metadata", "lacks citation metadata"),
    ("duplicate source", "repeat a URL"),
    ("bad source date", "Invalid isoformat"),
    ("compact date", "Source dates must use"),
    ("short source row", "Malformed process source record"),
])
def test_builder_refuses_invalid_input_before_changing_core(tmp_path, monkeypatch, defect, message):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    apply = builder["apply"]
    monkeypatch.setitem(apply.__globals__, "HERE", tmp_path)
    patch = Graph().parse(HERE / "add.ttl")
    graph = Graph()
    if defect != "missing parent":
        graph.add((AREA, RDF.type, SKOS.Concept))
        graph.add((AREA, SKOS.inScheme, CORE_SCHEME))
        graph.add((AREA, SKOS.notation, Literal("DSBP-P-000713")))
        graph.add((AREA, DS.taxonomyLevel, Literal(1)))
    if defect == "existing subject":
        patch.add((AREA, SKOS.prefLabel, Literal("Unexpected change", lang="en")))
    patch.serialize(tmp_path / "add.ttl")
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as stream:
        records = list(csv.DictReader(stream))
    if defect == "missing source metadata":
        records[-1]["title"] = ""
    elif defect == "duplicate source":
        records.append(records[0])
    elif defect == "bad source date":
        records[-1]["access_date"] = "not-a-date"
    elif defect == "compact date":
        records[-1]["access_date"] = "20261206"
    with (tmp_path / "sources.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
        if defect == "short source row":
            stream.write("synthetic,only-two-columns\n")
    prior = set(graph)
    approvals = {"existing"}
    with pytest.raises(ValueError, match=message):
        apply(graph, approvals)
    assert set(graph) == prior
    assert approvals == {"existing"}


def test_used_process_identifier_is_refused_before_the_patch_changes_core():
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    graph = Graph()
    graph.add((AREA, SKOS.broader, BASE))
    prior = set(graph)
    with pytest.raises(ValueError, match="already in use"):
        builder["apply"](graph, set())
    assert set(graph) == prior


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE.parent / "B135-business-process-excellence/build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
