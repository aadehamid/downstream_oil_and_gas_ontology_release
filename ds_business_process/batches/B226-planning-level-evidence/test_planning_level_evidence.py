"""Check planning-level citation scope and replay the recorded Core outputs."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B223-process-cadence-evidence/test_process_cadence_evidence.py"))
B226_OUTPUTS = HISTORY["B223_OUTPUTS"]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
B226_COMMIT = "b0e7dee663c126a0978253b145c3002e28789ca3"


def b226_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B226_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


DEFINITIONS = {
    "strategic": ("Long-horizon direction setting.", 27),
    "tactical": ("Medium-horizon planning within the strategy.", 44),
    "operational": ("Short-horizon execution planning.", 0),
}


def test_citations_leave_all_planning_levels_and_assignments_intact():
    prior = Graph().parse(data=HISTORY["b223_output"](B226_OUTPUTS["--out"]), format="turtle")
    actual = Graph().parse(data=b226_output(B226_OUTPUTS["--out"]), format="turtle")
    rebuilt = Graph() + prior
    approved = BUILDER["apply_citations"](rebuilt)
    assert isomorphic(rebuilt, actual)

    ds = BUILDER["DS"]
    source = BUILDER["SOURCE"]
    assert set(actual.subjects(DCTERMS.source, source)) == {ds[f"planning-level/{code}"] for code in DEFINITIONS}
    require_public_bibliography(actual, source)
    assert set(prior.subject_objects(ds.planningLevel)) == set(actual.subject_objects(ds.planningLevel))
    for code, (definition, count) in DEFINITIONS.items():
        term = ds[f"planning-level/{code}"]
        assert actual.value(term, SKOS.prefLabel, any=False) == Literal(code.title(), lang="en")
        assert actual.value(term, SKOS.definition, any=False) == Literal(definition, lang="en")
        assert actual.value(term, SKOS.inScheme, any=False) == ds.PlanningLevel
        assert len(set(actual.subjects(ds.planningLevel, term))) == count

    old_approval = set(HISTORY["b223_output"](B226_OUTPUTS["--approved-out"]).decode().splitlines())
    assert set(b226_output(B226_OUTPUTS["--approved-out"]).decode().splitlines()) == old_approval | approved


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B226_OUTPUTS.items()}
    arguments = [value for pair in outputs.items() for value in (pair[0], str(pair[1]))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b226_output(B226_OUTPUTS[option]), output.name
