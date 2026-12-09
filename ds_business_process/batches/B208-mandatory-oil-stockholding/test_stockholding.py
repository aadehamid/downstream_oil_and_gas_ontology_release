"""Check the two inventory scope changes, public evidence and exact Core replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B207-international-safety-and-spills/test_safety_and_spills.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_inventory_scopes_preserve_existing_boundaries_and_add_only_cited_evidence():
    baseline = Graph().parse(data=HISTORY["b207_output"](RELEASE_FILES["--out"]), format="turtle")
    actual = Graph().parse(RELEASE_FILES["--out"])
    trial = Graph() + baseline
    public_sources = BUILDER["apply_stockholding"](trial)
    assert isomorphic(actual, trial)
    assert not set(baseline - actual)
    terms = {BUILDER["PROCESS"][identifier] for identifier in BUILDER["SCOPE"]}
    assert {str(term) for term in (actual - baseline).subjects()} == public_sources | set(map(str, terms))
    for identifier, (scope, _, keys) in BUILDER["SCOPE"].items():
        term = BUILDER["PROCESS"][identifier]
        assert set(actual.objects(term, SKOS.scopeNote)) == set(baseline.objects(term, SKOS.scopeNote)) | {
            Literal(scope, lang="en")
        }
        citations = set(actual.objects(term, DCTERMS.source)) - set(baseline.objects(term, DCTERMS.source))
        assert len(citations) == len(keys)
        for source in citations:
            require_public_bibliography(actual, source)


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[option].read_bytes(), output.name
