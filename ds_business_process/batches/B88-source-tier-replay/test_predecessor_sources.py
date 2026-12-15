"""Check exact source-tier history and keep citation distinct from source disposition."""

from collections import Counter, defaultdict
import csv

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS

from trace_predecessor_sources import (
    BASELINE, OLD_AUTHORITY, PROJECT, REPO, baseline_git, committed_blob, frozen_rows, input_maps,
    predecessor_rows, saved_answer, supplemental_rows, trace, verify_commit,
)


def source_with_local_name(identities, name):
    result, = (iri for iri in identities if iri.rsplit("/", 1)[-1] == name)
    return result


def test_frozen_assignments_trace_to_module_dispositions_and_current_citations():
    rows = predecessor_rows()
    assert Counter(row["tier"] for row in rows) == {"1": 16, "2": 3, "3": 1, "4": 72, "5": 14}
    answer = saved_answer()
    report = list(trace(rows, input_maps(), answer))
    recorded_priorities = defaultdict(set)
    for row in answer:
        recorded_priorities[row["source"]].add((row["tier"], row["rank"]))
    traced_priorities = defaultdict(set)
    by_source = defaultdict(list)
    for source, tier, filename, status, target, citation, new_tier, rank in report:
        by_source[source].append((tier, filename, status, target, citation, new_tier, rank))
        if citation == "cited":
            traced_priorities[target].add((new_tier, rank))
        else:
            assert (new_tier, rank) == ("", "")
    mapped = {record[4] for record in report if record[4]}
    assert dict(traced_priorities) == {
        target: priorities for target, priorities in recorded_priorities.items() if target in mapped
    }
    assert list(by_source) == [row["source"] for row in rows]
    assert len(by_source) == 106

    assert all(record[4] != "no identity mapping" for records in by_source.values() for record in records)
    assert any(
        record[4:7] == ("cited", "", "")
        for record in by_source[source_with_local_name(by_source, "cme-trading-crack-spreads-2024")]
    )
    # B269 (DSBP-DEC-0427) took the vendor page out of System with the product example it supported.
    vendor_rows = by_source[source_with_local_name(by_source, "vendor-lexisnexis-bridger-insight-xg")]
    assert {(record[1], record[2], record[4]) for record in vendor_rows} == {
        ("party-term-map.csv", "excluded", "no citation in replay"),
        ("system-term-map.csv", "excluded", "no citation in replay"),
    }
    assert set(by_source[source_with_local_name(by_source, "w3c-prov-o")]) == {
        ("5", "data-product-term-map.csv", "excluded", "", "no citation in replay", "", ""),
        (
            "5", "source-identity-dispositions.csv", "public citation", "https://www.w3.org/TR/prov-o/",
            "cited", "https://w3id.org/ds-bp/ontology/evidence-tier/standards", "1",
        ),
    }



def test_frozen_rdf_does_not_accept_a_changed_tier():
    rows = predecessor_rows()
    source, tier = rows[0]["source"], rows[0]["tier"]
    table = committed_blob(REPO, BASELINE, f"{OLD_AUTHORITY}/source-tiers.csv").decode("utf-8")
    graph = committed_blob(REPO, BASELINE, f"{OLD_AUTHORITY}/source-tiers.ttl")
    old_row = f"{source},{tier}"
    new_row = f"{source},{2 if tier == '1' else 1}"
    assert table.count(old_row) == 1
    with pytest.raises(ValueError, match="disagrees"):
        frozen_rows(table.replace(old_row, new_row), graph)


def test_supplemental_dispositions_follow_the_exact_source_identity_and_decisions():
    verify_commit(REPO, BASELINE)
    source_path = "business_architecture/ontology/releases/ref-mpc/1.3.0/ref-mpc.ttl"
    frozen = Graph().parse(data=committed_blob(REPO, BASELINE, source_path), format="turtle")
    rows = {row["baseline_iri"]: row for row in supplemental_rows()}
    with (PROJECT / "batches/B22-fact-dispositions/dispositions.csv").open(encoding="utf-8", newline="") as stream:
        dispositions = list(csv.DictReader(stream))
    cited = {row["source"] for row in saved_answer()}
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")

    for key in ("mpc-s01", "mplx-s01"):
        source = URIRef(source_with_local_name(rows, key))
        row = rows.pop(str(source))
        assert row["basis"] == "DSBP-DEC-0053" and row["status"] == "public citation"
        assert [str(value) for value in frozen.objects(source, DCTERMS.bibliographicCitation)] == [row["new_iri"]]
        assert row["new_iri"] in cited
        assert (None, DCTERMS.source, URIRef(row["new_iri"])) in core

    prov = URIRef(source_with_local_name(rows, "w3c-prov-o"))
    row = rows.pop(str(prov))
    data_product_path = "business_architecture/ontology/releases/data-product/1.2.0/data-product.ttl"
    data_product = Graph().parse(data=committed_blob(REPO, BASELINE, data_product_path), format="turtle")
    assert row["basis"] == "DSBP-DEC-0097" and row["status"] == "public citation"
    (title,) = data_product.objects(prov, DCTERMS.title)
    assert str(title).endswith(row["new_iri"])
    assert row["new_iri"] in cited
    assert (None, DCTERMS.source, URIRef(row["new_iri"])) in core

    lei = URIRef(source_with_local_name(rows, "gleif-lei"))
    row = rows.pop(str(lei))
    assert row["basis"] == "DSBP-DEC-0010" and row["status"] == "archived" and not row["new_iri"]
    assert len(set(frozen.subjects(DCTERMS.source, lei))) == 2
    assert str(lei) not in cited
    assert not {str(value) for value in frozen.objects(lei, DCTERMS.bibliographicCitation)} & cited
    with (PROJECT / "migration/ref-mpc-files.csv").open(encoding="utf-8", newline="") as stream:
        assert any(
            row["path"] == source_path and row["disposition"] == "exclude" and "DSBP-DEC-0010" in row["basis"]
            for row in csv.DictReader(stream)
        )

    current_core = Graph().parse(PROJECT / "ontology/core/core.ttl", format="turtle")
    for source, count in (("urn:epm:comment:6115309253", 11), ("urn:epm:comment:6116668059", 6)):
        row = rows.pop(source)
        source_iri = URIRef(source)
        assert not any(current_core.triples((source_iri, None, None)))
        assert not any(current_core.triples((None, None, source_iri)))
        facts = [fact for fact in dispositions if source in fact["sources"].split()]
        assert row["basis"] == "DSBP-DEC-0093" and row["status"] == "archived" and not row["new_iri"]
        assert source not in cited
        assert len(facts) == count
        assert all(fact["kind"] == "sequence" and fact["disposition"] == "dropped" for fact in facts)
    assert not rows


@pytest.mark.parametrize(("payload", "message"), [
    ("wrong,tier,rank\nhttps://example.org/source,,\n", "Unexpected columns"),
    ("source,tier,rank\nhttps://example.org/source,\n", "Wrong row width"),
    ("source,tier,rank\n,,\n", "Empty or repeated key"),
    ("source,tier,rank\n", "No rows"),
])
def test_invalid_saved_answers_are_rejected(tmp_path, payload, message):
    answer = tmp_path / "answer.csv"
    answer.write_text(payload, encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        saved_answer(answer)


def test_duplicate_supplemental_identity_is_rejected(tmp_path):
    mapping = tmp_path / "mapping.csv"
    mapping.write_text(
        "baseline_iri,new_iri,status,basis\n"
        "https://example.org/old,,archived,decision\n"
        "https://example.org/old,https://example.org/new,public citation,decision\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="repeated key"):
        supplemental_rows(mapping)


def test_empty_mapping_cannot_become_a_citation():
    report = list(trace(
        [{"source": "https://example.org/old", "tier": "4"}],
        [("example.csv", [{"baseline_iri": "https://example.org/old", "status": "archived", "new_iri": ""}])],
        [{"source": "", "tier": "https://example.org/tier", "rank": "4"}],
    ))
    assert report == [("https://example.org/old", "4", "example.csv", "archived", "", "no citation in replay", "", "")]


def test_frozen_package_citations_to_archived_sources_are_scoped_to_core_and_company_reference():
    verify_commit(REPO, BASELINE)
    identities = (row["baseline_iri"] for row in supplemental_rows())
    sources = tuple(map(URIRef, (
        source_with_local_name(identities, "gleif-lei"),
        "urn:epm:comment:6115309253",
        "urn:epm:comment:6116668059",
    )))
    paths = baseline_git(
        REPO, "grep", "-l", "-E", "gleif-lei|6115309253|6116668059", BASELINE,
        "--", "business_architecture/ontology/releases/*.ttl",
    ).decode("utf-8").splitlines()
    citations = {}
    for match in paths:
        _, path = match.split(":", 1)
        graph = Graph().parse(data=committed_blob(REPO, BASELINE, path), format="turtle")
        counts = tuple(len(set(graph.subjects(DCTERMS.source, source))) for source in sources)
        if any(counts):
            citations[path.removeprefix("business_architecture/ontology/releases/")] = counts
    assert citations == {
        "core/2.4.0/core.ttl": (0, 11, 6),
        "previous/core/2.3.0/core.ttl": (0, 11, 6),
        "ref-mpc/1.3.0/ref-mpc.ttl": (2, 0, 0),
        "previous/ref-mpc/1.2.0/ref-mpc.ttl": (2, 0, 0),
    }
