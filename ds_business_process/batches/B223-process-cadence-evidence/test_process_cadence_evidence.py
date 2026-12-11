"""Check cadence citation scope and replay the recorded Core outputs."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B221-aviation-fuel-production-examples/test_aviation_fuel_examples.py"))
B223_OUTPUTS = HISTORY["B221_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
DEFINITIONS = {
    "annual": ("Once a year.", 0),
    "quarterly": ("Once a quarter.", 0),
    "monthly": ("Once a month.", 35),
    "weekly": ("Once a week.", 16),
    "daily": ("Once a day.", 40),
}


B223_COMMIT = "161dde975450e062c55aec3a015c0ad3549e1a14"


def b223_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B223_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_citations_leave_all_cadence_terms_and_assignments_intact():
    prior = Graph().parse(data=HISTORY["b221_output"](B223_OUTPUTS["--out"]), format="turtle")
    actual = Graph().parse(data=b223_output(B223_OUTPUTS["--out"]), format="turtle")
    rebuilt = Graph() + prior
    approved = BUILDER["apply_citations"](rebuilt)
    assert isomorphic(rebuilt, actual)

    ds = BUILDER["DS"]
    source = BUILDER["SOURCE"]
    assert set(actual.subjects(DCTERMS.source, source)) == {ds[f"cadence/{code}"] for code in DEFINITIONS}
    require_public_bibliography(actual, source)
    assert set(prior.subject_objects(ds.cadence)) == set(actual.subject_objects(ds.cadence))
    for code, (definition, count) in DEFINITIONS.items():
        term = ds[f"cadence/{code}"]
        assert actual.value(term, SKOS.prefLabel, any=False) == Literal(code.title(), lang="en")
        assert actual.value(term, SKOS.definition, any=False) == Literal(definition, lang="en")
        assert actual.value(term, SKOS.inScheme, any=False) == ds.Cadence
        assert len(set(actual.subjects(ds.cadence, term))) == count

    old_approval = set(HISTORY["b221_output"](B223_OUTPUTS["--approved-out"]).decode().splitlines())
    assert set(b223_output(B223_OUTPUTS["--approved-out"]).decode().splitlines()) == old_approval | approved


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B223_OUTPUTS.items()}
    arguments = [value for pair in outputs.items() for value in (pair[0], str(pair[1]))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b223_output(B223_OUTPUTS[option]), output.name
