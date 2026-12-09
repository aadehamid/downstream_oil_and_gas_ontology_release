"""Verify the discharge measures and the held intake and balance boundaries."""

from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path

from rdflib import Graph, Namespace
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.packaged_core import kpi_catalogue_findings
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
MEASURE = Namespace(str(DSBP) + "measure/")
KPI = Path("ontology/kpi/kpi.ttl")


def test_measure_replay_keeps_the_water_consumption_formula_and_links():
    generated = predecessor_outputs("kpi")
    prior = replay("kpi", *generated, through="B205-ethanol-qudt-units")
    built = replay("kpi", *generated, through=HERE.name)
    assert all((PROJECT / path).read_bytes() == data for path, data in built.items())
    before = Graph().parse(data=prior[KPI], format="turtle")
    after = Graph().parse(data=built[KPI], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(before), to_isomorphic(after))
    assert not removed
    assert not set(added.predicate_objects(MEASURE["DSBP-M-000120"]))

    with (HERE / "intake-dispositions.csv").open(newline="", encoding="utf-8") as stream:
        dispositions = list(csv.DictReader(stream))
    with (HERE.parent / "B35-kpi-module/inputs/measures.csv").open(newline="", encoding="utf-8") as stream:
        held = next(row for row in csv.DictReader(stream) if row["key"] == "water-discharged")
    assert held["status"] == "held"
    measure_ids = {MEASURE[row["measure_id"]] for row in dispositions}
    assert {s for s in added.subjects(RDF.type, DSBP.MeasureDefinition)} == measure_ids
    assert not kpi_catalogue_findings(after, DSBP)
    measure = MEASURE["DSBP-M-000177"]
    outsider = DSBP["concept-kind/structural-anchor"]
    invalid = after + Graph()
    invalid.remove((DSBP.Measures, SKOS.hasTopConcept, measure))
    invalid.add((DSBP.Measures, SKOS.hasTopConcept, outsider))
    assert kpi_catalogue_findings(invalid, DSBP) == [
        f"V2: KPI measure {measure} is missing from Measures via skos:hasTopConcept.",
        f"V2: Measures via skos:hasTopConcept includes undeclared KPI measure {outsider}.",
    ]
    assert set(added.objects(DSBP.Measures, SKOS.hasTopConcept)) == measure_ids
    reactivated, = (row for row in dispositions if row["intake_key"] == "water-discharged")
    assert reactivated["disposition"] == "reactivated"
    assert set(after.subjects(SKOS.prefLabel, after.value(MEASURE[reactivated["measure_id"]], SKOS.prefLabel))) == {
        MEASURE[reactivated["measure_id"]]
    }
    records = after + Graph().parse(PROJECT / "ontology/core/core.ttl")
    for measure in measure_ids:
        assert after.value(measure, DSBP.isMeasureOf, any=False) == DSBP["process/DSBP-P-000732"]
        assert after.value(measure, DSBP.grain, any=False)
        for source in after.objects(measure, DCTERMS.source):
            require_public_bibliography(records, source)
    counts = Counter(after.value(measure, DSBP.additivity, any=False) for measure in measure_ids)
    assert counts == {DSBP["additivity/additive"]: 2, DSBP["additivity/non-additive"]: 1}
    manifest = json.loads(built[KPI.with_name("manifest.json")])
    assert manifest["triples"] == len(after)
    assert manifest["files"]["kpi.ttl"] == sha256(built[KPI]).hexdigest()

