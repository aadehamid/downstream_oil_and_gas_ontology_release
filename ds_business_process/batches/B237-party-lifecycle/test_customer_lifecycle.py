"""Check stage text, process links and representative account cases."""

from collections import Counter
from pathlib import Path
import subprocess

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import answer_rows, read_answer, require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PARTY = Path("ontology/party/party.ttl")
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
STAGES = Namespace("https://w3id.org/ds-bp/ontology/lifecycle-stage/")
EX = Namespace("https://example.org/dsbp/commercial-account-stages/")


def test_replay_generalizes_only_five_stages():
    inputs = predecessor_outputs("party")
    old_files = replay("party", *inputs, through="B234-party-offboarding")
    new_files = replay("party", *inputs, through=HERE.name)
    for path, data in new_files.items():
        historical = subprocess.check_output(
            ["git", "--no-replace-objects", "show",
             f"ed54dbbe82e0545ddd55feee25b7f795001fcea0:ds_business_process/{path.as_posix()}"], cwd=PROJECT,
        )
        assert historical == data, path
    shape = PARTY.with_name("party-shapes.ttl")
    assert old_files[shape] == new_files[shape]
    old = Graph().parse(data=old_files[PARTY], format="turtle")
    current = Graph().parse(data=new_files[PARTY], format="turtle")
    _, removed, added = graph_diff(to_isomorphic(old), to_isomorphic(current))
    terms = {STAGES[name] for name in ("prospect", "onboarding", "relationship-management", "payment-management", "risk-management")}
    assert set(removed) == {(term, SKOS.definition, old.value(term, SKOS.definition, any=False)) for term in terms}
    assert set(added.subjects()) == terms
    assert len(added) == 19
    assert set(added.predicates()) == {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
    assert set(current.subject_objects(DSBP.stageProcess)) == set(old.subject_objects(DSBP.stageProcess))
    assert len(set(current.subject_objects(DSBP.stageProcess))) == 19
    for term in terms:
        citations = set(current.objects(term, DCTERMS.source))
        assert citations
        for source in citations:
            require_public_bibliography(current, source)


@pytest.mark.parametrize(
    ("name", "count", "subject", "predicate", "wrong"),
    [
        (
            "q112a-customer-lifecycle-stages", 19, STAGES["relationship-management"], SKOS.definition,
            Literal("The company performs an annual credit-limit review through the customer portal.", lang="en"),
        ),
        ("q112b-customer-lifecycle-cases", 9, EX.openedAccount, EX.cardActive, Literal(True)),
        ("q112b-customer-lifecycle-cases", 9, EX.depositReceived, EX.paymentApplied, Literal(True)),
        ("q112b-customer-lifecycle-cases", 9, EX.closedAccount, EX.closed, Literal(False)),
    ],
)
def test_questions_detect_changed_scope_or_case_facts(name, count, subject, predicate, wrong):
    regression = PROJECT / "regression"
    query = (regression / "queries" / f"{name}.rq").read_text()
    columns, expected = read_answer(regression / "answers" / f"{name}.csv")
    graph = Graph().parse(PROJECT / PARTY).parse(PROJECT / "ontology/core/core.ttl").parse(HERE / "cases.ttl")
    actual_columns, rows = answer_rows(graph, query)
    assert columns == actual_columns and len(rows) == count
    assert Counter(rows) == Counter(expected)
    graph.set((subject, predicate, wrong))
    _, wrong_rows = answer_rows(graph, query)
    assert len(wrong_rows) == count and Counter(wrong_rows) != Counter(expected)
