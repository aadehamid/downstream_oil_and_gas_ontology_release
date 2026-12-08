"""Check the approved HR wording and the preserved workforce boundaries."""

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


def test_approved_hr_definition_preserves_other_assertions():
    previous, _, previous_approved, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approved, *_ = BUILDER["build"]()
    term = BUILDER["TERM"]
    definition = Literal(
        "Recruit, develop and retain the workforce. Plan succession, set pay and benefits, manage employee and "
        "labor relations, and report workforce information under the applicable requirements.",
        lang="en",
    )
    assert approved == previous_approved
    assert set(previous - graph) == {(term, SKOS.definition, BUILDER["BEFORE"])}
    assert set(graph - previous) == {(term, SKOS.definition, definition), (term, SKOS.changeNote, BUILDER["NOTE"])}
    for source in graph.objects(term, DCTERMS.source):
        require_public_bibliography(graph, source)


def test_chain_reproduces_working_core_and_migration_outputs(tmp_path):
    expected_commit = "cd7504c466dac29ae7fcd9ee117799c23a91cde8"
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit=expected_commit,
    )
    repo = HERE.parents[2]
    release_paths = [path.relative_to(repo) for path in RELEASE_FILES.values()]
    subprocess.run(["git", "-C", str(repo), "diff", "--quiet", expected_commit, "--", *release_paths], check=True)
