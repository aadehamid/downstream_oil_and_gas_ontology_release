"""Verify the reverse KPI graph comparison used by the term-change workflow."""

from hashlib import sha256
import json

import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS
from rdflib.util import from_n3

from ds_business_process.intake.__main__ import main as intake_main
from ds_business_process.intake.build_picklists import DS
from ds_business_process.intake.compare_terms import compare


MEASURE = DS["measure/DSBP-M-000101"]
OLD = DS["process/DSBP-P-000101"]
NEW = DS["process/DSBP-P-000102"]
FORMER_SOURCE = URIRef("https://example.com/former-source")
PUBLICATION = URIRef("https://example.com/current-source")


def graph(*, modified=False, blank="before"):
    label = Literal("Revised name" if modified else "Original name", lang="en")
    alias = Literal("Original name" if modified else "Revised name", lang="en")
    definition = Literal("Revised definition" if modified else "Original definition", lang="en")
    component = BNode(blank)
    data = Graph()
    for triple in (
        (MEASURE, RDF.type, DS.MeasureDefinition),
        (MEASURE, SKOS.prefLabel, label),
        (MEASURE, SKOS.altLabel, alias),
        (MEASURE, SKOS.definition, definition),
        (MEASURE, DCTERMS.source, PUBLICATION if modified else FORMER_SOURCE),
        (MEASURE, DS.informsProcess, NEW if modified else OLD),
        (MEASURE, DS.hasComponent, component),
        (component, DS.coefficient, Literal(1)),
    ):
        data.add(triple)
    return data


def test_reverse_comparison_round_trips_and_ignores_blank_node_ids():
    before, after = graph(), graph(modified=True, blank="after")
    assert compare(before, graph(blank="again")) == []
    change, = compare(before, after)
    assert change["subject"] == str(MEASURE)
    assert {row["predicate"] for row in change["changes"]} == {
        str(SKOS.prefLabel), str(SKOS.altLabel), str(SKOS.definition), str(DS.informsProcess), str(DCTERMS.source),
    }
    for delta in change["changes"]:
        predicate = URIRef(delta["predicate"])
        for value in delta["remove"]:
            before.remove((MEASURE, predicate, from_n3(value)))
        for value in delta["add"]:
            before.add((MEASURE, predicate, from_n3(value)))
    assert compare(before, after) == []


@pytest.mark.parametrize(("predicate", "value", "message"), [
    (DS.unitOfMeasure, Literal("barrel"), "Unsupported KPI graph changes"),
    (DS.informsProcess, URIRef("https://example.com/outside/core"), "Unsupported KPI graph changes"),
    (SKOS.altLabel, Literal("Other label", lang="fr"), "Unsupported KPI graph changes"),
    (SKOS.prefLabel, Literal("An extra preferred label", lang="en"), "needs one old and one new value"),
    (DCTERMS.source, PUBLICATION, "changes a citation without revising its definition"),
])
def test_comparison_refuses_changes_outside_supported_term_edit(predicate, value, message):
    before, after = graph(), graph()
    after.add((MEASURE, predicate, value))
    with pytest.raises(ValueError, match=message):
        compare(before, after)


def test_cli_reports_exact_input_digests_and_no_partial_output(tmp_path, capsys):
    before, after = tmp_path / "before.ttl", tmp_path / "after.ttl"
    graph().serialize(before, format="turtle")
    data = graph(modified=True)
    data.serialize(after, format="turtle")
    command = ["compare-term-changes", str(before), str(after)]
    assert intake_main(command) == 0
    answer = json.loads(capsys.readouterr().out)
    assert answer["beforeGraphSha256"] == sha256(before.read_bytes()).hexdigest()
    assert answer["afterGraphSha256"] == sha256(after.read_bytes()).hexdigest()
    assert answer["measures"][0]["subject"] == str(MEASURE)
    data.add((MEASURE, DS.isMeasureOf, NEW))
    data.serialize(after, format="turtle")
    with pytest.raises(SystemExit) as unexpected:
        intake_main(command)
    output = capsys.readouterr()
    assert unexpected.value.code == 2 and not output.out
    assert "isMeasureOf" in output.err
