"""Check the applied Lifecycle evidence, historical scope, and competency answers."""
import importlib.util
import json
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Literal
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b58_lifecycle", HERE / "build_candidate.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


@pytest.fixture(scope="module")
def outputs():
    return builder.build()


def test_the_written_files_match_the_build(outputs):
    for name, path in builder.OUT.items():
        assert path.read_bytes() == outputs[name].encode("utf-8")


def test_lifecycle_has_the_reviewed_terms_and_withholds_only_the_three_decided_flows(outputs):
    after = Graph().parse(data=outputs["module"], format="turtle")
    before = Graph().parse(data=builder.b57.build()["module"], format="turtle")
    reviewed = Graph().parse(HERE / "reviewed-lifecycle.ttl")
    terms = set(reviewed.subjects(SKOS.definition))
    assert len(terms) == 28
    assert all(set(reviewed.predicate_objects(term)) <= set(after.predicate_objects(term)) for term in terms)
    common_predicates = builder.STREAM_ANNOTATIONS
    otc_note = (builder.DSBP["stream/order-to-cash"], SKOS.note)
    ns = builder.DSBP
    expected_removed = {
        (ns["value-stream-process/performance-tracking-analysis"], ns.feeds,
         ns["value-stream-process/market-intelligence-planning"]),
        (ns["value-stream-process/rack-price-setting"], ns.informs,
         ns["value-stream-process/risk-management-position-monitoring"]),
        (ns["value-stream-process/settlement-post-trade-reconciliation"], ns.loopsTo,
         ns["value-stream-process/market-intelligence-planning"]),
    }
    removed_relationships = {(s, p, o) for s, p, o in before - after
                             if not ((s in terms and p in common_predicates) or (s, p) == otc_note)}
    assert removed_relationships == expected_removed
    assert all(predicate in common_predicates or (None, DCTERMS.source, subject) in reviewed
               for subject, predicate, _ in after - before)


def test_incomplete_citations_and_inserted_business_links_are_rejected(outputs):
    base = Graph().parse(data=builder.b57.build()["module"], format="turtle")
    after = Graph().parse(data=outputs["module"], format="turtle")
    reviewed = Graph().parse(HERE / "reviewed-lifecycle.ttl")
    closure = Graph()
    for name in builder.DEPENDENCIES:
        closure.parse(builder.ROOT / "ontology" / name / f"{name}.ttl")
    missing = Graph() + reviewed
    missing.add((builder.STREAM, DCTERMS.source, builder.DSBP["source/missing"]))
    missing.remove((builder.STREAM, DCTERMS.source, next(reviewed.objects(builder.STREAM, DCTERMS.source))))
    with pytest.raises(ValueError, match="citation"):
        builder.apply_reviewed_annotations(Graph() + base, missing, closure)
    broken = Graph() + reviewed
    broken.add((builder.STREAM, builder.DSBP.loopsTo, Literal("unexpected")))
    with pytest.raises(ValueError, match="Unexpected"):
        builder.apply_reviewed_annotations(Graph() + base, broken, closure)
    assert (builder.STREAM, builder.DSBP.loopsTo, Literal("unexpected")) not in after


def test_lifecycle_preserves_competency_answers_and_conforms(outputs):
    graph = Graph().parse(data=outputs["module"], format="turtle")
    for name in builder.DEPENDENCIES:
        graph.parse(builder.ROOT / "ontology" / name / f"{name}.ttl")
    shapes = Graph().parse(builder.ROOT / "ontology/value-stream/value-stream-shapes.ttl")
    ok, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert ok, report
    regression = builder.ROOT / "regression"
    assert builder.b57.b34.d.competency_questions(
        graph, regression / "queries", regression / "answers", list(builder.b57.b34.QUERIES)
    ) == []
    manifest = json.loads(outputs["manifest"])
    assert set(manifest["requires"]) == set(builder.DEPENDENCIES)
    assert "DSBP-DEC-0158" in manifest["decisions"]


@pytest.mark.parametrize(("change", "message"), [
    ("empty", "Incomplete Lifecycle flow dispositions"),
    ("duplicate", "Unapproved or repeated Lifecycle flow"),
    ("wrong scope", "Unapproved or repeated Lifecycle flow"),
    ("wrong decision", "Invalid Lifecycle flow disposition"),
    ("no source", "Invalid Lifecycle flow evidence"),
    ("empty reason", "Invalid Lifecycle flow evidence"),
    ("wrong predecessor", "Lifecycle flow does not trace to its predecessor"),
    ("absent", "Lifecycle flow absent from the candidate"),
])
def test_invalid_flow_dispositions_leave_the_graph_untouched(change, message):
    import csv

    base = builder.b57.build()
    graph = Graph().parse(data=base["module"], format="turtle")
    baseline = builder.b57.b34.load_baseline()
    term_map = list(csv.DictReader(base["map"].splitlines()))
    rows = list(csv.DictReader((HERE / "flow-dispositions.csv").read_text(encoding="utf-8").splitlines()))
    if change == "empty":
        rows.clear()
    elif change == "duplicate":
        rows.append(dict(rows[0]))
    elif change == "wrong scope":
        rows[0]["subject"] = str(builder.DSBP["value-stream-process/otc-create-distribute-bill"])
    elif change == "wrong decision":
        rows[0]["decision"] = "DSBP-DEC-0149"
    elif change == "no source":
        rows[0]["primary_source"] = ""
    elif change == "empty reason":
        rows[0]["reason"] = " "
    elif change == "wrong predecessor":
        rows[0]["baseline_object"] = rows[0]["baseline_subject"]
    elif change == "absent":
        from rdflib import URIRef
        graph.remove(tuple(URIRef(rows[0][name]) for name in ("subject", "predicate", "object")))
    before = set(graph)
    with pytest.raises(ValueError, match=message):
        builder.withhold_unsupported_flows(graph, baseline, term_map, rows)
    assert set(graph) == before
