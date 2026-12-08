"""Preserve the evidence and scope of the staged deployment additions."""

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCAT, DCTERMS, PROV, RDF, SKOS

from ds_business_process.intake import build_picklists, reference_item

DS = build_picklists.DS
LOCAL = Namespace("https://deployment.example/")


@pytest.fixture
def overlay():
    graph = Graph()
    graph.add((LOCAL.registry, RDF.type, DCTERMS.BibliographicResource))
    graph.add((LOCAL.ledger, RDF.type, DS.System))
    graph.add((LOCAL.source, RDF.type, DS.Table))
    graph.add((LOCAL.summary, RDF.type, DS.View))
    graph.add((LOCAL.source, DCTERMS.title, Literal("risk.positions.open")))
    graph.add((LOCAL.summary, DCTERMS.title, Literal("risk.positions.summary")))
    return graph


def replica(source):
    return {"form": "reference-item", "answers": {
        "R1": "risk.replicas.copied", "R2": "table", "R8": str(LOCAL.ledger),
        "R9": str(LOCAL.registry), "R10": str(source),
    }}


def test_replica_stages_declared_dependencies_without_observed_lineage(overlay):
    before = set(overlay)
    staged = reference_item.proposal(Graph(), overlay, str(LOCAL), replica(LOCAL.source))
    subject = LOCAL["table/risk.replicas.copied"]
    assert (subject, RDF.type, DS.Table) in staged
    assert set(staged.objects(subject, DCTERMS.source)) == {LOCAL.registry}
    assert {(staged.value(r, DCTERMS.relation), staged.value(r, DCAT.hadRole))
            for r in staged.objects(subject, DCAT.qualifiedRelation)} == {
        (LOCAL.source, LOCAL["roles/declared-replica-source-table"]),
        (LOCAL.ledger, LOCAL["roles/declared-replica-source-system"]),
    }
    for relation in staged.objects(subject, DCAT.qualifiedRelation):
        assert (relation, RDF.type, DCAT.Relationship) in staged
        assert (relation, DCTERMS.source, LOCAL.registry) in staged
        assert (staged.value(relation, DCAT.hadRole), RDF.type, DCAT.Role) in staged
    assert all(not str(p).startswith(str(PROV)) for p in staged.predicates())
    assert set(overlay) == before
    with pytest.raises(ValueError, match="already uses the proposed qualified name"):
        reference_item.proposal(Graph(), overlay + staged, str(LOCAL), replica(LOCAL.source))


def test_a_view_cannot_supply_the_replica_table(overlay):
    lists = build_picklists.deployment_lists({"technical-graph": overlay}, [])
    assert [row["id"] for row in lists["replica-source-tables"]] == [str(LOCAL.source)]
    with pytest.raises(ValueError, match="does not describe .*summary as .*Table"):
        reference_item.proposal(Graph(), overlay, str(LOCAL), replica(LOCAL.summary))


def test_system_stages_its_names_kind_definition_and_evidence(overlay):
    kind = DS["system-kind/application"]
    reference = Graph()
    reference.add((kind, SKOS.inScheme, DS.SystemKind))
    request = {"form": "reference-item", "answers": {
        "R1": "Example scheduler", "R2": "system", "R3": "Coordinates a sample schedule.",
        "R4": ["Scheduler alias"], "R5": str(kind), "R6": str(LOCAL.registry),
    }}
    subject = LOCAL["system/example-scheduler"]
    staged = reference_item.proposal(reference, overlay, str(LOCAL), request)
    assert set(staged.triples((subject, None, None))) - set(staged.triples((subject, DCAT.qualifiedRelation, None))) == {
        (subject, RDF.type, DS.System),
        (subject, SKOS.prefLabel, Literal("Example scheduler", lang="en")),
        (subject, SKOS.altLabel, Literal("Scheduler alias", lang="en")),
        (subject, SKOS.definition, Literal("Coordinates a sample schedule.", lang="en")),
        (subject, DS.systemKind, kind),
        (subject, DCTERMS.source, LOCAL.registry),
    }
    relation = staged.value(subject, DCAT.qualifiedRelation, any=False)
    assert (relation, DCTERMS.relation, LOCAL.registry) in staged
    assert (relation, DCAT.hadRole, LOCAL["roles/system-name-evidence"]) in staged


@pytest.mark.parametrize("namespace", [str(DS), "file:///operator/", "https://example.org/operator",
                                        "https://example.org/operator/?", "https://operator@example.org/operator/"])
def test_system_namespace_must_be_an_independent_absolute_http_namespace(namespace):
    with pytest.raises(ValueError, match="deployment namespace"):
        reference_item.deployment_namespace(namespace)


def test_recover_replica_facts_refuses_unrelated_edits(overlay):
    from ds_business_process.intake import compare_reference_items

    request = replica(LOCAL.source)
    staged = reference_item.proposal(Graph(), overlay, str(LOCAL), request)
    rebuilt = Graph().parse(data=(overlay + staged).serialize(format="turtle"), format="turtle")
    assert compare_reference_items.recover(Graph(), overlay, rebuilt, str(LOCAL)) == {
        "id": str(LOCAL["table/risk.replicas.copied"]), **request,
    }
    rebuilt.add((LOCAL.ledger, SKOS.altLabel, Literal("Unreviewed change", lang="en")))
    with pytest.raises(ValueError, match="outside the recovered deployment addition"):
        compare_reference_items.recover(Graph(), overlay, rebuilt, str(LOCAL))


def test_recover_system_keeps_naming_evidence_distinct(overlay):
    from ds_business_process.intake import compare_reference_items

    reference = Graph()
    kind = DS["system-kind/application"]
    reference.add((kind, SKOS.inScheme, DS.SystemKind))
    overlay.add((LOCAL.description, RDF.type, DCTERMS.BibliographicResource))
    request = {"form": "reference-item", "answers": {
        "R1": "Example scheduler", "R2": "system", "R3": "Coordinates a sample schedule.",
        "R4": [], "R5": str(kind), "R6": str(LOCAL.registry), "R7": [str(LOCAL.description)],
    }}
    staged = reference_item.proposal(reference, overlay, str(LOCAL), request)
    after = overlay + staged
    assert compare_reference_items.recover(reference, overlay, after, str(LOCAL)) == {
        "id": str(LOCAL["system/example-scheduler"]), **request,
    }
    after.remove((LOCAL.source, DCTERMS.title, None))
    with pytest.raises(ValueError, match="outside the recovered deployment addition"):
        compare_reference_items.recover(reference, overlay, after, str(LOCAL))


def test_reject_a_duplicate_under_another_iri_and_a_conflicting_source_system(overlay):
    request = replica(LOCAL.source)
    request["answers"]["R1"] = "risk.positions.open"
    with pytest.raises(ValueError, match="already uses the proposed qualified name"):
        reference_item.proposal(Graph(), overlay, str(LOCAL), request)
    overlay.add((LOCAL.source, DS.standsFor, LOCAL.other_ledger))
    with pytest.raises(ValueError, match="supplies records for a different system"):
        reference_item.proposal(Graph(), overlay, str(LOCAL), replica(LOCAL.source))


def test_staging_serialization_keeps_noncanonical_numeric_lexical_forms(tmp_path):
    path = tmp_path / "deployment.ttl"
    data = (b'<https://example.org/a> <https://example.org/p> '
            b'"5"^^<http://www.w3.org/2001/XMLSchema#decimal> .')
    original = build_picklists.parse_graph(data, path, path.name)
    output = reference_item.serialized_candidate(original, path)
    assert set(build_picklists.parse_graph(output, path, path.name)) == set(original)
