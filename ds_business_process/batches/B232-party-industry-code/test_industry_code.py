"""Check that Industry code identifies a party under the issuing scheme."""

import csv
import json
from pathlib import Path
import subprocess

from rdflib import Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
TERM = URIRef("https://w3id.org/ds-bp/ontology/identifier-type/industry-code")
SOURCES = {
    URIRef("https://www.iata.org/en/services/data/travel-agent/global-data-products/"),
    URIRef("https://www.census.gov/naics/reference_files_tools/NAICS_Update_Process_Fact_Sheet.pdf"),
}


def test_industry_code_updates_only_its_definition_scope_and_sources():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B231-party-tax-identifier")
    after = replay("party", *inputs, through=HERE.name)
    for path, contents in after.items():
        historical = subprocess.check_output(
            ["git", "--no-replace-objects", "show",
             f"f50464d99603086734b2994d27638c4e03b7ad8a:ds_business_process/{path.as_posix()}"], cwd=PROJECT,
        )
        assert historical == contents, path
    shapes = PARTY.with_name("party-shapes.ttl")
    assert before[shapes] == after[shapes]

    old = Graph().parse(data=before[PARTY], format="turtle")
    new = Graph().parse(data=after[PARTY], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(old), to_isomorphic(new))
    assert set(removed) == {(TERM, SKOS.definition, old.value(TERM, SKOS.definition, any=False))}
    assert set(added.subjects()) == {TERM, *SOURCES}
    assert set(added.predicates(TERM)) == {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
    assert new.value(TERM, SKOS.definition, any=False) == Literal(
        "An identifier that an industry body assigns to a party.", lang="en"
    )
    assert new.value(TERM, SKOS.scopeNote, any=False) == Literal(
        "Use this value when the issuing scheme identifies the party. "
        "An economic activity code such as NAICS classifies an establishment by activity.",
        lang="en",
    )
    assert set(new.objects(TERM, DCTERMS.source)) == SOURCES
    for source in SOURCES:
        require_public_bibliography(new, source)
    assert json.loads(after[PARTY.with_name("manifest.json")])["triples"] == len(new)


def test_industry_code_appears_in_each_affected_answer_file():
    answers = PROJECT / "regression/answers"
    with (answers / "q44-sources.csv").open(encoding="utf-8", newline="") as stream:
        direct = {
            (URIRef(row["source"]), row["via"], row["title"])
            for row in csv.DictReader(stream) if row["term"] == str(TERM)
        }
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as stream:
        sources = {URIRef(row["url"]): row["title"] for row in csv.DictReader(stream)}
    assert sources.keys() == SOURCES
    assert direct == {(source, str(DCTERMS.source), title) for source, title in sources.items()}
    with (answers / "q44b-evidence-priority.csv").open(encoding="utf-8", newline="") as stream:
        assert {(row["source"], row["tier"], row["rank"]) for row in csv.DictReader(stream)
                if URIRef(row["source"]) in SOURCES} == {(str(source), "", "") for source in SOURCES}
    with (answers / "q44c-multiple-cited-sources.csv").open(encoding="utf-8", newline="") as stream:
        assert [row for row in csv.DictReader(stream) if row["term"] == str(TERM)] == [
            {"term": str(TERM), "sources": "2", "adopted": ""}
        ]
