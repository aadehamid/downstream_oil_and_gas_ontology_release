"""Exercise the boundaries of the read-only deployment questions."""

from hashlib import sha256
import json

import pyoxigraph as ox
import pytest
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, PROV, RDF, SKOS

from ask_deployment_questions import DPROD, DS, ODRL, QUESTIONS, fixed_query, governance_evidence, main, selected_design
from replay_questions import PROJECT, REGRESSION, scoped_graph
from test_export_technical_discovery import DEPLOY


def as_nquads(graph, name):
    triples = ox.parse(graph.serialize(format="nt"), format=ox.RdfFormat.N_TRIPLES)
    return ox.serialize(
        (ox.Quad(triple.subject, triple.predicate, triple.object, ox.NamedNode(str(name))) for triple in triples),
        format=ox.RdfFormat.N_QUADS,
    )


def test_only_governance_facts_about_selected_resources_join_lineage():
    technical = Graph()
    system = DEPLOY["systems/metering"]
    database = DEPLOY["runtime/source_databases/source"]
    snapshot = DEPLOY["runtime/versions/source-snapshot"]
    unknown = DEPLOY["runtime/versions/unknown"]
    statement = DEPLOY["policy/access"]
    policy = DEPLOY["policy/recording"]
    topic = DEPLOY["policy/recording-topic"]
    scheme = DEPLOY["profile/governanceReasons"]
    technical.add((database, DS.standsFor, system))
    technical.add((snapshot, DS.versionOf, database))
    recorded = Graph()
    for triple in (
        (system, DCTERMS.accessRights, statement),
        (statement, RDF.type, DCTERMS.RightsStatement),
        (statement, RDF.type, SKOS.Concept),
        (statement, SKOS.inScheme, scheme),
        (snapshot, ODRL.hasPolicy, policy),
        (policy, RDF.type, ODRL.Set),
        (policy, DCTERMS.subject, topic),
        (topic, RDF.type, SKOS.Concept),
        (topic, SKOS.inScheme, scheme),
        (unknown, ODRL.hasPolicy, policy),
        (unknown, DS.versionOf, database),
        (snapshot, PROV.wasDerivedFrom, unknown),
    ):
        recorded.add(triple)
    selected = governance_evidence(technical, DEPLOY, as_nquads(recorded, DEPLOY["governance/reviewed"]))
    assert (system, DCTERMS.accessRights, statement) in selected
    assert (snapshot, ODRL.hasPolicy, policy) in selected
    assert (policy, DCTERMS.subject, topic) in selected
    assert (policy, RDF.type, ODRL.Policy) in selected
    assert not list(selected.triples((unknown, None, None)))
    assert not list(selected.triples((None, PROV.wasDerivedFrom, None)))
    assert not list(selected.triples((None, DS.versionOf, None)))


def test_governance_refuses_a_different_deployment():
    data = b'<https://example.org/a> <https://example.org/p> <https://example.org/o> <https://elsewhere.example/governance/reviewed> .\n'
    with pytest.raises(ValueError, match="selected deployment's governance namespace"):
        governance_evidence(Graph(), DEPLOY, data)


def test_design_contributes_only_the_type_of_a_reviewed_product(tmp_path):
    graph = Graph()
    name = DEPLOY["observations/example"]
    mapping = DEPLOY["discovery/mapping/example"]
    asset = DEPLOY["asset/table"]
    product = DEPLOY["products/balance"]
    text = (f"<{product}> a <https://www.omg.org/spec/DPROD/DataProduct> .\n"
            f"<{asset}> <http://www.w3.org/ns/prov#wasDerivedFrom> <{product}> .\n")
    path = tmp_path / "design.ttl"
    path.write_bytes(text.encode("utf-8"))
    digest = sha256(text.encode()).hexdigest()
    graph.add((name, DCTERMS.source, mapping))
    graph.add((mapping, DEPLOY["profile/designSha256"], Literal(digest)))
    graph.add((asset, DCTERMS.isPartOf, product))
    selected, observed_digest = selected_design(graph, DEPLOY, name, path)
    assert set(selected) == {(product, RDF.type, DPROD.DataProduct)}
    assert observed_digest == digest
    path.write_text(text + "# changed\n")
    with pytest.raises(ValueError, match="differs from its reviewed SHA-256"):
        selected_design(graph, DEPLOY, name, path)


@pytest.fixture
def deployment_cases():
    cases = json.loads((REGRESSION / "cases.json").read_bytes())
    selected = {}
    for case in cases.values():
        names = set(QUESTIONS) & set(case["queries"])
        if not names:
            continue
        modules = {name: Graph().parse(PROJECT / "ontology" / name / f"{name}.ttl")
                   for name in case["modules"]}
        graph = scoped_graph(case, modules)
        selected.update((name, graph) for name in names)
    return selected


@pytest.mark.parametrize("name, system, count", [
    ("q46c-reported-source-chain-quality", "source-system-impact", 3),
    ("q46d-recorded-governance-dependencies", "source-system-impact", 3),
    ("q47c-source-system-deployment-impact", "source-system-impact", 3),
    ("q48c-recorded-replacement-coverage", "replacement-coverage", 3),
])
def test_question_system_and_measure_filters_use_actual_answers(deployment_cases, name, system, count):
    graph = deployment_cases[name]
    # The synthetic fixtures place their profile terms under this prefix.
    deployment = {"profile/": "https://example.org/deployment-profile/"}
    selected_system = f"https://example.org/{system}/meteringSystem"
    columns, rows = fixed_query(graph, deployment, name, system=selected_system)
    assert len(rows) == count
    assert all(str(row[columns.index("system")]) == selected_system for row in rows)
    _, unknown_system = fixed_query(graph, deployment, name, system="https://example.org/unknown")
    assert not unknown_system

    if "measure" in columns:
        measure = str(DS["measure/DSBP-M-000001"])
        _, measure_rows = fixed_query(graph, deployment, name, measure=measure)
        assert len(measure_rows) == (1 if name.startswith("q47c") else count)
        assert all(str(row[columns.index("measure")]) == measure for row in measure_rows)
        _, unknown_measure = fixed_query(graph, deployment, name, measure="https://example.org/unknown")
        assert not unknown_measure


@pytest.mark.parametrize("style", ["json", "csv"])
def test_main_serializes_the_selected_answer(monkeypatch, capsys, style):
    import ask_deployment_questions as command

    monkeypatch.setattr(command, "run", lambda _: {"columns": ["measure", "evidence"],
                                                  "rows": [["urn:measure", None]]})
    args = [QUESTIONS[0], "--release-tree", "bundle", "--index", "index.json",
            "--technical-dataset", "graph.nq", "--technical-sha256", "digest", "--format", style]
    assert main(args) == 0
    out = capsys.readouterr().out
    if style == "json":
        assert json.loads(out)["rows"] == [["urn:measure", None]]
    else:
        assert out == "measure,evidence\nurn:measure,\n"
