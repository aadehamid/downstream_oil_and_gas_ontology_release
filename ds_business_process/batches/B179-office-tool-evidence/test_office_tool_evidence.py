"""Verify the approved Office tool definition and its unchanged System context."""

import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

from rdflib import Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
sys.path.insert(0, str(PROJECT / "validation"))
from replay_structural_annotations import replay  # noqa: E402
OFFICE_TOOL = URIRef("https://w3id.org/ds-bp/ontology/system-kind/office-tool")
SOURCE = URIRef("https://www.legislation.gov.uk/eur/2008/213/annex/I")
DECISION = "DSBP-DEC-0310"


def test_office_tool_evidence_preserves_the_system_model():
    spec = importlib.util.spec_from_file_location(
        "b179_baseline", HERE.parent / "B30-system-module/build_candidate.py"
    )
    b30 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(b30)
    outputs = b30.build()
    historical = replay("system", outputs, b30.OUT, through=HERE.name)
    for path, content in historical.items():
        expected = subprocess.check_output(
            ["git", "--no-replace-objects", "show", f"ad8ac9aeec8aede9387324fb0f4c81f9bc581fe4:ds_business_process/{path.as_posix()}"],
            cwd=PROJECT,
        )
        assert content == expected, path
    baseline = Graph().parse(data=outputs["module"], format="turtle")
    ontology = PROJECT / "ontology/system/system.ttl"
    actual = Graph().parse(data=historical[ontology.relative_to(PROJECT)], format="turtle")
    assert actual.value(OFFICE_TOOL, SKOS.definition) == Literal(
        "General-purpose software used for office productivity or workplace communication, such as email, presentations or spreadsheets.",
        lang="en",
    )
    assert set(actual.subjects(DCTERMS.source, SOURCE)) == {OFFICE_TOOL}
    with (HERE / "sources.csv").open(newline="") as archive:
        record, = csv.DictReader(archive)
    assert str(SOURCE) == record["url"]
    assert actual.value(SOURCE, DCTERMS.title) == Literal(record["title"], lang="en")

    manifest = json.loads(historical[ontology.with_name("manifest.json").relative_to(PROJECT)])
    assert manifest["decisions"] == json.loads(outputs["manifest"])["decisions"] + [DECISION]
    assert manifest["triples"] == len(actual)
    assert manifest["files"][ontology.name] == hashlib.sha256(historical[ontology.relative_to(PROJECT)]).hexdigest()

    actual.remove((SOURCE, None, None))
    for predicate in (SKOS.definition, DCTERMS.source):
        baseline.remove((OFFICE_TOOL, predicate, None))
        actual.remove((OFFICE_TOOL, predicate, None))
    assert isomorphic(baseline, actual)

    rows = historical[Path("migration/system-term-map.csv")].decode().splitlines()
    current = {row["baseline_iri"]: row for row in csv.DictReader(rows)}
    previous = {row["baseline_iri"]: row for row in csv.DictReader(outputs["map"].splitlines())}
    assert current.keys() == previous.keys()
    for iri, row in current.items():
        if row["new_iri"] == str(OFFICE_TOOL):
            assert row["new_iri"] == previous[iri]["new_iri"]
            assert row["status"] == "modified"
            assert DECISION in row["note"]
        else:
            assert row == previous[iri]
