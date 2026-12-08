"""Replay the approved definition and exercise both forbidden component links."""

import csv
from hashlib import sha256
import json
from pathlib import Path

from rdflib import BNode, Graph, Literal, Namespace
from rdflib.compare import isomorphic
from rdflib.namespace import SKOS

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

PROJECT = Path(__file__).resolve().parents[2]
KPI_PATH = Path("ontology/kpi/kpi.ttl")
MANIFEST_PATH = KPI_PATH.with_name("manifest.json")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
MEASURE = Namespace("https://w3id.org/ds-bp/ontology/measure/")
THROUGHPUT = MEASURE["DSBP-M-000004"]
DISTILLATION_INPUT = MEASURE["DSBP-M-000001"]
Q109 = "q109-refinery-throughput-overlap"


def test_reviewed_throughput_replays_and_keeps_only_source_scoped_components():
    generated = predecessor_outputs("kpi")
    state = replay("kpi", *generated)
    assert all((PROJECT / name).read_bytes() == data for name, data in state.items())
    graph = Graph().parse(data=state[KPI_PATH], format="turtle")
    manifest = json.loads(state[MANIFEST_PATH])
    assert manifest["triples"] == len(graph)
    assert manifest["files"]["kpi.ttl"] == sha256(state[KPI_PATH]).hexdigest()
    assert {"DSBP-DEC-0335", "DSBP-DEC-0336"} <= set(manifest["decisions"])
    assert graph.value(THROUGHPUT, DSBP.additivity) == DSBP["additivity/semi-additive"]
    assert graph.value(THROUGHPUT, DSBP.unitOfMeasure) == Literal("barrels per day")
    assert graph.value(THROUGHPUT, DSBP.isMeasureOf) == DSBP["process/DSBP-P-000217"]
    assert graph.value(THROUGHPUT, DSBP.informsProcess) == DSBP["process/DSBP-P-000684"]
    note = str(graph.value(THROUGHPUT, SKOS.scopeNote))
    assert "reporting boundaries do not overlap" in note
    assert "sum the volumes and divide by the elapsed days" in note
    components = set(graph.objects(THROUGHPUT, DSBP.hasComponent))
    assert len(components) == 2
    assert all(graph.value(component, DSBP.componentLabel) for component in components)
    assert all(not graph.value(component, DSBP.componentMeasure) for component in components)

    previous = replay("kpi", *generated, through="B203-refinery-qudt-units")
    before = Graph().parse(data=previous[KPI_PATH], format="turtle")

    def outside_throughput(data):
        subjects = {THROUGHPUT}
        pending = [THROUGHPUT]
        while pending:
            for obj in data.objects(pending.pop()):
                if isinstance(obj, BNode) and obj not in subjects:
                    subjects.add(obj)
                    pending.append(obj)
        remainder = Graph()
        for triple in data:
            if triple[0] not in subjects:
                remainder.add(triple)
        return remainder

    assert isomorphic(outside_throughput(before), outside_throughput(graph))


def test_overlap_query_catches_each_old_representation_on_its_own():
    base = PROJECT / "regression"
    graph = Graph().parse(PROJECT / KPI_PATH)
    query = (base / "queries" / f"{Q109}.rq").read_text()
    assert list(graph.query(query)) == []

    fixture = Graph().parse(base / "fixtures/refinery-throughput-overlap.ttl")
    with (base / "control-answers" / f"{Q109}.csv").open(newline="") as handle:
        expected = [row["representation"] for row in csv.DictReader(handle)]
    assert [str(row.representation) for row in (graph + fixture).query(query)] == expected

    direct = (THROUGHPUT, DSBP.hasComponentMeasure, DISTILLATION_INPUT)
    graph.add(direct)
    assert [str(row.representation) for row in graph.query(query)] == ["direct"]
    fixture.remove(direct)
    graph.remove(direct)
    assert [str(row.representation) for row in (graph + fixture).query(query)] == ["qualified"]
