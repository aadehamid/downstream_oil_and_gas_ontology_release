"""Verify source coverage and the exact withheld Value Stream handoff."""

import csv
import json
from pathlib import Path
import subprocess

from rdflib import Graph, Namespace, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
B194_COMMIT = "802e238f64f2fd8c3c6afa0a2e626038761ae472"
BUILDS_ON = ("B189-core-definition-evidence",)
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
EDGE = (
    DSBP["value-stream-process/otc-root-cause-action-plan"],
    DSBP.feeds,
    DSBP["value-stream-process/otc-maintain-commercial-policies"],
)


def test_value_stream_replay_withholds_only_the_reviewed_handoff():
    outputs, paths = predecessor_outputs("value-stream")
    prior = replay("value-stream", outputs, paths, through=BUILDS_ON[0])
    present = replay("value-stream", outputs, paths, through=HERE.name)
    for path, content in present.items():
        expected = subprocess.check_output([
            "git", "--no-replace-objects", "show", f"{B194_COMMIT}:ds_business_process/{path.as_posix()}",
        ], cwd=PROJECT)
        assert expected == content, path
    module = paths["module"].relative_to(PROJECT)
    before = Graph().parse(data=prior[module], format="turtle")
    after = Graph().parse(data=present[module], format="turtle")
    assert EDGE in before and EDGE not in after
    with (PROJECT / "migration/value-stream-flow-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    row, = (row for row in rows if row["decision"] == "DSBP-DEC-0326")
    reviewed_flows = HERE.parent / "B58-commercial-hydrocarbon-lifecycle/flow-dispositions.csv"
    with reviewed_flows.open(newline="", encoding="utf-8") as stream:
        earlier_rows = list(csv.DictReader(stream))
    assert len(rows) == len(earlier_rows) + 1
    assert {entry["subject"]: entry for entry in rows if entry["decision"] == "DSBP-DEC-0158"} == {
        entry["subject"]: entry for entry in earlier_rows
    }
    assert row["status"] == "withheld"
    assert tuple(URIRef(row[key]) for key in ("subject", "predicate", "object")) == EDGE
    assert tuple(row[key].rsplit("/", 1)[-1] for key in (
        "baseline_subject", "baseline_predicate", "baseline_object",
    )) == tuple(term.rsplit("/", 1)[-1] for term in EDGE)
    exported = json.loads((PROJECT / "process-authority/value_stream_order_to_cash.json").read_text())
    assert exported["flows"] == []

    closure = after + Graph().parse(PROJECT / "ontology/core/core.ttl") + Graph().parse(
        PROJECT / "ontology/kpi/kpi.ttl"
    )
    with (HERE / "quotes.csv").open(newline="", encoding="utf-8") as stream:
        quotes = list(csv.DictReader(stream))
    expected = {(DSBP[row["term"]], URIRef(row["source"])) for row in quotes}
    terms = {term for term, _ in expected}
    assert len(terms) == 16
    assert {(term, source) for term in terms for source in after.objects(term, DCTERMS.source)} == expected
    assert all(row["section"].strip() and row["quote"].strip() for row in quotes)
    for _, source in expected:
        require_public_bibliography(closure, source)
    for term in terms:
        assert after.value(term, SKOS.definition, any=False) != before.value(term, SKOS.definition, any=False)
        for predicate in (SKOS.definition, SKOS.scopeNote, DCTERMS.source):
            before.remove((term, predicate, None))
            after.remove((term, predicate, None))
    before.remove(EDGE)
    assert isomorphic(before, after)
