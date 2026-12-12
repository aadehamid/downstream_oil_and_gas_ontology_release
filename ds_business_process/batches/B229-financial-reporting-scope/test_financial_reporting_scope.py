"""Check the Finance reporting boundary and reproduce the recorded Core files."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B228-operating-mode-evidence/test_operating_mode_evidence.py"))
B229_OUTPUTS = HISTORY["B228_OUTPUTS"]
B229_COMMIT = "6d241b5f9b2ebad89b8a3fd430ea464a038662f0"
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


def b229_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B229_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_reporting_scope_preserves_existing_handoffs_and_us_application():
    prior = Graph().parse(data=HISTORY["b228_output"](B229_OUTPUTS["--out"]), format="turtle")
    current = Graph().parse(data=b229_output(B229_OUTPUTS["--out"]), format="turtle")
    reconstructed = Graph() + prior
    additions = BUILDER["apply_scope"](reconstructed)
    assert isomorphic(reconstructed, current)
    process = BUILDER["PROCESS"]
    assert current.value(process, SKOS.broader, any=False) == prior.value(process, SKOS.broader, any=False)
    original = prior.value(process, SKOS.definition, any=False)
    assert current.value(process, SKOS.definition, any=False) == BUILDER["DEFINITION"]
    assert set(current.objects(process, SKOS.scopeNote)) == set(prior.objects(process, SKOS.scopeNote)) | {
        Literal(f"United States application. {original}", lang="en"), BUILDER["REPORTING_SCOPE"],
    }
    new_sources = set(current.objects(process, DCTERMS.source)) - set(prior.objects(process, DCTERMS.source))
    assert len(new_sources) == 4
    for source in new_sources:
        require_public_bibliography(current, source)
        assert set(current.subjects(DCTERMS.source, source)) == {process}
    old_approvals = set(HISTORY["b228_output"](B229_OUTPUTS["--approved-out"]).decode().splitlines())
    assert set(b229_output(B229_OUTPUTS["--approved-out"]).decode().splitlines()) == old_approvals | additions


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B229_OUTPUTS.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b229_output(B229_OUTPUTS[option]), output.name
