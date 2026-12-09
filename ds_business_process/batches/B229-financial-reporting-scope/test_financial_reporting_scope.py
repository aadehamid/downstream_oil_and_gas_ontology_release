"""Check the Finance reporting boundary and reproduce the working Core files."""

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
RELEASE_FILES = HISTORY["B228_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))


def test_reporting_scope_preserves_existing_handoffs_and_us_application():
    prior = Graph().parse(data=HISTORY["b228_output"](RELEASE_FILES["--out"]), format="turtle")
    current = Graph().parse(RELEASE_FILES["--out"])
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
    old_approvals = set(HISTORY["b228_output"](RELEASE_FILES["--approved-out"]).decode().splitlines())
    assert set(RELEASE_FILES["--approved-out"].read_text().splitlines()) == old_approvals | additions


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[option].read_bytes(), output.name
