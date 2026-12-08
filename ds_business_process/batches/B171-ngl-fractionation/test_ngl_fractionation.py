"""Check the fractionation scope, bibliography and output replay."""

from pathlib import Path
import runpy
import subprocess

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_fractionation_is_a_midstream_separation_process():
    previous, _, prior_approval, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approved, *_ = BUILDER["build"]()
    term = BUILDER["PROCESS"]["DSBP-P-000910"]
    parent = BUILDER["PARENT"]
    assert graph.value(term, SKOS.definition, any=False) == Literal(
        "Separate mixed natural gas liquids into product streams that meet the applicable specifications.",
        lang="en",
    )
    assert set(graph.objects(term, SKOS.broader)) == {parent}
    assert set(graph.subjects(SKOS.broader, parent)) == set(previous.subjects(SKOS.broader, parent)) | {term}
    assert set(previous - graph) == {(parent, SKOS.editorialNote, BUILDER["OLD_NOTE"])}
    assert (parent, SKOS.editorialNote, BUILDER["NEW_NOTE"]) in graph
    scope = str(graph.value(term, SKOS.scopeNote, any=False))
    assert "Extraction from natural gas, chemical conversion of the separated products, storage and transport have separate process scopes." in scope
    sources = set(graph.objects(term, DCTERMS.source))
    assert len(sources) == 5
    assert approved - prior_approval == {"DSBP-P-000910"} | set(map(str, sources))
    for source in sources:
        require_public_bibliography(graph, source)


def test_chain_reproduces_working_core_and_migration_outputs(tmp_path):
    expected_commit = "142906544bc0505990400c6ae99a8153f6a0ef4a"
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit=expected_commit,
    )
    repo = HERE.parents[2]
    release_paths = [path.relative_to(repo) for path in RELEASE_FILES.values()]
    subprocess.run(["git", "-C", str(repo), "diff", "--quiet", expected_commit, "--", *release_paths], check=True)
