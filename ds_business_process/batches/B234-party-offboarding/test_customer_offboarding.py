"""Check the published offboarding definition, its references and the account cases."""

from collections import Counter
from pathlib import Path
import subprocess

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
CASES = Namespace("https://example.org/dsbp/offboarding/")
TERM = DSBP["lifecycle-stage/offboarding"]
SOURCES = {
    URIRef("https://www.ampol.com.au/business/products-and-services/fuel-cards/ampolcard/terms-and-conditions"),
    URIRef("https://www.wexinc.com/motorpass/app-terms-conditions/"),
}
DEFINITION = Literal(
    "The stage in which the company ends a customer relationship or closes the customer account within that relationship.",
    lang="en",
)
SCOPE = Literal(
    "A temporary hold on an open account or an individual card is part of ongoing risk management. "
    "Amounts due can remain payable after closure. "
    "The stage links identify processes that contribute to closure in their existing scope.",
    lang="en",
)


def test_offboarding_replay_keeps_the_stage_and_its_recording_process():
    inputs = predecessor_outputs("party")
    before = replay("party", *inputs, through="B232-party-industry-code")
    after = replay("party", *inputs, through=HERE.name)
    for path, contents in after.items():
        historical = subprocess.check_output(
            ["git", "--no-replace-objects", "show",
             f"d08c8e9e3e9bf0a15f83fdf73ed45065060c2fbf:ds_business_process/{path.as_posix()}"], cwd=PROJECT,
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
    assert new.value(TERM, SKOS.definition, any=False) == DEFINITION
    assert new.value(TERM, SKOS.scopeNote, any=False) == SCOPE
    assert set(new.objects(TERM, DCTERMS.source)) == SOURCES
    for source in SOURCES:
        require_public_bibliography(new, source)
    stages = set(new.objects(DSBP["lifecycle-stage"], SKOS.hasTopConcept))
    assert len(stages) == 6 and stages == set(old.objects(DSBP["lifecycle-stage"], SKOS.hasTopConcept))
    assert set(new.objects(TERM, DSBP.stageProcess)) == {DSBP["process/DSBP-P-000597"], DSBP["process/DSBP-P-000623"]}

    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    master = core.value(DSBP["process/DSBP-P-000597"], SKOS.definition, any=False)
    assert "retire these records on authorized submissions" in str(master)


def test_lifecycle_cases_distinguish_holds_closed_accounts_and_remaining_debt():
    regression = PROJECT / "regression"
    name = "q111-customer-offboarding"
    query = (regression / "queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(regression / "answers" / f"{name}.csv")
    graph = Graph().parse(PROJECT / PARTY).parse(HERE / "cases.ttl")
    observed_columns, rows = answer_rows(graph, query)
    assert observed_columns == columns and Counter(rows) == Counter(expected)
    assert len(rows) == 4
    assert {(row[0].rsplit("/", 1)[-1], row[1].rsplit("/", 1)[-1], row[2]) for row in rows} == {
        ("closedWithBalance", "offboarding", "true"),
        ("closedWithoutPriorHold", "offboarding", "false"),
        ("individualCardSuspended", "relationship-management", "false"),
        ("openAccountOnHold", "risk-management", "true"),
    }

    wrong_definition = Graph() + graph
    wrong_definition.set((TERM, SKOS.definition, Literal(
        "The customer is suspended or closed and made inactive in the company's systems.", lang="en",
    )))
    _, wrong_rows = answer_rows(wrong_definition, query)
    assert len(wrong_rows) == len(rows) and Counter(wrong_rows) != Counter(expected)
    wrong_case = Graph() + graph
    wrong_case.set((CASES.individualCardSuspended, CASES.accountClosed, Literal(True)))
    _, wrong_rows = answer_rows(wrong_case, query)
    assert len(wrong_rows) == len(rows) and Counter(wrong_rows) != Counter(expected)
