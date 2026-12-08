"""Check the revised Finance responsibility against its predecessor and package inputs."""

import json
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
FINANCE = BUILDER["FINANCE"]
REPORTING = BUILDER["REPORTING"]
FORMS = BUILDER["FORM_SOURCES"]
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
HISTORICAL_FILES = {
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


def test_b183_reproduces_its_reviewed_core_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py", HISTORICAL_FILES, tmp_path,
        expected_commit="0a0aea73ed200b8ce526a629afd0b2a321ae6921",
    )


def test_energy_reporting_routes_and_coverage_controls(monkeypatch):
    stage = runpy.run_path(str(PROJECT / "batches/B70-core-release-shapes/stage_core.py"))["prepare_core"]
    replay_script = PROJECT / "batches/B72-release-package-inputs/replay_questions.py"
    monkeypatch.syspath_prepend(str(replay_script.parent))
    replay = runpy.run_path(str(replay_script))
    regression = PROJECT / "regression"
    case = json.loads((regression / "cases.json").read_text())["energy-reporting-scope"]
    core = stage(Graph().parse(HISTORICAL_FILES["--out"]))
    shapes = Graph().parse(PROJECT / "ontology/core/core-shapes.ttl")
    assert replay["case_findings"](case, {"core": core}, regression, shapes={"core": shapes}) == []

    terminal_form = URIRef("https://www.eia.gov/survey/form/eia_815/instructions.pdf")
    core.remove((REPORTING, DCTERMS.source, terminal_form))
    broken = replay["case_findings"](case, {"core": core}, regression, shapes={"core": shapes})
    assert len(broken) == 1 and "1 missing, 0 not expected" in broken[0]
