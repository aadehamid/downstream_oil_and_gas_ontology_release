"""Verify the Finance definition, exclusive assignments and newest Core replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Namespace
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B219-business-domain-evidence/test_business_domain_evidence.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
RELEASE_FILES = HISTORY["B219_OUTPUTS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = Namespace(str(DS) + "process/")


def test_finance_definition_preserves_exact_assignments_and_cites_the_public_source():
    prior = Graph().parse(data=HISTORY["b219_output"](RELEASE_FILES["--out"]), format="turtle")
    current = Graph().parse(RELEASE_FILES["--out"])
    expected = Graph() + prior
    approved = BUILDER["apply_definition"](expected)
    assert isomorphic(expected, current)
    assert set(prior.subject_objects(DS.businessDomain)) == set(current.subject_objects(DS.businessDomain))

    finance = BUILDER["FINANCE"]
    finance_numbers = {145, 687} | (set(range(633, 659)) - {639, 646, 651})
    assert len(finance_numbers) == 25
    assert set(current.subjects(DS.businessDomain, finance)) == {
        PROCESS[f"DSBP-P-{number:06d}"] for number in finance_numbers
    }
    trade = DS["business-domain/finance-enabled-supply-and-trading"]
    assert set(current.subjects(DS.businessDomain, trade)) == {
        PROCESS[f"DSBP-P-{number:06d}"] for number in range(326, 339)
    }
    for number in (679, 770, 771):
        assert current.value(PROCESS[f"DSBP-P-{number:06d}"], DS.businessDomain) is None
    assert current.value(finance, SKOS.definition, any=False) == BUILDER["DEFINITION"]

    source, = current.objects(finance, DCTERMS.source)
    require_public_bibliography(current, source)
    assert approved == {str(finance), str(source)}
    for predicate in (SKOS.prefLabel, SKOS.notation, SKOS.inScheme, SKOS.topConceptOf):
        assert set(prior.objects(finance, predicate)) == set(current.objects(finance, predicate))
    prior_list = set(HISTORY["b219_output"](RELEASE_FILES["--approved-out"]).decode().splitlines())
    current_list = set(RELEASE_FILES["--approved-out"].read_text().splitlines())
    assert current_list == prior_list | approved


def test_current_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in RELEASE_FILES.items()}
    arguments = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == RELEASE_FILES[option].read_bytes(), output.name
