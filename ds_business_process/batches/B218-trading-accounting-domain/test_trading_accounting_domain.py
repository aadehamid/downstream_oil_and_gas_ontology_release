"""Verify the revised business-domain definition and exact Core replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Namespace
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B212-grease-manufacturing/test_grease_manufacturing.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
B218_OUTPUTS = HISTORY["B212_OUTPUTS"]
B218_COMMIT = "12facb389b518b80e7681ed81d5a9033eb6c04bf"
DS = Namespace("https://w3id.org/ds-bp/ontology/")


def b218_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B218_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_definition_fits_the_existing_accounting_assignments_and_reuses_filings():
    before = Graph().parse(data=HISTORY["b212_output"](B218_OUTPUTS["--out"]), format="turtle")
    actual = Graph().parse(data=b218_output(B218_OUTPUTS["--out"]), format="turtle")
    expected = Graph() + before
    changed_subjects = BUILDER["apply_definition"](expected)
    term = BUILDER["TERM"]
    assert isomorphic(actual, expected)
    assert actual.value(term, SKOS.definition, any=False) == BUILDER["DEFINITION"]

    assignments = {DS[f"process/DSBP-P-{number:06d}"] for number in range(326, 339)}
    assert set(before.subjects(DS.businessDomain, term)) == assignments
    assert set(actual.subjects(DS.businessDomain, term)) == assignments
    for predicate in (SKOS.prefLabel, SKOS.notation, SKOS.inScheme, SKOS.topConceptOf):
        assert set(before.objects(term, predicate)) == set(actual.objects(term, predicate))

    citations = set(actual.objects(term, DCTERMS.source))
    assert len(citations) == 4
    assert set(BUILDER["FILINGS"]) < citations
    for source in citations:
        require_public_bibliography(actual, source)
    for source in BUILDER["FILINGS"]:
        assert set(before.predicate_objects(source)) == set(actual.predicate_objects(source))
    assert changed_subjects == {str(term), *map(str, citations - set(BUILDER["FILINGS"]))}
    approved = set(b218_output(B218_OUTPUTS["--approved-out"]).decode().splitlines())
    prior_approved = set(HISTORY["b212_output"](B218_OUTPUTS["--approved-out"]).decode().splitlines())
    assert approved == prior_approved | changed_subjects


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B218_OUTPUTS.items()}
    arguments = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b218_output(B218_OUTPUTS[option]), output.name
