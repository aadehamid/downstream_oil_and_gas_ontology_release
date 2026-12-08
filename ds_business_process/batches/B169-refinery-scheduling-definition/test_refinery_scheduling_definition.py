"""Check the reviewed refinery scheduling text and its evidence."""

from pathlib import Path
import runpy
import subprocess

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_scheduling_definition_preserves_existing_hierarchy_and_scope():
    previous, _, prior_approval, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approved, *_ = BUILDER["build"]()
    term = BUILDER["TERM"]
    citations = set(graph.objects(term, DCTERMS.source))
    assert len(citations) == 4 and BUILDER["JOLY"] in citations
    assert approved - prior_approval == set(map(str, citations - {BUILDER["JOLY"]}))
    assert set(previous - graph) == {(term, SKOS.definition, BUILDER["BEFORE"])}
    assert graph.value(term, SKOS.definition, any=False) == Literal(
        "Translate refinery production targets and operating constraints into feasible site schedules. Sequence "
        "production activities and reconcile scheduled production requirements with available resources, including "
        "utilities, within operating limits.",
        lang="en",
    )
    assert {str(value).rsplit("/", 1)[-1] for value in graph.subjects(SKOS.broader, term)} == {
        "DSBP-P-000214", "DSBP-P-000218", "DSBP-P-000225",
    }
    scope = str(BUILDER["SCOPE"])
    assert (term, SKOS.scopeNote, BUILDER["SCOPE"]) in graph
    assert "Production Scheduling develops the dated sequence." in scope
    assert "Energy & Utility Management supplies relevant constraints and analysis." in scope
    assert set(graph.objects(term, SKOS.broader)) == {
        URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-000684"),
    }
    for citation in citations:
        require_public_bibliography(graph, citation)


def test_chain_reproduces_working_core_and_migration_outputs(tmp_path):
    expected_commit = "45e663391410b0ae0170f1aa99743a946e02f7cb"
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit=expected_commit,
    )
    repo = HERE.parents[2]
    release_paths = [path.relative_to(repo) for path in RELEASE_FILES.values()]
    subprocess.run(["git", "-C", str(repo), "diff", "--quiet", expected_commit, "--", *release_paths], check=True)
