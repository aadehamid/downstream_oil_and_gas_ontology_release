"""Replay the predecessor integrity tests and resolve its process nodes into the migration map."""

from collections import defaultdict
import csv
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import SKOS

BATCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BATCH.parent / "B66-release-file-map"))
try:
    from build_files_map import BASELINE, PROJECT, REPO, committed_blob
finally:
    sys.path.pop(0)

OLD_AUTHORITY = Path("business_architecture/business_process")
OLD_SCHEMA = OLD_AUTHORITY.parent / "schema"
OLD_TEST = OLD_AUTHORITY / "test_business_process.py"
TREE = "downstream_process_map.json"
STREAMS = ("value_stream_commercial_lifecycle.json", "value_stream_order_to_cash.json")


def predecessor(path):
    return committed_blob(REPO, BASELINE, str(path.as_posix()))


def nodes(rows):
    for row in rows:
        yield row
        yield from nodes(row.get("children", ()))


@pytest.mark.parametrize("broken", [False, True])
def test_predecessor_integrity_suite_replays_at_the_frozen_commit(tmp_path, broken):
    files = (
        OLD_TEST,
        *(OLD_AUTHORITY / name for name in (TREE, "office_lanes.json", "data_product_portfolio.json", *STREAMS)),
        *(OLD_SCHEMA / name for name in ("data_product_portfolio.schema.json", "value_stream.schema.json")),
    )
    for path in files:
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(predecessor(path))
    if broken:
        target = tmp_path / OLD_AUTHORITY / TREE
        doc = json.loads(target.read_bytes())
        doc[0]["children"][0]["id"] = doc[0]["children"][1]["id"]
        target.write_text(json.dumps(doc), encoding="utf-8")
    result = subprocess.run([sys.executable, "-B", str(tmp_path / OLD_TEST)],
                            capture_output=True, text=True, cwd=tmp_path)
    assert "Ran 10 tests " in result.stderr
    if broken:
        assert result.returncode == 1
        assert "FAIL: test_process_map_node_ids_are_unique" in result.stderr
    else:
        assert result.returncode == 0, result.stderr
        assert result.stderr.strip().endswith("OK")


def test_every_predecessor_map_node_and_gap_target_has_one_core_disposition():
    frozen_core = Path("business_architecture/ontology/releases/core/2.4.0/core.ttl")
    graph = Graph().parse(BytesIO(predecessor(frozen_core)), format="turtle")
    old_map = json.loads(predecessor(OLD_AUTHORITY / TREE))
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    dispositions = {row["baseline_iri"]: row for row in rows}
    assert len(dispositions) == len(rows)
    active = {
        row["iri"] for row in nodes(json.loads((PROJECT / "process-authority" / TREE).read_bytes()))
    }
    for row in rows:
        if row["status"] == "excluded":
            assert not row["new_iri"], row
        elif row["status"] == "deprecated":
            assert row["new_iri"] and row["new_iri"] not in active, row
        else:
            assert row["status"] in {"retained", "relabeled", "modified"}, row
            assert row["new_iri"] in active, row

    notations = defaultdict(set)
    labels = defaultdict(set)
    for iri in dispositions:
        for value in graph.objects(URIRef(iri), SKOS.notation):
            notations[str(value)].add(iri)
        for value in graph.objects(URIRef(iri), SKOS.prefLabel):
            labels[str(value)].add(iri)
    used = set()
    by_id = {}
    for row in nodes(old_map):
        if "id" in row:
            found = notations[row["id"]]
        else:
            found = labels[row["name"]]
        assert len(found) == 1, row["name"]
        iri, = found
        assert iri not in used
        used.add(iri)
        if "id" in row:
            by_id[row["id"]] = iri
    assert len(by_id) == 697
    assert len(used) == len(dispositions) == 707

    for filename in STREAMS:
        stream = json.loads(predecessor(OLD_AUTHORITY / filename))
        for entry in stream["gapAnalysis"]:
            for old_id in entry["closestProcessIds"]:
                assert dispositions[by_id[old_id]]["status"] in {
                    "retained", "relabeled", "modified", "deprecated", "excluded",
                }
