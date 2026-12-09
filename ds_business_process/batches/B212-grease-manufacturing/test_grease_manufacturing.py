"""Verify the lubricant scope amendment and exact Core replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B208-mandatory-oil-stockholding/test_stockholding.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
RELEASE_FILES = HISTORY["B208_OUTPUTS"]


def test_grease_manufacturing_uses_the_existing_process_and_sources():
    path = RELEASE_FILES["--out"]
    baseline = Graph().parse(data=HISTORY["b208_output"](path), format="turtle")
    actual = Graph().parse(path)
    rebuilt = Graph() + baseline
    sources = BUILDER["apply_scope"](rebuilt)
    assert isomorphic(actual, rebuilt)

    term = BUILDER["TERM"]
    previous = baseline.value(term, SKOS.scopeNote, any=False)
    scope = BUILDER["START"] + BUILDER["GREASE_SCOPE"] + previous[len(BUILDER["START"]):]
    assert actual.value(term, SKOS.scopeNote, any=False) == Literal(scope, lang="en")
    assert set(baseline - actual) == {(term, SKOS.scopeNote, previous)}
    citations = set(actual.objects(term, DCTERMS.source)) - set(baseline.objects(term, DCTERMS.source))
    assert len(citations) == 4
    assert set(map(str, citations)) == sources
    for source in citations:
        require_public_bibliography(actual, source)


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[option].read_bytes(), output.name
