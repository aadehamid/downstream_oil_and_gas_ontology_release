"""Check the revised Finance responsibility against its predecessor and package inputs."""

from pathlib import Path
import runpy

from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map, require_public_bibliography
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
FINANCE = BUILDER["FINANCE"]
REPORTING = BUILDER["REPORTING"]
FORMS = BUILDER["FORM_SOURCES"]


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
    for form in FORMS:
        require_public_bibliography(graph, form)


def test_current_core_replays_after_archived_stubs_are_removed():
    graph, rows, approved, _, _, facts, _, _ = BUILDER["build"]()
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    assert (PROJECT / "ontology/core/core.ttl").read_text() == graph.serialize(format="turtle").rstrip() + "\n"
    assert set((PROJECT / "migration/core-approved.txt").read_text().splitlines()) == approved
    trace = {row["new_iri"]: row["note"] for row in rows}
    assert BUILDER["DECISION"] in trace[str(FINANCE)]
