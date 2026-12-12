"""Verify the reviewed domain definition, external evidence and Core replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography


HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B218-trading-accounting-domain/test_trading_accounting_domain.py"))
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
B219_OUTPUTS = HISTORY["B218_OUTPUTS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
B219_COMMIT = "bdd9f44b0e47680a5208813801a7f415fb5d4638"


def b219_output(path):
    root = HERE.parents[2]
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B219_COMMIT}:{path.relative_to(root).as_posix()}"], cwd=root,
    )


def test_definitions_and_evidence_leave_business_domain_placements_intact():
    before = Graph().parse(data=HISTORY["b218_output"](B219_OUTPUTS["--out"]), format="turtle")
    after = Graph().parse(data=b219_output(B219_OUTPUTS["--out"]), format="turtle")
    expected = Graph() + before
    approved_subjects = BUILDER["apply_definitions"](expected)
    assert isomorphic(after, expected)
    assert set(before.subject_objects(DS.businessDomain)) == set(after.subject_objects(DS.businessDomain))

    term = BUILDER["REFINING"]
    risk = DS["process/DSBP-P-000146"]
    assert set(after.subjects(DS.businessDomain, term)) == {risk}
    assert after.value(term, SKOS.definition, any=False) == BUILDER["REFINING_DEFINITION"]
    assert after.value(risk, SKOS.broader, any=False) == DS["process/DSBP-P-000711"]
    for predicate in (SKOS.prefLabel, SKOS.notation, SKOS.inScheme, SKOS.topConceptOf):
        assert set(before.objects(term, predicate)) == set(after.objects(term, predicate))

    citations = set(after.objects(term, DCTERMS.source))
    records = BUILDER["SOURCE_TOOLS"]["READ_SOURCES"](HERE / "sources.csv")
    assert set(map(str, citations)) == {record["url"] for record in records.values()}
    for source in citations:
        require_public_bibliography(after, source)
    eia = URIRef("https://www.eia.gov/dnav/pet/tbldefs/pet_pnp_pct_tbldef2.asp")
    kpi = Graph().parse(HERE.parents[1] / "ontology/kpi/kpi.ttl")
    require_public_bibliography(kpi, eia)
    assert not set(after.predicate_objects(eia))
    prior_approved = set(HISTORY["b218_output"](B219_OUTPUTS["--approved-out"]).decode().splitlines())
    current_approved = set(b219_output(B219_OUTPUTS["--approved-out"]).decode().splitlines())
    assert current_approved == prior_approved | approved_subjects


def test_historical_core_outputs_reproduce_the_batch(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in B219_OUTPUTS.items()}
    arguments = [item for option, path in outputs.items() for item in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *arguments], check=True)
    for option, output in outputs.items():
        assert output.read_bytes() == b219_output(B219_OUTPUTS[option]), output.name
