"""Check the international wording, source links and exact Core replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B200-refinery-plan-approval-boundary/test_regional_plan_approval.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_only_approved_definitions_and_evidence_change():
    baseline = Graph().parse(data=HISTORY["b200_output"](RELEASE_FILES["--out"]), format="turtle")
    current = Graph().parse(RELEASE_FILES["--out"])
    trial = Graph() + baseline
    BUILDER["apply_definitions"](trial)
    assert isomorphic(trial, current)

    terms = {BUILDER["PROCESS"][identifier] for identifier in BUILDER["DEFINITIONS"]}
    assert set(baseline - current) == {
        (term, SKOS.definition, baseline.value(term, SKOS.definition, any=False)) for term in terms
    }
    for term in terms:
        old_definition = baseline.value(term, SKOS.definition, any=False)
        assert set(current.objects(term, SKOS.scopeNote)) == {
            *baseline.objects(term, SKOS.scopeNote), Literal(f"United States application. {old_definition}", lang="en")
        }
        old_sources = set(baseline.objects(term, DCTERMS.source))
        sources = set(current.objects(term, DCTERMS.source))
        assert old_sources < sources
        assert len(sources - old_sources) == 2
        for source in sources - old_sources:
            require_public_bibliography(current, source)


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[option].read_bytes(), output.name
