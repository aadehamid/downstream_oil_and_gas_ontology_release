"""Check the revised Finance responsibility against its predecessor and package inputs."""

import csv
import json
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map, require_public_bibliography
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
FINANCE = BUILDER["FINANCE"]
REPORTING = BUILDER["REPORTING"]
FORMS = BUILDER["FORM_SOURCES"]
RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}


def test_reporting_retains_its_finance_placement_and_cites_the_four_programs():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert set(graph.objects(REPORTING, SKOS.broader)) == {FINANCE}
    assert graph.value(REPORTING, SKOS.definition, any=False) == Literal(
        (HERE / "definition.txt").read_text().strip(), lang="en"
    )
    assert graph.value(REPORTING, SKOS.scopeNote, any=False) == Literal(
        (HERE / "scope.txt").read_text().strip(), lang="en"
    )
    assert set(graph.objects(REPORTING, DCTERMS.source)) == FORMS
    assert FORMS <= set(graph.objects(FINANCE, DCTERMS.source))
    assert BUILDER["NEW_CLAUSE"] in graph.value(FINANCE, SKOS.definition, any=False)
    assert any(BUILDER["NEW_INPUTS"] in note for note in graph.objects(FINANCE, SKOS.scopeNote))
    for form in FORMS:
        require_public_bibliography(graph, form)


def test_current_core_replays_after_archived_stubs_are_removed():
    graph, rows, approved, terms, sources, facts, removals, _ = BUILDER["build"]()
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    assert RELEASE_FILES["--out"].read_text() == graph.serialize(format="turtle").rstrip() + "\n"
    assert RELEASE_FILES["--approved-out"].read_text().splitlines() == sorted(approved)
    for option, expected in (("--map-out", rows), ("--term-map-out", terms),
                             ("--source-map-out", sources), ("--fact-map-out", facts)):
        with RELEASE_FILES[option].open(newline="") as stream:
            assert list(csv.DictReader(stream)) == expected, option
    recorded_removals = RELEASE_FILES["--removals-out"].read_text().splitlines()
    assert [line for line in recorded_removals if line and not line.startswith("#")] == list(removals)
    trace = {row["new_iri"]: row["note"] for row in rows}
    assert BUILDER["DECISION"] in trace[str(FINANCE)]


def test_energy_reporting_routes_and_coverage_controls(monkeypatch):
    stage = runpy.run_path(str(PROJECT / "batches/B70-core-release-shapes/stage_core.py"))["prepare_core"]
    replay_script = PROJECT / "batches/B72-release-package-inputs/replay_questions.py"
    monkeypatch.syspath_prepend(str(replay_script.parent))
    replay = runpy.run_path(str(replay_script))
    regression = PROJECT / "regression"
    case = json.loads((regression / "cases.json").read_text())["energy-reporting-scope"]
    core = stage(Graph().parse(RELEASE_FILES["--out"]))
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    assert replay["case_findings"](case, {"core": core}, regression, shapes={"core": shapes}) == []

    terminal_form = URIRef("https://www.eia.gov/survey/form/eia_815/instructions.pdf")
    core.remove((REPORTING, DCTERMS.source, terminal_form))
    broken = replay["case_findings"](case, {"core": core}, regression, shapes={"core": shapes})
    assert len(broken) == 1 and "1 missing, 0 not expected" in broken[0]
