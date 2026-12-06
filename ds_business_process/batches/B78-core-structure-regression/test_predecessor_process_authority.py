"""Replay the predecessor integrity tests and resolve its process nodes into the migration map."""

from collections import Counter, defaultdict
import csv
from io import BytesIO
import json
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Namespace, URIRef
from rdflib.namespace import RDF, SKOS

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


def located_nodes(rows, parent=""):
    for index, row in enumerate(rows):
        pointer = f"{parent}/{index}"
        yield pointer, row
        yield from located_nodes(row.get("children", ()), f"{pointer}/children")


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


@pytest.fixture(scope="module")
def predecessor_processes():
    frozen_core = Path("business_architecture/ontology/releases/core/2.4.0/core.ttl")
    graph = Graph().parse(BytesIO(predecessor(frozen_core)), format="turtle")
    old_map = json.loads(predecessor(OLD_AUTHORITY / TREE))
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    dispositions = {row["baseline_iri"]: row for row in rows}
    assert len(dispositions) == len(rows)
    notations = defaultdict(set)
    labels = defaultdict(set)
    for iri in dispositions:
        for value in graph.objects(URIRef(iri), SKOS.notation):
            notations[str(value)].add(iri)
        for value in graph.objects(URIRef(iri), SKOS.prefLabel):
            labels[str(value)].add(iri)
    reconciled = []
    used = set()
    for pointer, row in located_nodes(old_map):
        found = notations[row["id"]] if "id" in row else labels[row["name"]]
        assert len(found) == 1, pointer
        iri, = found
        assert iri not in used
        used.add(iri)
        reconciled.append((pointer, row, dispositions[iri]))
    assert used == dispositions.keys() and len(used) == 707
    return reconciled


def test_every_predecessor_map_node_and_gap_target_has_one_core_disposition(predecessor_processes):
    active = {
        row["iri"] for _, row in located_nodes(json.loads((PROJECT / "process-authority" / TREE).read_bytes()))
    }
    for _, _, row in predecessor_processes:
        if row["status"] == "excluded":
            assert not row["new_iri"], row
        elif row["status"] == "deprecated":
            assert row["new_iri"] and row["new_iri"] not in active, row
        else:
            assert row["status"] in {"retained", "relabeled", "modified"}, row
            assert row["new_iri"] in active, row

    by_id = {record["id"]: disposition for _, record, disposition in predecessor_processes if "id" in record}
    assert len(by_id) == 697

    for filename in STREAMS:
        stream = json.loads(predecessor(OLD_AUTHORITY / filename))
        for entry in stream["gapAnalysis"]:
            for old_id in entry["closestProcessIds"]:
                assert by_id[old_id]["status"] in {
                    "retained", "relabeled", "modified", "deprecated", "excluded",
                }


def test_each_predecessor_system_field_has_one_disposition(predecessor_processes):
    fields = {"systems", "salesforce"}
    expected = {
        f"{pointer}/{field}": (record[field], disposition)
        for pointer, record, disposition in predecessor_processes for field in fields & record.keys()
    }
    with (PROJECT / "migration/process-authority-system-fields.csv").open(newline="", encoding="utf-8") as stream:
        ledger = list(csv.DictReader(stream))
    indexed = {row["pointer"]: row for row in ledger}
    assert len(indexed) == len(ledger) == 185
    assert indexed.keys() == expected.keys()

    dsbp = Namespace("https://w3id.org/ds-bp/ontology/")
    graph = Graph().parse(PROJECT / "ontology/system/system.ttl")
    supported = []
    for pointer, (values, disposition) in expected.items():
        row = indexed[pointer]
        assert row["baseline_process"] == disposition["baseline_iri"]
        assert row["reference_process"] == disposition["new_iri"]
        assert row["value_count"] == str(len(values))
        assert row["basis"] == "DSBP-DEC-0105"
        if row["status"] == "reference-capability":
            supported.append(row["capability"])
            assert pointer.endswith("/systems")
            assert values == ["Bridger Insight"]
            capability = URIRef(row["capability"])
            assert (capability, RDF.type, dsbp.SystemCapability) in graph
            assert (capability, dsbp.capabilityUsedIn, URIRef(row["reference_process"])) in graph
            example = URIRef("https://lexisnexisrisk.com/en-us/business-services/products/bridger-insight-xg")
            assert (capability, SKOS.example, example) in graph
        else:
            assert row["status"] == "predecessor-only"
            assert not row["capability"]
    assert supported == [str(dsbp["system-capability/sanctions-screening"])]


@pytest.fixture(scope="module")
def moved_planning_rows():
    with (BATCH.parent / "B8-planning-cycle/map-rows.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row["baseline_iri"]: row for row in rows}
    assert len(rows) == len(indexed) == 153
    return indexed


def test_predecessor_raci_assignments_belong_to_the_moved_company_scope(predecessor_processes, moved_planning_rows):
    observed = set()
    counts = Counter()
    for pointer, record, disposition in predecessor_processes:
        if "raci" not in record:
            continue
        iri = disposition["baseline_iri"]
        assert disposition == moved_planning_rows[iri], pointer
        assert disposition["status"] == "excluded" and not disposition["new_iri"], pointer
        roles = record["raci"]
        assert set(roles) == {"responsible", "accountable", "consulted", "informed"}, pointer
        for level, assignments in roles.items():
            assert isinstance(assignments, list), pointer
            counts[level] += len(assignments)
        observed.add(iri)
    assert observed == moved_planning_rows.keys() and len(observed) == 153
    assert counts == {"responsible": 157, "accountable": 156, "consulted": 377, "informed": 223}


def test_predecessor_local_instructions_belong_to_the_moved_company_scope(predecessor_processes, moved_planning_rows):
    counts = Counter()
    for pointer, record, disposition in predecessor_processes:
        for field in ("jobAidNeeded", "regionalNuance"):
            if field not in record:
                continue
            iri = disposition["baseline_iri"]
            assert disposition == moved_planning_rows[iri], f"{pointer}/{field}"
            assert disposition["status"] == "excluded" and not disposition["new_iri"], f"{pointer}/{field}"
            value = record[field]
            if field == "jobAidNeeded":
                assert value is True or isinstance(value, str) and value.strip(), f"{pointer}/{field}"
            else:
                assert isinstance(value, str) and value.strip(), f"{pointer}/{field}"
            counts[field, type(value)] += 1
    assert counts == {("jobAidNeeded", bool): 38, ("jobAidNeeded", str): 2, ("regionalNuance", str): 20}


def test_archived_classification_flags_trace_to_current_core_scope(predecessor_processes):
    fields = {"financeFunction", "renewablesSpecific"}
    expected = {
        f"{pointer}/{field}": (record[field], disposition)
        for pointer, record, disposition in predecessor_processes for field in fields & record.keys()
    }
    with (PROJECT / "migration/process-authority-classifications.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    ledger = {row["pointer"]: row for row in rows}
    assert len(ledger) == len(rows) == 18
    assert ledger.keys() == expected.keys()

    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    processes = Namespace("https://w3id.org/ds-bp/ontology/process/")
    for pointer, (value, disposition) in expected.items():
        row = ledger[pointer]
        assert value is True and row["baseline_process"] == disposition["baseline_iri"], pointer
        term = URIRef(row["reference_process"])
        assert (term, RDF.type, SKOS.Concept) in graph, pointer
        if pointer.endswith("/financeFunction"):
            assert row["disposition"] == "hierarchy"
            assert str(term) == disposition["new_iri"]
            assert URIRef(row["core_evidence"]) == processes["DSBP-P-000632"]
            assert (term, SKOS.broader, processes["DSBP-P-000632"]) in graph
        else:
            if row["disposition"] == "merged-scope":
                assert disposition["status"] == "excluded" and not disposition["new_iri"]
                assert term == processes["DSBP-P-000307"]
                assert "DSBP-DEC-0114" in disposition["note"] and "DSBP-P-000307" in disposition["note"]
            else:
                assert row["disposition"] in {"scope", "broader-scope"}
                assert str(term) == disposition["new_iri"]
            assert row["core_evidence"].strip(), pointer
            evidence = [str(text).casefold() for predicate in (SKOS.definition, SKOS.scopeNote)
                        for text in graph.objects(term, predicate)]
            assert any(row["core_evidence"].casefold() in text for text in evidence), pointer


def test_archived_variants_resolve_to_their_current_process_context(predecessor_processes):
    expected = {
        f"{pointer}/variants": (record["variants"], disposition)
        for pointer, record, disposition in predecessor_processes if "variants" in record
    }
    with (PROJECT / "migration/process-authority-variants.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    ledger = {row["pointer"]: row for row in rows}
    assert len(ledger) == len(rows) == 47
    assert ledger.keys() == expected.keys()

    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    counts = Counter()
    for pointer, (values, disposition) in expected.items():
        row = ledger[pointer]
        assert row["baseline_process"] == disposition["baseline_iri"], pointer
        assert row["predecessor_values"].split("; ") == values, pointer
        term = URIRef(row["reference_process"])
        assert (term, RDF.type, SKOS.Concept) in graph, pointer
        text = [str(value).casefold() for predicate in (SKOS.prefLabel, SKOS.definition, SKOS.scopeNote)
                for value in graph.objects(term, predicate)]
        assert row["core_evidence"].strip(), pointer
        assert any(row["core_evidence"].casefold() in section for section in text), pointer
        status = row["disposition"]
        counts[status] += 1
        if status == "merged-scope":
            assert disposition["status"] == "excluded" and not disposition["new_iri"]
            assert row["basis"] in {"DSBP-DEC-0114", "DSBP-DEC-0117"}
            assert row["basis"] in disposition["note"] and str(term).rsplit("/", 1)[1] in disposition["note"]
        else:
            assert str(term) == disposition["new_iri"], pointer
            if status == "contract-context":
                assert str(term).endswith("/DSBP-P-000350"), pointer
    assert counts == {"scope": 40, "merged-scope": 6, "contract-context": 1}
