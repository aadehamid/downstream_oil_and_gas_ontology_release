"""Verify the frozen generated Market Data graph and its publication."""

import csv
from hashlib import sha256
import json
from pathlib import Path
import runpy

import pytest
from rdflib import BNode, Graph, Literal, Namespace, URIRef
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import (
    module_moved, module_terms, read_manifest_list, read_map, source_records,
)

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
OLD = Namespace("https://w3id.org/mpc/ontology/modules/market-data/")
WORKING = "business_architecture/ontology/market-data/market-data.ttl"
PUBLISHED = "business_architecture/ontology/releases/market-data/1.1.0/market-data.ttl"
TARGET = "ds_business_process/ontology/market-data/market-data.ttl"
PUBLISHED_TARGET = "releases/market-data/market-data.ttl"
BUILD = runpy.run_path(str(HERE.parent / "B66-release-file-map/build_files_map.py"))
SOURCE_IDENTITY = runpy.run_path(str(HERE.parent / "B33-market-data-module/test_recipe_replay.py"))["assert_source_identity"]
VOCABULARY = runpy.run_path(str(HERE.parent / "B116-market-data-vocabulary-trace/test_vocabulary_trace.py"))


def verify_frozen_files(earlier, published, manifest, readme, pins, commit):
    assert f"`{commit}`" in readme, "The evidence must name the pinned predecessor."
    assert sha256(manifest).hexdigest() == pins["market-data/1.1.0/manifest.json"], "Frozen manifest receipt differs."
    assert sha256(published).hexdigest() == json.loads(manifest)["files"]["market-data.ttl"], "Published digest differs."
    header = earlier.splitlines()[:3]
    assert len(header) == 3 and b"Built by build_market_data.py from regions.csv" in header[1] and (
        b"Do not edit by hand." in header[2]
    ), "Expected the predecessor's generated-file header."
    for path, contents in ((WORKING, earlier), (PUBLISHED, published)):
        assert f"| `{path}` | `{sha256(contents).hexdigest()}` |" in readme, "Recorded artifact digest differs."


def verify_file_ledger(migration):
    rows = BUILD["collect"](sorted(migration.glob("*-files.csv")))
    generated = [row for row in rows if row["path"] == WORKING]
    assert len(generated) == 1, "Expected one generated artifact disposition."
    earlier, = generated
    assert (earlier["disposition"], earlier["kind"], earlier["target_path"]) == (
        "superseded", "excluded", PUBLISHED_TARGET,
    ), "Expected a proposed supersession with an indexed successor."
    assert "DSBP-DEC-0272" in earlier["basis"]
    assert BUILD["package_alias"](earlier) == PUBLISHED_TARGET
    published = [row for row in rows if row["path"] == PUBLISHED]
    assert len(published) == 1, "Expected one published artifact disposition."
    row, = published
    assert (row["disposition"], row["kind"], row["target_path"]) == (
        "migrate-generalized", "rebuilt", PUBLISHED_TARGET,
    ), "Expected the separate rebuilt package target."
    assert BUILD["package_alias"](row) == PUBLISHED_TARGET
    return earlier, row


@pytest.fixture(scope="module")
def frozen_files():
    repo, commit = BUILD["REPO"], BUILD["BASELINE"]
    BUILD["verify_commit"](repo, commit)
    earlier, published, manifest = [
        BUILD["committed_blob"](repo, commit, path)
        for path in (WORKING, PUBLISHED, PUBLISHED.replace("market-data.ttl", "manifest.json"))
    ]
    pins = read_manifest_list(PROJECT / "registers/baseline-manifests.csv")
    return earlier, published, manifest, (HERE / "README.md").read_text(encoding="utf-8"), pins, commit


@pytest.fixture(scope="module")
def evidence(frozen_files):
    verify_frozen_files(*frozen_files)
    earlier, published, *_ = frozen_files
    rows = read_map(PROJECT / "migration/market-data-term-map.csv")
    rows += read_map(PROJECT / "migration/market-data-source-map.csv")
    graphs = [Graph().parse(data=contents, format="turtle") for contents in (earlier, published)]
    roster = BUILD["committed_blob"](BUILD["REPO"], BUILD["BASELINE"],
                                    "business_architecture/ontology/market-data/sources.csv")
    return graphs, rows, Graph().parse(BUILD["REPO"] / TARGET), list(csv.DictReader(roster.decode().splitlines()))


def verify_graphs(earlier, published, candidate, rows, roster):
    assert (len(earlier), len(published)) == (1231, 1403)
    assert not any(isinstance(part, BNode) for graph in (earlier, published) for triple in graph for part in triple), (
        "Both frozen Market Data graphs must be free of blank nodes."
    )
    assert all(triple in published for triple in earlier), "Working graph has a triple outside the frozen publication."

    earlier_keys = {str(term) for term in (module_terms(earlier, OLD) | source_records(earlier))}
    published_keys = {str(term) for term in (module_terms(published, OLD) | source_records(published))}
    assert (len(earlier_keys), len(published_keys)) == (127, 157)
    earlier_rows = [row for row in rows if row["baseline_iri"] in earlier_keys]
    for graph, mapped in ((earlier, earlier_rows), (published, rows)):
        findings = module_moved(graph, mapped, candidate, [], OLD)
        assert not findings, "\n".join(findings)
    public_sources = {str(iri) for iri in source_records(published)}
    try:
        SOURCE_IDENTITY([row for row in rows if row["baseline_iri"] in public_sources], roster)
    except AssertionError as error:
        raise AssertionError("Source identities differ from the frozen roster.") from error
    vocabulary_iris = {str(OLD[name]) for name in
                       VOCABULARY["DEPLOYMENT_TERMS"] | VOCABULARY["KINDS"] | VOCABULARY["SCHEMES"]}
    VOCABULARY["assert_vocabulary_matches_frozen"](
        published, candidate, [row for row in rows if row["baseline_iri"] in vocabulary_iris],
    )


def test_frozen_generated_graph_is_contained_in_the_publication(evidence):
    graphs, rows, candidate, roster = evidence
    verify_graphs(*graphs, candidate, rows, roster)


def test_frozen_artifact_dispositions(tmp_path):
    generated, published = verify_file_ledger(PROJECT / "migration")
    relative = "releases/market-data/1.0.0/market-data.ttl"
    artifact = tmp_path / relative
    artifact.parent.mkdir(parents=True)
    artifact.write_bytes((BUILD["REPO"] / TARGET).read_bytes())
    resolved, missing, findings = BUILD["audit"](
        [generated, published], {WORKING, PUBLISHED}, BUILD["REPO"], tmp_path, {PUBLISHED_TARGET: relative},
        text_scan=BUILD["migrated_text_scan"](),
    )
    assert not missing
    assert not findings
    assert [row["target_path"] for row in resolved] == [relative, relative]
    assert all(resolved[0][column] == "" for column in BUILD["COLUMNS"][-4:])
    assert all(resolved[1][column] == 0 for column in BUILD["COLUMNS"][-4:])
    assert BUILD["excluded_rows"](resolved) == [resolved[0]]
    assert len(BUILD["audit"]([generated, published], {WORKING, PUBLISHED}, BUILD["REPO"], tmp_path, {})[2]) == 2


@pytest.mark.parametrize(("status", "kind", "target"), [
    ("migrate-generalized", "generalized", TARGET),
    ("migrate-as-is", "as-is", "archive/market-data.ttl"),
    ("exclude", "excluded", ""),
    ("superseded", "excluded", "releases/kpi/kpi.ttl"),
])
def test_rejects_wrong_generated_file_disposition(tmp_path, status, kind, target):
    generated, published = verify_file_ledger(PROJECT / "migration")
    changed = dict(generated, disposition=status, kind=kind, target_path=target)
    BUILD["write_map"](tmp_path / "market-data-files.csv", [changed, published])
    with pytest.raises(AssertionError, match="supersession with an indexed successor"):
        verify_file_ledger(tmp_path)


def test_rejects_duplicate_generated_file_disposition(tmp_path):
    generated, published = verify_file_ledger(PROJECT / "migration")
    BUILD["write_map"](tmp_path / "market-data-files.csv", [generated, published])
    BUILD["write_map"](tmp_path / "second-files.csv", [generated])
    with pytest.raises(AssertionError, match="one generated artifact disposition"):
        verify_file_ledger(tmp_path)


@pytest.mark.parametrize("corruption", ["missing", "duplicate", "working target", "wrong kind"])
def test_rejects_loss_of_the_published_mapping(tmp_path, corruption):
    generated, published = verify_file_ledger(PROJECT / "migration")
    BUILD["write_map"](tmp_path / "market-data-files.csv", [generated] if corruption == "missing" else [generated, published])
    if corruption == "duplicate":
        BUILD["write_map"](tmp_path / "duplicate-files.csv", [published])
    if corruption in {"working target", "wrong kind"}:
        changes = {"target_path": TARGET} if corruption == "working target" else {"kind": "generalized"}
        BUILD["write_map"](tmp_path / "market-data-files.csv", [generated, dict(published, **changes)])
    with pytest.raises(AssertionError, match="published artifact disposition|separate rebuilt package target"):
        verify_file_ledger(tmp_path)


@pytest.mark.parametrize(("defect", "message"), [
    ("header", "generated-file header"),
    ("published file", "Published digest differs"),
    ("manifest", "manifest receipt differs"),
    ("readme digest", "artifact digest differs"),
    ("readme commit", "pinned predecessor"),
])
def test_rejects_changed_artifact_evidence(frozen_files, defect, message):
    earlier, published, manifest, readme, pins, commit = frozen_files
    if defect == "header":
        earlier = earlier.replace(b"Do not edit by hand.", b"Edit directly.")
    elif defect == "published file":
        published += b"\n"
    elif defect == "manifest":
        manifest += b"\n"
    elif defect == "readme digest":
        readme = readme.replace(sha256(earlier).hexdigest(), "0" * 64)
    else:
        readme = readme.replace(commit, "0" * 40)
    with pytest.raises(AssertionError, match=message):
        verify_frozen_files(earlier, published, manifest, readme, pins, commit)


def test_check_rejects_noncontained_rdf_at_equal_counts(evidence):
    (original, published), rows, candidate, roster = evidence
    earlier = Graph() + original
    earlier.remove(next(iter(earlier)))
    earlier.add((URIRef("https://example.org/invalid"), SKOS.definition, Literal("Unexpected assertion")))
    with pytest.raises(AssertionError, match="outside the frozen publication"):
        verify_graphs(earlier, published, candidate, rows, roster)


@pytest.mark.parametrize("broken_index", [0, 1])
def test_check_rejects_blank_nodes_in_either_frozen_graph(evidence, broken_index):
    original, rows, candidate, roster = evidence
    graphs = list(original)
    broken = Graph() + graphs[broken_index]
    subject, predicate, value = next(iter(broken))
    broken.remove((subject, predicate, value))
    broken.add((BNode(), predicate, value))
    graphs[broken_index] = broken
    with pytest.raises(AssertionError, match="free of blank nodes"):
        verify_graphs(*graphs, candidate, rows, roster)


def test_check_rejects_a_missing_term_when_row_count_matches(evidence):
    (earlier, published), rows, candidate, roster = evidence
    keys = {str(term) for term in module_terms(earlier, OLD)}
    index = next(i for i, row in enumerate(rows) if row["baseline_iri"] in keys)
    replacement = next(row for i, row in enumerate(rows) if i != index and row["baseline_iri"] in keys)
    broken = [*rows[:index], replacement, *rows[index + 1:]]
    with pytest.raises(AssertionError, match="exactly one"):
        verify_graphs(earlier, published, candidate, broken, roster)


@pytest.mark.parametrize("corruption", ["swap sources", "unrelated source", "exclude public", "retain private",
                                      "downgrade retained term", "drop published-only term"])
def test_check_rejects_a_corrupted_disposition(evidence, corruption):
    (earlier, published), rows, candidate, roster = evidence
    broken = [dict(row) for row in rows]
    sources = {str(iri) for iri in source_records(published)}
    public = [row for row in broken if row["baseline_iri"] in sources and row["status"] == "retained"]
    other = "https://www.eia.gov/dnav/pet/TblDefs/pet_pri_spt_tbldef2.asp"
    message = "Source identities differ"
    if corruption == "swap sources":
        public[0]["new_iri"], public[1]["new_iri"] = public[1]["new_iri"], public[0]["new_iri"]
    elif corruption == "unrelated source":
        public[0]["new_iri"] = other
    elif corruption == "exclude public":
        public[0].update(status="excluded", new_iri="")
    elif corruption == "retain private":
        private = next(row for row in broken if row["baseline_iri"] in sources and row["status"] == "excluded")
        private.update(status="retained", new_iri=other)
    elif corruption == "downgrade retained term":
        term = next(row for row in broken if row["baseline_iri"] == str(OLD["benchmark-kind/crude-marker"]))
        term["status"] = "modified"
        message = "Benchmark kinds retain their status"
    else:
        extra = {str(iri) for iri in module_terms(published, OLD) - module_terms(earlier, OLD)}
        broken.remove(next(row for row in broken if row["baseline_iri"] in extra))
        message = "exactly one"
    with pytest.raises(AssertionError, match=message):
        verify_graphs(earlier, published, candidate, broken, roster)
