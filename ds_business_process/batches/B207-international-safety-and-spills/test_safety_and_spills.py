"""Verify the safety and spill wording, preserved scope and reproducible Core build."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B206-international-air-water-waste/test_air_water_waste.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
CORE_OUTPUTS = HISTORY["CORE_OUTPUTS"]
B207_COMMIT = "8f6fc2f831f8a0373d6518f1700c87fc2b460003"


def test_only_approved_definitions_and_provenance_change():
    baseline = Graph().parse(data=HISTORY["b206_output"](CORE_OUTPUTS["--out"]), format="turtle")
    current = Graph().parse(data=b207_output(CORE_OUTPUTS["--out"]), format="turtle")
    trial = Graph() + baseline
    BUILDER["apply_safety_and_spills"](trial)
    assert isomorphic(current, trial)

    safety, spills, reporting = (BUILDER["PROCESS"][BUILDER[name]] for name in ("SAFETY", "SPILLS", "REPORTING"))
    old_safety = baseline.value(safety, SKOS.definition, any=False)
    old_spills = baseline.value(spills, SKOS.definition, any=False)
    assert set(baseline - current) == {
        (safety, SKOS.definition, old_safety),
        (spills, SKOS.definition, old_spills),
    }
    for term, former_scope in (
        (safety, str(old_safety).split("; and track process safety performance", 1)[0] + "."),
        (spills, str(old_spills)),
    ):
        previous_notes = set(baseline.objects(term, SKOS.scopeNote))
        assert set(current.objects(term, SKOS.scopeNote)) == previous_notes | {
            Literal(f"United States application. {former_scope}", lang="en")
        }
    assert "API RP 754 where applicable." in current.value(safety, SKOS.definition, any=False)

    for term, count in ((safety, 1), (spills, 2), (reporting, 1)):
        additions = set(current.objects(term, DCTERMS.source)) - set(baseline.objects(term, DCTERMS.source))
        assert len(additions) == count
        for source in additions:
            require_public_bibliography(current, source)


def b207_output(path):
    root = HERE.parents[2]
    relative_path = path.relative_to(root)
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B207_COMMIT}:{relative_path.as_posix()}"], cwd=root,
    )


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in CORE_OUTPUTS.items()}
    args = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b207_output(CORE_OUTPUTS[option]), output.name
