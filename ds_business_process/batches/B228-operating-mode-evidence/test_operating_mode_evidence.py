"""Prove the cited terminology leaves the operating-mode assignments intact."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B226-planning-level-evidence/test_planning_level_evidence.py"))
RELEASE_FILES = HISTORY["B226_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
SOURCE = "https://nvlpubs.nist.gov/nistpubs/SpecialPublications/NIST.SP.800-37r2.pdf"


def test_only_two_existing_modes_gain_documentary_evidence():
    prior = Graph().parse(data=HISTORY["b226_output"](RELEASE_FILES["--out"]), format="turtle")
    current = Graph().parse(RELEASE_FILES["--out"])
    rebuilt = Graph() + prior
    additions = BUILDER["apply_citations"](rebuilt)
    assert isomorphic(rebuilt, current)
    assert len(current) == len(prior) + 7

    ds = BUILDER["DS"]
    source = URIRef(SOURCE)
    require_public_bibliography(current, source)
    assert set(current.subjects(DCTERMS.source, source)) == {
        ds["operating-mode/periodic"], ds["operating-mode/event-driven"],
    }
    assert set(prior.subject_objects(ds.operatingMode)) == set(current.subject_objects(ds.operatingMode))
    for code, count in (("periodic", 194), ("event-driven", 105), ("continuous", 91)):
        term = ds[f"operating-mode/{code}"]
        for predicate in (SKOS.prefLabel, SKOS.definition, SKOS.notation, SKOS.inScheme, SKOS.topConceptOf):
            assert current.value(term, predicate, any=False) == prior.value(term, predicate, any=False)
        assert len(set(current.subjects(ds.operatingMode, term))) == count
    old_approval = set(HISTORY["b226_output"](RELEASE_FILES["--approved-out"]).decode().splitlines())
    assert set(RELEASE_FILES["--approved-out"].read_text().splitlines()) == old_approval | additions


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[option].read_bytes(), output.name
