"""Verify the added reporting notes against the approved Core predecessor."""

import hashlib
import json
from pathlib import Path
import runpy

from rdflib import Graph, Literal, URIRef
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
    assert (BUILDER["PROCESS_SAFETY"], DCTERMS.source, api) not in after
    citation, = after.objects(BUILDER["PROCESS_SAFETY"], DCTERMS.bibliographicCitation)
    assert str(api) in citation and "Appendices E–F" in citation
    assert not list(before - after)
    new_statements = list(after - before)
    for term, (scope, citations) in scopes.items():
        assert (term, SKOS.scopeNote, Literal(scope, lang="en")) in after
        assert set(after.objects(term, SKOS.broader)) == {BUILDER["PARENT"]}
        assert set(after.subjects(SKOS.broader, term)) == set(before.subjects(SKOS.broader, term))
        assert set(after.objects(term, SKOS.definition)) == set(before.objects(term, SKOS.definition))
        for citation in citations:
            assert (term, DCTERMS.source, citation) in after
            require_public_bibliography(after, citation)
    assert {subject for subject, _, _ in new_statements} <= scopes.keys() | sources
    assert all(predicate in {SKOS.scopeNote, SKOS.changeNote, DCTERMS.source, DCTERMS.bibliographicCitation}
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
    assert hashlib.sha256(content.encode("utf-8")).hexdigest() == "62964c2ba40ce73ece1659d09e6bfca009ffc36970f02966a83f7b7de65f7ce5"
    approvals = "".join(f"{item}\n" for item in sorted(approved)).encode("utf-8")
    assert hashlib.sha256(approvals).hexdigest() == "7387256d16d744672502c99b6a48b7685ff8e3250a851c15c4da204962b7c489"


def test_safety_populations_and_adaptation_control(monkeypatch):
    stage = runpy.run_path(str(PROJECT / "batches/B70-core-release-shapes/stage_core.py"))["prepare_core"]
    replay_script = PROJECT / "batches/B72-release-package-inputs/replay_questions.py"
    monkeypatch.syspath_prepend(str(replay_script.parent))
    replay = runpy.run_path(str(replay_script))
    regression = PROJECT / "regression"
    case = json.loads((regression / "cases.json").read_text())["safety-reporting-populations"]
    core = stage(Graph().parse(PROJECT / "ontology/core/core.ttl"))
    kpi = Graph().parse(PROJECT / "ontology/kpi/kpi.ttl")
    party = Graph().parse(PROJECT / "ontology/party/party.ttl")
    modules = {"core": core, "kpi": kpi, "party": party}
    shapes = {
        name: Graph().parse(PROJECT / "ontology" / name / f"{name}-shapes.ttl") for name in case["default_graph_shapes"]
    }
    assert replay["case_findings"](case, modules, regression, shapes=shapes) == []

    graph = replay["scoped_graph"](case, modules)
    namespace = "https://example.org/dsbp/safety-reporting/"
    graph.add((URIRef(namespace + "retailHours"), URIRef(namespace + "adoptedApiAdaptation"), Literal(True)))
    broken = replay["competency_questions"](
        graph, regression / "queries", regression / "answers", case["queries"],
    )
    assert len(broken) == 1 and "0 missing, 1 not expected" in broken[0]
