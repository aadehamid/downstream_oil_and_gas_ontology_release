"""Replay the predecessor integrity tests and resolve its process nodes into the migration map."""

from collections import Counter, defaultdict
import csv
from io import BytesIO
import json
import runpy
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

BATCH = Path(__file__).resolve().parent
sys.path.insert(0, str(BATCH.parent / "B66-release-file-map"))
try:
    from build_files_map import BASELINE, PROJECT, REPO, committed_blob, tree_paths, verify_commit
finally:
    sys.path.pop(0)

OLD_AUTHORITY = Path("business_architecture/business_process")
OLD_SCHEMA = OLD_AUTHORITY.parent / "schema"
OLD_TEST = OLD_AUTHORITY / "test_business_process.py"
TREE = "downstream_process_map.json"
STREAMS = ("value_stream_commercial_lifecycle.json", "value_stream_order_to_cash.json")


def predecessor(path):
    verify_commit(REPO, BASELINE)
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
        doc = json.loads(target.read_text(encoding="utf-8"))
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


OLD_ONTOLOGY = OLD_AUTHORITY.parent / "ontology"
OLD_RELEASE = OLD_ONTOLOGY / "release"
OLD_FROZEN = OLD_RELEASE / "frozen"


@pytest.fixture(scope="module")
def frozen_builder_inputs():
    verify_commit(REPO, BASELINE)
    packages = OLD_ONTOLOGY / "releases"
    files = {}
    for name in sorted(tree_paths(REPO, BASELINE)):
        path = Path(name)
        if ((path.parent == OLD_RELEASE and path.suffix == ".py")
                or (path.parent == OLD_FROZEN and path.suffix == ".json")
                or (path.is_relative_to(packages) and path.name in {"manifest.json", "shapes.ttl"})):
            files[path] = committed_blob(REPO, BASELINE, name)
    return files


@pytest.mark.parametrize("missing_map", [False, True])
def test_predecessor_frozen_builder_suite_replays_at_the_frozen_commit(tmp_path, frozen_builder_inputs, missing_map):
    removed = OLD_FROZEN / "4906666a0650-downstream_process_map.json"
    assert removed in frozen_builder_inputs
    for path, data in frozen_builder_inputs.items():
        if missing_map and path == removed:
            continue
        destination = tmp_path / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)

    suite = tmp_path / OLD_RELEASE / "test_frozen_sources.py"
    result = subprocess.run([sys.executable, "-B", str(suite)], cwd=tmp_path,
                            capture_output=True, text=True)
    assert "Ran 6 tests " in result.stderr, result.stderr
    if missing_map:
        assert result.returncode == 1
        assert "FAIL: test_the_frozen_maps_are_the_four_the_core_builders_name" in result.stderr
    else:
        assert result.returncode == 0, result.stderr


@pytest.fixture(scope="module")
def predecessor_processes():
    frozen_core = Path("business_architecture/ontology/releases/core/2.4.0/core.ttl")
    graph = Graph().parse(BytesIO(predecessor(frozen_core)), format="turtle")
    old_map = json.loads(predecessor(OLD_AUTHORITY / TREE).decode("utf-8"))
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


def test_curated_predecessor_identity_map_matches_core_migration(predecessor_processes):
    path = Path("business_architecture/ontology/build/output/step2-identity-map.json")
    identities = json.loads(predecessor(path))
    predecessor_iris = {identity["uri"] for identity in identities}
    assert len(identities) == len(predecessor_iris) == 707
    assert len({identity["slug"] for identity in identities}) == len(identities)
    assert predecessor_iris == {row["baseline_iri"] for _, _, row in predecessor_processes}
    by_iri = {row["baseline_iri"]: (original, row) for _, original, row in predecessor_processes}
    for identity in identities:
        original, disposition = by_iri[identity["uri"]]
        assert identity["skos_notation"] == original.get("id")
        assert identity["deprecated"] == original.get("deprecated", False)
        if identity["deprecated"]:
            assert disposition["status"] in {"excluded", "deprecated"}


def test_structure_report_matches_the_current_core_and_dispositions():
    report = runpy.run_path(str(BATCH / "core_structure_report.py"))
    actual = (PROJECT / "migration/core-structure-report.md").read_bytes()
    assert actual == report["current_report"]().encode("utf-8"), "Run core_structure_report.py after changing the working Core."


def test_original_and_curated_snapshots_keep_every_earlier_iri_and_explain_report_counts():
    report = runpy.run_path(str(BATCH / "core_structure_report.py"))
    earlier, curated = [json.loads(predecessor(Path(path))) for path in report["IDENTITY_INPUTS"]]
    historical = predecessor(Path(report["IDENTITY_REPORT"])).decode("utf-8")
    compare = report["compare_identity_snapshots"]

    before, after, assignments = compare(earlier, curated, historical)
    assert tuple(before.values()) == (683, 669, 14, 1)
    assert tuple(after.values()) == (707, 697, 10, 1)
    assert assignments == 4

    earlier_by_iri = {row["uri"]: row for row in earlier}
    assert {row["skos_notation"] for row in curated
            if row["uri"] in earlier_by_iri
            and row["skos_notation"] != earlier_by_iri[row["uri"]]["skos_notation"]} == {
        "RF 1", "RF 1.1", "RF 1.2", "MS 1",
    }
    first = earlier[0]["uri"]
    parent_slugs = {row["parent_slug"] for row in curated}
    leaf = next(row["uri"] for row in curated if row["uri"] in earlier_by_iri and row["slug"] not in parent_slugs)
    with pytest.raises(ValueError, match="preserved in the curated snapshot"):
        compare(earlier, [row for row in curated if row["uri"] != leaf], historical)
    with pytest.raises(ValueError, match="historical parent"):
        compare(earlier, [
            dict(row, parent_slug="a-different-parent") if row["uri"] == first else row for row in curated
        ], historical)
    with pytest.raises(ValueError, match="historical report disagrees"):
        compare(earlier, curated, historical.replace("Nodes processed: 683", "Nodes processed: 682"))

    with pytest.raises(ValueError, match="historical report disagrees"):
        compare(earlier, curated, historical.replace("Nodes processed: 683", "Nodes processed: 683.5"))
    with pytest.raises(ValueError, match="orphan nodes"):
        compare(earlier, curated, historical.replace("Orphan nodes: none", "Orphan nodes: 1"))
    with pytest.raises(ValueError, match="minted identity table"):
        compare(earlier, curated, historical.replace("| L0 | Downstream Operations |",
                                                     "| L0 | Incorrect name |", 1))
    with pytest.raises(ValueError, match="historical identity or level"):
        compare([dict(earlier[0], minted=1), *earlier[1:]], curated, historical)
    with pytest.raises(ValueError, match="proposed ID"):
        compare([dict(earlier[0], proposed_repo_id="wrong"), *earlier[1:]], curated, historical)
    with pytest.raises(ValueError, match="Duplicate or blank predecessor slug"):
        compare(earlier, [*curated, curated[0]], historical)
    with pytest.raises(ValueError, match="identity snapshot shift"):
        compare([dict(earlier[0], scoped_historical_alias=None), *earlier[1:]], curated, historical)


def test_current_report_rejects_a_bad_header_or_current_target(tmp_path, monkeypatch):
    report = runpy.run_path(str(BATCH / "core_structure_report.py"))["current_report"]
    source = PROJECT / "migration/core-process-map.csv"
    monkeypatch.setitem(report.__globals__, "MIGRATION", tmp_path)
    target = tmp_path / source.name
    actual = source.read_text(encoding="utf-8")
    target.write_text(actual.replace("baseline_iri,new_iri,status,note",
                                     "baseline_iri,new_iri,status,note,status", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="migration columns"):
        report()
    rows = list(csv.DictReader(actual.splitlines()))
    retained = next(row for row in rows if row["new_iri"])
    content = actual.replace(retained["new_iri"], "https://w3id.org/ds-bp/ontology/process/DSBP-P-999999", 1)
    target.write_text(content, encoding="utf-8")
    with pytest.raises(ValueError, match="No working Core process exists"):
        report()


def test_current_report_rejects_a_symbolic_predecessor(monkeypatch):
    report = runpy.run_path(str(BATCH / "core_structure_report.py"))["current_report"]
    monkeypatch.setitem(report.__globals__["IDENTITY"], "BASELINE", "HEAD")
    with pytest.raises(ValueError, match="name a Git commit directly"):
        report()


@pytest.mark.parametrize(("lexical", "is_active"), [("true", False), ("1", False), ("0", True)])
def test_core_hierarchy_and_report_use_the_boolean_deprecation_value(lexical, is_active):
    scheme = URIRef("https://w3id.org/ds-bp/ontology/modules/core")
    nodes = Namespace("https://example.org/process/")
    graph = Graph()
    graph.add((scheme, RDF.type, OWL.Ontology))
    graph.add((nodes.parent, SKOS.inScheme, scheme))
    graph.add((nodes.child, SKOS.inScheme, scheme))
    graph.add((nodes.parent, SKOS.notation, Literal("parent")))
    graph.add((nodes.child, SKOS.notation, Literal("child")))
    graph.add((nodes.child, SKOS.broader, nodes.parent))
    graph.add((nodes.child, OWL.deprecated, Literal(lexical, datatype=XSD.boolean, normalize=False)))

    query = (PROJECT / "regression/queries/q01a-children.rq").read_text(encoding="utf-8")
    assert bool(list(graph.query(query))) is is_active
    render = runpy.run_path(str(BATCH / "core_structure_report.py"))["render"]
    assert f"| Active processes | {1 + is_active} |" in render(graph, [])


def test_archived_taxonomy_copy_and_report_agree_with_the_earlier_snapshot():
    report = runpy.run_path(str(BATCH / "core_structure_report.py"))
    original, duplicate = [predecessor(Path(path)) for path in report["TAXONOMY_INPUTS"]]
    earlier = json.loads(predecessor(Path(report["IDENTITY_INPUTS"][0])))
    historical = predecessor(Path(report["TAXONOMY_REPORT"])).decode("utf-8")
    verify = report["verify_taxonomy_snapshot"]
    metrics = dict(verify(original, duplicate, earlier, historical))
    assert (metrics["Process concepts"], metrics["Direct parent links"], metrics["Roots"]) == (683, 681, 2)
    assert (metrics["Workbook-approved processes"], metrics["Workbook APQC references"]) == (503, 500)

    with pytest.raises(ValueError, match="different bytes"):
        verify(original, duplicate + b"\n", earlier, historical)
    with pytest.raises(ValueError, match="workbook counts disagree"):
        verify(original, duplicate, earlier, historical.replace("503 approved rows", "502 approved rows"))
    overlay = next(line for line in historical.splitlines() if line.startswith("- Workbook overlay:"))
    with pytest.raises(ValueError, match="workbook counts disagree"):
        verify(original, duplicate, earlier, historical.replace(overlay, f"{overlay}\n{overlay}"))
    with pytest.raises(ValueError, match="report disagrees"):
        verify(original, duplicate, earlier, historical.replace("Concepts: 683", "Concepts: 683.5"))
    with pytest.raises(ValueError, match="taxonomy roots"):
        verify(original, duplicate, earlier, historical.replace("`L0-enabling-functions`", "`missing-root`"))
    with pytest.raises(ValueError, match="taxonomy and identity snapshot disagree"):
        verify(original, duplicate, [dict(earlier[0], name="Incorrect title"), *earlier[1:]], historical)
    with pytest.raises(ValueError, match="Duplicate or blank predecessor slug"):
        verify(original, duplicate, [*earlier, earlier[0]], historical)
    with pytest.raises(ValueError, match="definition breakdown disagrees"):
        verify(original, duplicate, earlier, historical.replace("0 human-authored L1-L3", "1 human-authored L1-L3"))


@pytest.mark.parametrize(("defect", "message"), [
    ("untagged publisher", "Untagged literals"),
    ("typed publisher", "Untagged literals"),
    ("editorial note", "Untagged literals"),
    ("deprecated identity", "deprecation flags"),
    ("unidentified reference", "APQC reference"),
    ("IRI identifier", "APQC reference"),
    ("numeric identifier", "APQC reference"),
    ("non-ASCII identifier", "APQC reference"),
    ("untyped edition", "APQC edition"),
    ("missing APQC element edition", "APQC reference"),
    ("blank alternative label", "alternative label"),
    ("untyped scheme", "ConceptScheme"),
    ("foreign parent statement", "outside its process scheme"),
    ("foreign definition", "outside its process scheme"),
    ("ambiguous source title", "one text title"),
    ("blocked definition", "defines a blocked or retired process"),
    ("retired definition", "defines a blocked or retired process"),
    ("approved without definition", "lacks its archived definition"),
    ("unapproved alternative label", "lacks its workbook approval"),
    ("unapproved reference", "lacks its workbook approval"),
    ("missing APQC element type", "APQC reference"),
    ("blank definition", "non-empty text"),
])
def test_archive_report_rejects_bad_graph_content(defect, message):
    tools = runpy.run_path(str(BATCH / "core_structure_report.py"))
    earlier = json.loads(predecessor(Path(tools["IDENTITY_INPUTS"][0])))
    historical = predecessor(Path(tools["TAXONOMY_REPORT"])).decode("utf-8")
    graph = Graph().parse(data=predecessor(Path(tools["TAXONOMY_INPUTS"][0])), format="turtle")
    apqc = tools["ORIGINAL_APQC"]
    scheme = tools["ORIGINAL_SCHEME"]
    if defect in {"untagged publisher", "typed publisher"}:
        label = graph.value(apqc, DCTERMS.publisher, any=False)
        datatype = URIRef("https://example.org/plain-text") if defect == "typed publisher" else None
        graph.set((apqc, DCTERMS.publisher, Literal(str(label), datatype=datatype)))
    elif defect == "deprecated identity":
        subject, value = next(graph.subject_objects(OWL.deprecated))
        graph.set((subject, OWL.deprecated, Literal(not value.toPython())))
    elif defect == "untyped scheme":
        graph.remove((scheme, RDF.type, SKOS.ConceptScheme))
    elif defect == "untyped edition":
        graph.remove((apqc, RDF.type, DCTERMS.BibliographicResource))
    elif defect == "blank alternative label":
        node, label = next(graph.subject_objects(SKOS.altLabel))
        graph.remove((node, SKOS.altLabel, label))
        graph.add((node, SKOS.altLabel, Literal("", lang="en")))
    elif defect == "missing APQC element edition":
        _, target = next(graph.subject_objects(DCTERMS.references))
        graph.remove((target, DCTERMS.isPartOf, apqc))
    elif defect == "missing APQC element type":
        _, target = next(graph.subject_objects(DCTERMS.references))
        graph.remove((target, RDF.type, DCTERMS.BibliographicResource))
    elif defect in {"blocked definition", "retired definition", "unapproved alternative label", "unapproved reference"}:
        blocked = next(graph.subjects(tools["INTAKE"].status, Literal("blocked", lang="en")))
        if defect in {"blocked definition", "retired definition"}:
            node = blocked if defect == "blocked definition" else next(graph.subjects(OWL.deprecated, Literal(True)))
            graph.add((node, SKOS.definition, Literal("Unexpected definition", lang="en")))
        elif defect == "unapproved alternative label":
            graph.add((blocked, SKOS.altLabel, Literal("Unexpected label", lang="en")))
        else:
            _, target = next(graph.subject_objects(DCTERMS.references))
            graph.add((blocked, DCTERMS.references, target))
    elif defect in {"approved without definition", "blank definition"}:
        node = next(graph.subjects(SKOS.altLabel, None))
        graph.remove((node, SKOS.definition, None))
        if defect == "blank definition":
            graph.add((node, SKOS.definition, Literal("", lang="en")))
    elif defect in {"editorial note", "foreign parent statement", "foreign definition", "ambiguous source title"}:
        node, predicate, value = next(graph.triples((None, tools["INTAKE"].terminologyNotes, None)))
        graph.remove((node, predicate, value))
        if defect == "editorial note":
            graph.add((node, SKOS.editorialNote, Literal("untagged prose")))
        elif defect == "foreign parent statement":
            graph.add((scheme, SKOS.broader, node))
        elif defect == "foreign definition":
            graph.add((apqc, SKOS.definition, Literal("Unexpected definition", lang="en")))
        else:
            source = next(graph.objects(None, DCTERMS.source))
            graph.add((source, DCTERMS.title, Literal("Human-authored definition, approved", lang="en")))
    else:
        _, target = next(graph.subject_objects(DCTERMS.references))
        identifier = {
            "unidentified reference": Literal("not-an-element"),
            "IRI identifier": URIRef("10252"),
            "numeric identifier": Literal(10252),
            "non-ASCII identifier": Literal("²³"),
        }[defect]
        graph.set((target, DCTERMS.identifier, identifier))
    broken = graph.serialize(format="turtle", encoding="utf-8")
    with pytest.raises(ValueError, match=message):
        tools["verify_taxonomy_snapshot"](broken, broken, earlier, historical)


@pytest.mark.parametrize(("defect", "message"), [
    ("predecessor predicate", "predecessor process map"),
    ("untyped process", "taxonomy levels disagree"),
    ("wrong root", "Invalid Core root"),
    ("deprecated root", "root outside the active hierarchy"),
    ("root with parent", "Invalid Core root"),
    ("non-root top", "non-root Core concept"),
    ("missing parent", "requires one direct parent"),
    ("stray namespace subject", "taxonomy levels disagree"),
    ("bad unmapped deprecation", "Invalid deprecation flag"),
    ("bad process identity", "Invalid Core concept identity"),
    ("bad preferred label", "non-empty text"),
    ("bad definition", "non-empty text"),
    ("bad alternative label", "alternative label"),
    ("wrong map deprecation", "deprecation disagrees"),
])
def test_current_taxonomy_checks_the_entire_graph(defect, message):
    tools = runpy.run_path(str(BATCH / "core_structure_report.py"))
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    with (PROJECT / "migration/core-process-map.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    scheme = tools["AUTHORITY"]["core_scheme"](graph)
    root = next(graph.objects(scheme, SKOS.hasTopConcept))
    child, parent = next(graph.subject_objects(SKOS.broader))
    if defect == "predecessor predicate":
        old_iri = next(row["baseline_iri"] for row in rows if row["status"] == "excluded")
        graph.add((root, URIRef(old_iri), Literal("synthetic legacy predicate")))
    elif defect == "untyped process":
        graph.add((URIRef("https://example.org/malformed"), SKOS.inScheme, scheme))
    elif defect == "wrong root":
        graph.remove((scheme, SKOS.hasTopConcept, root))
    elif defect == "deprecated root":
        graph.add((root, OWL.deprecated, Literal(True)))
    elif defect == "root with parent":
        graph.add((root, SKOS.broader, child))
    elif defect == "non-root top":
        graph.add((child, SKOS.topConceptOf, scheme))
    elif defect == "missing parent":
        graph.remove((child, SKOS.broader, parent))
    elif defect == "stray namespace subject":
        graph.add((tools["AUTHORITY"]["DS"]["process/DSBP-P-999999"], RDF.type, SKOS.Concept))
    elif defect == "bad unmapped deprecation":
        mapped = {row["new_iri"] for row in rows}
        unmapped = next(node for node in graph.subjects(SKOS.inScheme, scheme) if str(node) not in mapped)
        graph.set((unmapped, OWL.deprecated, Literal("true")))
    elif defect == "bad process identity":
        graph.set((child, SKOS.notation, Literal("DSBP-P-999999")))
    elif defect == "bad preferred label":
        graph.set((child, SKOS.prefLabel, URIRef("urn:bad-label")))
    elif defect == "bad definition":
        graph.set((child, SKOS.definition, Literal("", lang="en")))
    elif defect == "bad alternative label":
        graph.add((child, SKOS.altLabel, URIRef("urn:bad-label")))
    else:
        mapped = next(row for row in rows if row["new_iri"] and row["status"] != "deprecated")
        mapped["status"] = "deprecated"
    with pytest.raises(ValueError, match=message):
        tools["verify_current_core"](graph, rows)


def test_historical_step3_taxonomy_has_a_disposition_and_a_current_graph(predecessor_processes):
    path = Path("business_architecture/ontology/build/output/step3-taxonomy.ttl")
    historical = Graph().parse(BytesIO(predecessor(path)), format="turtle")
    stage = runpy.run_path(str(BATCH.parent / "B70-core-release-shapes" / "stage_core.py"))
    old_scheme, = historical.subjects(RDF.type, SKOS.ConceptScheme)
    assert old_scheme == URIRef("https://w3id.org/mpc/ontology/modules/core")
    old_nodes = set(historical.subjects(SKOS.inScheme, old_scheme))
    assert len(old_nodes) == 683
    by_iri = {row["baseline_iri"]: row for _, _, row in predecessor_processes}
    assert {str(node) for node in old_nodes} <= by_iri.keys()
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    released = stage["prepare_core"](core)
    released_scheme, = released.subjects(RDF.type, OWL.Ontology)
    assert released_scheme == URIRef("https://w3id.org/ds-bp/ontology/modules/core")
    processes = set(released.subjects(SKOS.inScheme, released_scheme))
    for node in old_nodes:
        row = by_iri[str(node)]
        if row["status"] == "excluded":
            assert row["new_iri"] == ""
        else:
            assert URIRef(row["new_iri"]) in processes, row


def test_every_predecessor_map_node_and_gap_target_has_one_core_disposition(predecessor_processes):
    active = {
        row["iri"] for _, row in located_nodes(json.loads((PROJECT / "process-authority" / TREE).read_text(encoding="utf-8")))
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
        stream = json.loads(predecessor(OLD_AUTHORITY / filename).decode("utf-8"))
        for entry in stream["gapAnalysis"]:
            for old_id in entry["closestProcessIds"]:
                assert by_id[old_id]["status"] in {
                    "retained", "relabeled", "modified", "deprecated", "excluded",
                }


@pytest.fixture(scope="module")
def expected_system_fields(predecessor_processes):
    return {
        f"{pointer}/{field}": (record[field], disposition)
        for pointer, record, disposition in predecessor_processes
        for field in ("systems", "salesforce") if field in record
    }


SYSTEM_FIELD_COLUMNS = (
    "predecessor_commit", "predecessor_file", "pointer", "baseline_process",
    "reference_process", "value_count", "status", "capability", "basis",
)
SYSTEM_FIELDS_PATH = PROJECT / "migration/process-authority-system-fields.csv"
SYSTEM_PATH = PROJECT / "ontology/system/system.ttl"
DS = Namespace("https://w3id.org/ds-bp/ontology/")
SCREENING = DS["system-capability/sanctions-screening"]
KYC = DS["process/DSBP-P-000624"]
OFAC = URIRef("https://ofac.treasury.gov/faqs/topic/1631")
VENDOR_EXAMPLE = URIRef("https://lexisnexisrisk.com/en-us/business-services/products/bridger-insight-xg")


def check_system_field_trace(expected, path, system, active):
    with path.open(newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        assert tuple(reader.fieldnames or ()) == SYSTEM_FIELD_COLUMNS, "system field columns"
        rows = list(reader)
    assert all(None not in row and None not in row.values() for row in rows), "system field row width"
    assert [row["pointer"] for row in rows] == list(expected), "system field pointer order and coverage"
    counts = Counter()
    related = []
    current_processes = set()
    for row in rows:
        pointer = row["pointer"]
        values, disposition = expected[pointer]
        field = pointer.rsplit("/", 1)[-1]
        counts[field] += 1
        assert row["predecessor_commit"] == BASELINE, "system field commit"
        assert row["predecessor_file"] == (OLD_AUTHORITY / TREE).as_posix(), "system field source path"
        assert row["baseline_process"] == disposition["baseline_iri"], "system field predecessor process"
        assert row["reference_process"] == disposition["new_iri"], "system field reference process"
        assert isinstance(values, list) and values and all(isinstance(v, str) and v.strip() for v in values)
        assert row["value_count"] == str(len(values)), "system field value count"
        assert row["basis"] == ("DSBP-DEC-0034" if field == "salesforce" else "DSBP-DEC-0105"), "system field basis"
        if row["reference_process"]:
            current_processes.add(URIRef(row["reference_process"]))
        if row["status"] == "predecessor-with-related-capability":
            assert field == "systems" and values == ["Bridger Insight"] and row["reference_process"] == str(KYC)
            assert str(KYC) in active, "active KYC process"
            assert row["capability"] == str(SCREENING), "related capability"
            related.append((SCREENING, KYC))
        else:
            assert row["status"] == "predecessor-only" and not row["capability"], "recorded system disposition"
    assert counts == {"systems": 165, "salesforce": 20}
    assert related == [(SCREENING, KYC)]
    assert {(cap, target) for cap, target in system.subject_objects(DS.capabilityUsedIn)
            if target in current_processes} == set(related), "current capability links in the traced processes"
    assert (SCREENING, RDF.type, DS.SystemCapability) in system
    assert (SCREENING, DCTERMS.source, OFAC) in system, "public capability source"
    assert (SCREENING, DCTERMS.source, VENDOR_EXAMPLE) not in system, "vendor example provenance"
    # B269 (DSBP-DEC-0427) replaced the product page with an example of the work that names no product or vendor.
    assert VENDOR_EXAMPLE not in set(system.all_nodes()), "vendor example removed"
    examples = list(system.objects(SCREENING, SKOS.example))
    assert examples and all(isinstance(e, Literal) and e.language == "en" for e in examples), "neutral example"


@pytest.fixture(scope="module")
def system_field_graphs():
    system = Graph().parse(SYSTEM_PATH)
    core = json.loads((PROJECT / "process-authority" / TREE).read_text(encoding="utf-8"))
    return system, {row["iri"] for _, row in located_nodes(core)}


def test_each_predecessor_system_field_has_one_disposition(expected_system_fields, system_field_graphs):
    check_system_field_trace(expected_system_fields, SYSTEM_FIELDS_PATH, *system_field_graphs)


@pytest.mark.parametrize(("column", "value", "message"), [
    ("pointer", "/0/systems", "pointer order"),
    ("reference_process", str(KYC), "reference process"),
    ("value_count", "0", "value count"),
    ("basis", "DSBP-DEC-0000", "basis"),
    ("capability", str(DS.unknown), "related capability"),
])
def test_reject_an_altered_system_field(expected_system_fields, system_field_graphs, tmp_path, column, value, message):
    with SYSTEM_FIELDS_PATH.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    index = next(i for i, row in enumerate(rows) if row["capability"]) if column == "capability" else 0
    assert rows[index][column] != value
    rows[index][column] = value
    broken = tmp_path / "system-fields.csv"
    with broken.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=SYSTEM_FIELD_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    with pytest.raises(AssertionError, match=message):
        check_system_field_trace(expected_system_fields, broken, *system_field_graphs)


def test_reject_missing_system_evidence(expected_system_fields, system_field_graphs):
    graph, active = system_field_graphs
    broken = Graph() + graph
    broken.remove((SCREENING, DCTERMS.source, OFAC))
    with pytest.raises(AssertionError, match="public capability source"):
        check_system_field_trace(expected_system_fields, SYSTEM_FIELDS_PATH, broken, active)


def test_reject_untraced_system_capability_link(expected_system_fields, system_field_graphs):
    graph, active = system_field_graphs
    broken = Graph() + graph
    process = DS["process/DSBP-P-000401"]
    broken.add((SCREENING, DS.capabilityUsedIn, process))
    with pytest.raises(AssertionError, match="current capability links"):
        check_system_field_trace(expected_system_fields, SYSTEM_FIELDS_PATH, broken, active)


@pytest.mark.parametrize("defect", ["header", "wide row", "reordered rows"])
def test_reject_invalid_system_field_csv(expected_system_fields, system_field_graphs, tmp_path, defect):
    lines = SYSTEM_FIELDS_PATH.read_text(encoding="utf-8").splitlines()
    if defect == "header":
        lines[0] = lines[0].replace("pointer", "unknown_column")
        message = "system field columns"
    elif defect == "wide row":
        lines[1] += ",extra"
        message = "system field row width"
    else:
        lines[1], lines[2] = lines[2], lines[1]
        message = "pointer order"
    broken = tmp_path / "system-fields.csv"
    broken.write_text("\n".join(lines) + "\n", encoding="utf-8")
    with pytest.raises(AssertionError, match=message):
        check_system_field_trace(expected_system_fields, broken, *system_field_graphs)


def test_a_symbolic_baseline_cannot_supply_predecessor_bytes(monkeypatch):
    monkeypatch.setattr(sys.modules[__name__], "BASELINE", "HEAD")
    with pytest.raises(ValueError, match="Selection must name a Git commit directly"):
        predecessor(OLD_AUTHORITY / TREE)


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


def test_archived_sioc_records_trace_to_the_moved_planning_scope(predecessor_processes, moved_planning_rows):
    fields = ("suppliers", "inputs", "outputs", "customers")
    observed = set()
    counts = Counter()
    for pointer, record, disposition in predecessor_processes:
        if "sioc" not in record:
            continue
        process = disposition["baseline_iri"]
        assert disposition == moved_planning_rows[process], pointer
        assert disposition["status"] == "excluded" and not disposition["new_iri"], pointer
        flows = record["sioc"]
        assert set(flows) == set(fields), pointer
        for field in fields:
            values = flows[field]
            assert isinstance(values, list), f"{pointer}/sioc/{field}"
            assert all(isinstance(value, str) and value.strip() for value in values), f"{pointer}/sioc/{field}"
            counts[field] += len(values)
        observed.add(process)
    assert observed == moved_planning_rows.keys()
    assert counts == {"suppliers": 264, "inputs": 362, "outputs": 219, "customers": 367}


def test_the_archived_classification_questions_have_traceable_decisions(predecessor_processes):
    (pointer, record, disposition), = [entry for entry in predecessor_processes if "openDecisions" in entry[1]]
    assert pointer == "/0/children/0"
    assert record["openDecisions"] == [
        "Decision required around process groups such as Renewables, Supply and Trading & Marketing.",
        "Decision required around process variants such as Crude, Feedstock and Products.",
    ]
    root = DS["process/DSBP-P-000676"]
    commercial = DS["process/DSBP-P-000001"]
    assert disposition["new_iri"] == str(commercial)
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert (commercial, SKOS.broader, root) in graph
    assert (commercial, SKOS.prefLabel, Literal("Commercial & Marketing", lang="en")) in graph
    assert (DS["process/DSBP-P-000229"], SKOS.broader, commercial) in graph
    assert any(
        (term, SKOS.broader, root) in graph
        for term in graph.subjects(SKOS.prefLabel, Literal("Renewable Fuels", lang="en"))
    )
    decisions = (PROJECT / "registers/decision-register.md").read_text(encoding="utf-8")
    for decision in ("0020", "0028", "0114", "0117", "0129"):
        assert f"| DSBP-DEC-{decision} |" in decisions


DIRECT_MOVE_DECISIONS = {
    "DSBP-P-000128": "DSBP-DEC-0022",
    "DSBP-P-000144": "DSBP-DEC-0026",
    "DSBP-P-000146": "DSBP-DEC-0027",
    "DSBP-P-000339": "DSBP-DEC-0077",
    "DSBP-P-000365": "DSBP-DEC-0129",
    "DSBP-P-000378": "DSBP-DEC-0077",
    "DSBP-P-000382": "DSBP-DEC-0077",
    "DSBP-P-000395": "DSBP-DEC-0077",
    "DSBP-P-000397": "DSBP-DEC-0117",
    "DSBP-P-000427": "DSBP-DEC-0021",
    "DSBP-P-000492": "DSBP-DEC-0221",
    "DSBP-P-000632": "DSBP-DEC-0077",
}


def assert_direct_parent_moves(predecessor_processes, core):
    by_pointer = {pointer: mapped for pointer, _, mapped in predecessor_processes}
    moves = set()
    for pointer, _, mapped in predecessor_processes:
        if "/children/" not in pointer or mapped["status"] not in {"retained", "relabeled", "modified"}:
            continue
        old_parent = by_pointer[pointer.rsplit("/children/", 1)[0]]
        parent = core.value(URIRef(mapped["new_iri"]), SKOS.broader, any=False)
        if parent and str(parent) == old_parent["new_iri"]:
            continue
        child = mapped["new_iri"].rsplit("/", 1)[-1]
        old_id = (old_parent["new_iri"] or old_parent["baseline_iri"]).rsplit("/", 1)[-1]
        assert parent is not None and child in DIRECT_MOVE_DECISIONS, (pointer, child)
        new_id = str(parent).rsplit("/", 1)[-1]
        decision = DIRECT_MOVE_DECISIONS[child]
        assert f"moved from {old_id} to {new_id} ({decision})" in mapped["note"], child
        moves.add(child)
    assert moves == DIRECT_MOVE_DECISIONS.keys()


def test_surviving_processes_with_changed_direct_parents_name_their_move_decisions(predecessor_processes):
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert_direct_parent_moves(predecessor_processes, core)


def test_direct_parent_trace_rejects_the_wrong_decision(predecessor_processes):
    copied = [
        (pointer, old, dict(mapped, note=mapped["note"].replace("DSBP-DEC-0077", "DSBP-DEC-0045")))
        if mapped["new_iri"].endswith("/DSBP-P-000378") else (pointer, old, mapped)
        for pointer, old, mapped in predecessor_processes
    ]
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    with pytest.raises(AssertionError, match="DSBP-P-000378"):
        assert_direct_parent_moves(copied, core)


def test_field_inventory_tracks_descriptions_lane_codes_and_retirement(predecessor_processes, moved_planning_rows):
    """Check the schema inventory and the three fields outside the cohort-specific tests."""
    expected_fields = {
        "name", "level", "id", "children", "description", "deprecated", "officeLane",
        "openDecisions", "raci", "sioc", "systems", "jobAidNeeded", "regionalNuance", "variants",
        "renewablesSpecific", "salesforce", "financeFunction",
    }
    assert {key for _, node, _ in predecessor_processes for key in node} == expected_fields
    current_tree = json.loads((PROJECT / "process-authority" / TREE).read_text(encoding="utf-8"))
    active = {row["iri"]: row for _, row in located_nodes(current_tree)}
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    counts = Counter()
    for pointer, old, mapped in predecessor_processes:
        archived_id = mapped["baseline_iri"]
        active_id = mapped["new_iri"]
        if "deprecated" in old:
            assert old["deprecated"] is True and archived_id.endswith("/CM-1-1-4-6"), pointer
            assert mapped["status"] == "excluded" and not active_id, pointer
            assert "DSBP-DEC-0043" in mapped["note"], pointer
            counts["retired_flag"] += 1
        if "officeLane" in old:
            assert active[active_id]["officeLane"] == old["officeLane"], pointer
            counts["office_lane"] += 1
        if "description" not in old:
            continue
        assert isinstance(old["description"], str) and old["description"].strip(), pointer
        if archived_id in moved_planning_rows:
            assert mapped == moved_planning_rows[archived_id] and not active_id, pointer
            counts["company_description"] += 1
        elif mapped["status"] == "excluded":
            assert archived_id.endswith("/CM-1-4") and not active_id, pointer
            assert "DSBP-DEC-0017" in mapped["note"], pointer
            counts["excluded_group_description"] += 1
        else:
            definition = core.value(URIRef(active_id), SKOS.definition, any=False)
            assert active[active_id]["description"] == str(definition) and definition, pointer
            label = "retained_description" if old["description"] == str(definition) else "reference_definition"
            if archived_id.endswith("/CM-1-3"):
                assert active_id == str(DS["process/DSBP-P-000399"]), pointer
                assert label == "reference_definition" and mapped["status"] == "modified", pointer
                assert "DSBP-DEC-0219" in mapped["note"], pointer
            if archived_id.endswith("/CM-1-3-4"):
                assert active_id == str(DS["process/DSBP-P-000492"]), pointer
                assert label == "reference_definition", pointer
                assert "DSBP-DEC-0305" in mapped["note"], pointer
            counts[label] += 1
    assert counts == {
        "retired_flag": 1, "office_lane": 7, "company_description": 153, "excluded_group_description": 1,
        "retained_description": 9, "reference_definition": 44,
    }
