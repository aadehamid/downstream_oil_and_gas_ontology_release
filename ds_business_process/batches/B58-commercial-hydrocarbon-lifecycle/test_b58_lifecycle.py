"""Check the applied Lifecycle evidence, historical scope, and competency answers."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest
from pyshacl import validate
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b58_lifecycle", HERE / "build_candidate.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)


@pytest.fixture(scope="module")
def outputs():
    return builder.build()


# The structural review updates the working module and its trace. Keep the historical replay pinned.
B58_STRUCTURAL_REVIEW_INPUT_HASHES = {
    "flows": "fa7de5b94217b7e7ecef0421e7a3c56fd20f14041c304a1560eba5ccbddd9a45",
    "module": "50fe0a52c154dcbd75f16f8566b66db05dfc4543194b594b89f0d8dd9606c874",
    "manifest": "16a584f1268ffb7b263106b3849380960e14eac052d14ad488ada828de8ed939",
    "map": "cada5c5314dd830237abf190484db85c0efc8e9674841d9916d85e4e5d1efb8c",
    "approved": "ffcbf3ecda88479c454ea48bbf0407d11053521fff59740550e782cb2780f9f1",
}


def test_the_written_files_match_the_build(outputs):
    for name, path in builder.OUT.items():
        rebuilt = outputs[name].encode("utf-8")
        if name in B58_STRUCTURAL_REVIEW_INPUT_HASHES:
            assert hashlib.sha256(rebuilt).hexdigest() == B58_STRUCTURAL_REVIEW_INPUT_HASHES[name], name
        else:
            assert path.read_bytes() == rebuilt, name


def test_lifecycle_has_the_reviewed_terms_and_withholds_only_the_three_decided_flows(outputs):
    after = Graph().parse(data=outputs["module"], format="turtle")
    before = Graph().parse(data=builder.b57.build()["module"], format="turtle")
    reviewed = Graph().parse(HERE / "reviewed-lifecycle.ttl")
    terms = set(reviewed.subjects(SKOS.definition))
    assert len(terms) == 28
    with (HERE / "scope-amendments.csv").open(encoding="utf-8", newline="") as file:
        amendments = {URIRef(row["term"]): Literal(row["scope"], lang="en") for row in csv.DictReader(file)}
    approved = set(reviewed)
    for term, scope in amendments.items():
        approved = {(s, p, o) for s, p, o in approved if (s, p) != (term, SKOS.scopeNote)}
        approved.add((term, SKOS.scopeNote, scope))
    stage_source = (
        builder.DSBP["stage/execution-operations"], DCTERMS.source,
        URIRef("https://www.ecfr.gov/current/title-40/section-1090.1310"),
    )
    approved.add(stage_source)
    otc_note = (builder.DSBP["stream/order-to-cash"], SKOS.note)
    note = Literal(
        "Evidence class I (interpretation). The grouping of work into stages and the stages' sorting order are the "
        "model's arrangement, not a sequence every sale follows. Public evidence for the linked processes varies. "
        "The Order to Cash review is complete across DSBP-DEC-0137 through DSBP-DEC-0143, as amended by "
        "DSBP-DEC-0144. The Commercial Hydrocarbon Lifecycle definition review is recorded in DSBP-DEC-0146 to "
        "DSBP-DEC-0149. Its flow dispositions are recorded in DSBP-DEC-0158. The inherited stage structure "
        "follows DSBP-DEC-0109 and decision pack 2, MV-S-4 and MV-S-6.",
        lang="en",
    )
    approved.add((*otc_note, note))
    for predicate, definition in builder.PRODUCT_LINKS.items():
        approved.add((predicate, SKOS.definition, definition))
        approved.add((predicate, DCTERMS.source, builder.PRODUCT_SOURCE))
    approved.add((builder.DSBP.measure, RDFS.range, builder.DSBP.MeasureDefinition))
    assert approved <= set(after)
    assert set(after - before) <= approved
    for predicate in (SKOS.definition, SKOS.scopeNote):
        assert set(before.objects(builder.RETAIL, predicate)) == set(after.objects(builder.RETAIL, predicate))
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
                             if not ((s in terms and p in builder.STREAM_ANNOTATIONS)
                                     or (s, p) == otc_note or (s in amendments and p == SKOS.scopeNote))}
    expected_removed.update(
        (s, p, o) for s, p, o in before
        if s in builder.PRODUCT_LINKS and p in {SKOS.definition, RDFS.domain, RDFS.range}
    )
    assert removed_relationships == expected_removed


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
    graph.parse(builder.ROOT / "ontology/core/core.ttl")
    shapes = Graph().parse(builder.ROOT / "ontology/value-stream/value-stream-shapes.ttl")
    ok, _, report = validate(graph, shacl_graph=shapes, inference="none")
    assert ok, report
    regression = builder.ROOT / "regression"
    assert builder.b57.b34.d.competency_questions(
        graph, regression / "queries", regression / "answers", list(builder.b57.b34.QUERIES)
    ) == []
    manifest = json.loads(outputs["manifest"])
    assert set(manifest["requires"]) == set(builder.DEPENDENCIES)
    assert {"DSBP-DEC-0158", "DSBP-DEC-0159", "DSBP-DEC-0160"} <= set(manifest["decisions"])
    assert manifest["files"]["value-stream.ttl"] == hashlib.sha256(outputs["module"].encode()).hexdigest()
    assert manifest["triples"] == len(Graph().parse(data=outputs["module"], format="turtle"))
    assert all(manifest["requires"][name]["purpose"] == "public source records" for name in ("kpi", "party"))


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
        graph.remove(tuple(URIRef(rows[0][name]) for name in ("subject", "predicate", "object")))
    before = set(graph)
    with pytest.raises(ValueError, match=message):
        builder.withhold_unsupported_flows(graph, baseline, term_map, rows)
    assert set(graph) == before



def test_source_passages_and_records_cover_the_reviewed_citations(outputs):
    reviewed = Graph().parse(HERE / "reviewed-lifecycle.ttl")
    cites = {str(url) for url in reviewed.objects(None, DCTERMS.source)}
    with (HERE / "source-passages.csv").open(encoding="utf-8", newline="") as file:
        passages = list(csv.DictReader(file))
    assert {row["url"] for row in passages} == cites
    assert all(row["locator"].strip() and row["quote"].strip() and row["supported_use_and_limit"].strip()
               for row in passages)
    assert len({row["passage"] for row in passages}) == len(passages)
    with (HERE / "sources.csv").open(encoding="utf-8", newline="") as file:
        owned = {row["url"]: row for row in csv.DictReader(file)}
    assert set(owned) == {str(node) for node in reviewed.subjects(RDF.type, DCTERMS.BibliographicResource)}
    approved = set(outputs["approved"].splitlines())
    for url, row in owned.items():
        assert url in approved
        assert str(reviewed.value(URIRef(url), DCTERMS.title)) == row["title"]
        assert str(reviewed.value(URIRef(url), DCTERMS.publisher)) == row["publisher"]
        assert str(reviewed.value(URIRef(url), DCTERMS.hasVersion)) == row["version"]
        assert str(reviewed.value(URIRef(url), builder.DSBP.accessDate)) == row["access_date"]


def test_term_map_carries_each_current_review_decision(outputs):
    mapped = {URIRef(row["new_iri"]): row for row in csv.DictReader(outputs["map"].splitlines()) if row["new_iri"]}
    for decision, names in builder.DEFINITION_REVIEWS.items():
        for name in names:
            row = mapped[builder.DSBP[name]]
            assert row["status"] == "modified"
            assert decision in row["note"]
            assert "label and definition kept as 1.2 has them" not in row["note"]
    assert "B34 definition and scope retained" in mapped[builder.RETAIL]["note"]
    assert "editorial note" in mapped[builder.OTC]["note"]
