"""Verify the added reporting notes against the approved Core predecessor."""

from pathlib import Path
import runpy

from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import BASELINE_CORE, load, read_map, require_public_bibliography
from ds_business_process.validation.packaged_core import ARCHIVE_MAP, prune_archived_stubs

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


def test_reporting_roles_and_hierarchy_stay_distinct():
    before, *_ = BUILDER["PREVIOUS"]["build"]()
    after, *_ = BUILDER["build"]()
    sources = {BUILDER[name] for name in ("OSHA", "GRI", "API")}
    scopes = BUILDER["SCOPES"]
    api = BUILDER["API"]
    kpi = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    assert (api, RDF.type, DCTERMS.BibliographicResource) not in after
    require_public_bibliography(kpi, api)
    bibliography = after + kpi
    assert not list(before - after)
    new_statements = list(after - before)
    for term, (scope, citations) in scopes.items():
        assert (term, SKOS.scopeNote, Literal(scope, lang="en")) in after
        assert set(after.objects(term, SKOS.broader)) == {BUILDER["PARENT"]}
        assert set(after.subjects(SKOS.broader, term)) == set(before.subjects(SKOS.broader, term))
        assert set(after.objects(term, SKOS.definition)) == set(before.objects(term, SKOS.definition))
        for citation in citations:
            assert (term, DCTERMS.source, citation) in after
            require_public_bibliography(bibliography, citation)
    assert {subject for subject, _, _ in new_statements} <= scopes.keys() | sources
    assert all(predicate in {SKOS.scopeNote, SKOS.changeNote, DCTERMS.source}
               for subject, predicate, _ in new_statements if subject in scopes)


def test_working_core_uses_the_reviewed_scopes():
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    for term, (scope, citations) in BUILDER["SCOPES"].items():
        assert (term, SKOS.scopeNote, Literal(scope, lang="en")) in core
        assert set(citations) <= set(core.objects(term, DCTERMS.source))


def test_working_core_replays_with_the_published_archive_boundary():
    graph, _, approved, _, _, facts, _, _ = BUILDER["build"]()
    prune_archived_stubs(read_map(ARCHIVE_MAP), facts, load(BASELINE_CORE), graph)
    content = graph.serialize(format="turtle").rstrip() + "\n"
    assert (PROJECT / "ontology/core/core.ttl").read_text(encoding="utf-8") == content
    assert set((PROJECT / "migration/core-approved.txt").read_text(encoding="utf-8").splitlines()) == approved
