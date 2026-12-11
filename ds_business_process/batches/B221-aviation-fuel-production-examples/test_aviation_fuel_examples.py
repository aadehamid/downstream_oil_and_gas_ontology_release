"""Check aviation fuel example placement, source scope and Core byte replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B220-finance-domain-evidence/test_finance_domain_evidence.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
B221_OUTPUTS = HISTORY["B220_OUTPUTS"]


B221_COMMIT = "d8301659839d5c2b124ca453aebbbefe04b10157"


def b221_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B221_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_aviation_fuel_examples_extend_two_existing_processes_with_public_evidence():
    before = Graph().parse(data=HISTORY["b220_output"](B221_OUTPUTS["--out"]), format="turtle")
    actual = Graph().parse(data=b221_output(B221_OUTPUTS["--out"]), format="turtle")
    rebuilt = Graph() + before
    approved = BUILDER["apply_examples"](rebuilt)
    assert isomorphic(rebuilt, actual)
    source_rows = BUILDER["SOURCE_TOOLS"]["READ_SOURCES"](HERE / "sources.csv")

    for identifier, (example, keys) in BUILDER["EXAMPLES"].items():
        process = BUILDER["PROCESS"][identifier]
        assert set(actual.objects(process, SKOS.example)) - set(before.objects(process, SKOS.example)) == {
            Literal(example, lang="en")
        }
        for predicate in (SKOS.definition, SKOS.scopeNote, SKOS.broader):
            assert set(before.objects(process, predicate)) == set(actual.objects(process, predicate))
        added = set(actual.objects(process, DCTERMS.source)) - set(before.objects(process, DCTERMS.source))
        assert {str(source) for source in added} == {source_rows[key]["url"] for key in keys}
        for source in added:
            require_public_bibliography(actual, source)

    prior_approval = set(HISTORY["b220_output"](B221_OUTPUTS["--approved-out"]).decode().splitlines())
    current_approval = set(b221_output(B221_OUTPUTS["--approved-out"]).decode().splitlines())
    assert current_approval == prior_approval | approved


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B221_OUTPUTS.items()}
    arguments = [piece for option, path in outputs.items() for piece in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b221_output(B221_OUTPUTS[option]), output.name
