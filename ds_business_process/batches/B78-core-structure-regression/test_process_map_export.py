import csv
import json
from pathlib import Path
from shutil import copyfile
import subprocess
import sys

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import OWL, RDF, SKOS

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = ROOT / "process-authority"
BOOLEAN = URIRef("http://www.w3.org/2001/XMLSchema#boolean")
LANE_CODES = json.loads((AUTHORITY / "office_lanes.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(AUTHORITY))
try:
    from build_process_map import DS, FILENAME, build_map
finally:
    sys.path.remove(str(AUTHORITY))


@pytest.fixture(scope="module")
def inputs():
    return tuple(Graph().parse(ROOT / "ontology" / name / f"{name}.ttl") for name in ("core", "lane"))


def placements(rows, parent=None):
    for row in rows:
        yield row, parent
        yield from placements(row.get("children", []), row["id"])


def test_export_reproduces_the_file_and_the_core_hierarchy(inputs, tmp_path):
    subprocess.run([sys.executable, str(AUTHORITY / "build_process_map.py"),
                    "--out-dir", str(tmp_path)], check=True)
    actual = (tmp_path / FILENAME).read_bytes()
    assert actual == (AUTHORITY / FILENAME).read_bytes()
    document = json.loads(actual)

    core, lane = inputs
    placed = list(placements(document))
    index = {row["id"]: (row, direct_parent) for row, direct_parent in placed}
    assert len(index) == len(placed)

    scheme, = set(core.subjects(RDF.type, OWL.Ontology))
    processes = {s for s in core.subjects(SKOS.inScheme, scheme)
                 if not any(flag.toPython() is True for flag in core.objects(s, OWL.deprecated))}
    assert {row["iri"] for row in document} == {str(node) for node in core.objects(scheme, SKOS.hasTopConcept)}
    child_ids = {parent for _, parent in placed if parent is not None}
    with (ROOT / "regression/answers/q01a-children.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row) for row in list(csv.reader(stream))[1:]}
    assert {(parent, row["id"]) for row, parent in placed if parent is not None} == expected
    with (ROOT / "regression/answers/q09a-lane-processes.csv").open(newline="", encoding="utf-8") as stream:
        expected_lanes = {(row["lane"], row["process"]) for row in csv.DictReader(stream)}
    actual_lanes = {(str(DS[f"lane/{row['officeLane'].replace('_', '-')}"]), row["iri"])
                    for row, _ in placed if "officeLane" in row}
    assert actual_lanes == expected_lanes and len(actual_lanes) == 7
    assert set(index) == {str(core.value(process, SKOS.notation)) for process in processes}
    for process in processes:
        ident = str(core.value(process, SKOS.notation))
        row, direct_parent = index[ident]
        fields = {"id", "iri", "name", "description", "level"}
        assert row["iri"] == str(process)
        assert row["name"] == str(core.value(process, SKOS.prefLabel))
        assert row["description"] == str(core.value(process, SKOS.definition))
        assert row["level"] == int(core.value(process, DS.taxonomyLevel))
        parent = core.value(process, SKOS.broader)
        assert direct_parent == (str(core.value(parent, SKOS.notation)) if parent is not None else None)
        office = lane.value(process, DS.officeLane)
        if office is not None:
            fields.add("officeLane")
            assert row["officeLane"] == str(lane.value(office, SKOS.notation))
            assert row["officeLane"] in LANE_CODES
        if ident in child_ids:
            fields.add("children")
        assert set(row) == fields


def test_export_refuses_an_active_concept_with_a_missing_parent(inputs):
    core, lane = inputs
    bad = Graph() + core
    child, _ = next(core.subject_objects(SKOS.broader))
    bad.remove((child, SKOS.broader, None))
    with pytest.raises(ValueError, match="requires one direct parent"):
        build_map(bad, lane, LANE_CODES)


def test_export_refuses_a_lane_placement_to_an_unknown_concept(inputs):
    core, lane = inputs
    bad = Graph() + lane
    process, _ = next(lane.subject_objects(DS.officeLane))
    bad.set((process, DS.officeLane, DS["lane/unknown"]))
    with pytest.raises(ValueError, match="Unresolved office lane placement"):
        build_map(core, bad, LANE_CODES)


@pytest.mark.parametrize(("defect", "message"), [
    ("missing level", "Invalid Core concept identity or level"),
    ("wrong scheme", "Invalid Core concept identity or level"),
    ("missing header", "recognized Core ontology"),
    ("wrong root", "Invalid Core root"),
    ("extra root", "non-root Core concept"),
])
def test_export_refuses_a_broken_taxonomy(inputs, defect, message):
    core, lane = inputs
    bad = Graph() + core
    child, _ = next(core.subject_objects(SKOS.broader))
    scheme, = set(core.subjects(RDF.type, OWL.Ontology))
    root = next(core.objects(scheme, SKOS.hasTopConcept))
    if defect == "missing level":
        bad.remove((child, DS.taxonomyLevel, None))
    elif defect == "wrong scheme":
        bad.set((child, SKOS.inScheme, DS.otherScheme))
    elif defect == "missing header":
        bad.remove((scheme, RDF.type, OWL.Ontology))
    elif defect == "wrong root":
        bad.set((root, SKOS.topConceptOf, DS.otherScheme))
    else:
        bad.add((scheme, SKOS.hasTopConcept, child))
    with pytest.raises(ValueError, match=message):
        build_map(bad, lane, LANE_CODES)


@pytest.mark.parametrize("lexical", ["true", "1"])
def test_export_excludes_deprecated_concepts(inputs, lexical):
    core, lane = inputs
    bad = Graph() + core
    leaf = next(node for node in core.subjects(SKOS.broader, None)
                if (None, SKOS.broader, node) not in core and (node, DS.officeLane, None) not in lane)
    bad.add((leaf, OWL.deprecated, Literal(lexical, datatype=BOOLEAN, normalize=False)))
    ids = {row["iri"] for row, _ in placements(build_map(bad, lane, LANE_CODES))}
    assert str(leaf) not in ids


@pytest.mark.parametrize(("predicate", "value"), [
    (SKOS.notation, Literal("fake_office")),
    (OWL.deprecated, Literal("1", datatype=BOOLEAN, normalize=False)),
    (SKOS.topConceptOf, DS.otherScheme),
])
def test_export_refuses_an_invalid_declared_lane(inputs, predicate, value):
    core, lane = inputs
    bad = Graph() + lane
    office = next(lane.objects(None, DS.officeLane))
    bad.set((office, predicate, value))
    with pytest.raises(ValueError, match="Invalid approved office lane or code"):
        build_map(core, bad, LANE_CODES)


@pytest.mark.parametrize(("defect", "message"), [
    ("extra ontology header", "recognized Core ontology"),
    ("reverse root only", "root outside the active hierarchy"),
    ("retired reverse root", "root outside the active hierarchy"),
    ("retired forward root", "root outside the active hierarchy"),
    ("retired parent", "requires one direct parent"),
    ("retired placement", "Unresolved office lane placement"),
    ("invalid deprecation", "Invalid deprecation flag"),
    ("root with a parent", "Invalid Core root"),
    ("multiple parents", "requires one direct parent"),
    ("level jump", "requires one direct parent"),
])
def test_export_refuses_an_inconsistent_core_contract(inputs, defect, message):
    original, lane = inputs
    core = Graph() + original
    scheme, = set(core.subjects(RDF.type, OWL.Ontology))
    root = next(core.objects(scheme, SKOS.hasTopConcept))
    child, parent = next(core.subject_objects(SKOS.broader))
    retired = DS["process/DSBP-P-999999"]
    if defect == "extra ontology header":
        core.add((DS.foreignOntology, RDF.type, OWL.Ontology))
    elif defect == "reverse root only":
        core.add((DS.foreignConcept, SKOS.topConceptOf, scheme))
    elif defect in {"retired reverse root", "retired forward root"}:
        core.add((retired, OWL.deprecated, Literal(True)))
        core.add((retired, SKOS.topConceptOf, scheme))
        core.add((retired, SKOS.inScheme, scheme))
        if defect == "retired forward root":
            core.add((scheme, SKOS.hasTopConcept, retired))
    elif defect == "retired parent":
        nonroot_parent = next(parent for parent in core.objects(None, SKOS.broader)
                              if (parent, SKOS.broader, None) in core
                              and (parent, DS.officeLane, None) not in lane)
        core.add((nonroot_parent, OWL.deprecated, Literal(True)))
    elif defect == "retired placement":
        process = next(lane.subjects(DS.officeLane, None))
        core.add((process, OWL.deprecated, Literal(True)))
    elif defect == "invalid deprecation":
        core.add((child, OWL.deprecated, Literal("true")))
    elif defect == "root with a parent":
        core.add((root, SKOS.broader, child))
    elif defect == "multiple parents":
        core.add((child, SKOS.broader, DS.foreignConcept))
    else:
        core.set((child, DS.taxonomyLevel, Literal(int(core.value(parent, DS.taxonomyLevel)) + 2)))
    with pytest.raises(ValueError, match=message):
        build_map(core, lane, LANE_CODES)


@pytest.mark.parametrize(("defect", "message"), [
    ("extra reverse root", "root outside its approved members"),
    ("missing header", "Expected the Lane ontology"),
    ("missing top concept", "does not match the approved office lane list"),
    ("multiple placements", "Expected one office lane"),
    ("unknown process", "Unresolved office lane placement"),
])
def test_export_refuses_an_inconsistent_lane_contract(inputs, defect, message):
    core, original = inputs
    lane = Graph() + original
    process, office = next(lane.subject_objects(DS.officeLane))
    if defect == "extra reverse root":
        lane.add((DS.foreignConcept, SKOS.topConceptOf, DS.OfficeLanes))
    elif defect == "missing header":
        lane.remove((DS["modules/lane"], RDF.type, OWL.Ontology))
    elif defect == "missing top concept":
        lane.remove((DS.OfficeLanes, SKOS.hasTopConcept, office))
    elif defect == "multiple placements":
        lane.add((process, DS.officeLane, DS["lane/unknown"]))
    else:
        lane.add((DS.foreignConcept, DS.officeLane, office))
    with pytest.raises(ValueError, match=message):
        build_map(core, lane, LANE_CODES)


def test_export_accepts_the_staged_core_header(tmp_path):
    ontology = tmp_path / "ontology"
    out = tmp_path / "output"
    working = ROOT / "ontology/core/core.ttl"
    (ontology / "core").mkdir(parents=True)
    (ontology / "lane").mkdir()
    copyfile(ROOT / "ontology/lane/lane.ttl", ontology / "lane/lane.ttl")
    stage = ROOT / "batches/B70-core-release-shapes/stage_core.py"
    subprocess.run([sys.executable, str(stage), "--input", str(working),
                    "--out", str(ontology / "core/core.ttl")], check=True)
    subprocess.run([sys.executable, str(AUTHORITY / "build_process_map.py"),
                    "--ontology-root", str(ontology), "--out-dir", str(out)], check=True)
    assert (out / FILENAME).read_bytes() == (AUTHORITY / FILENAME).read_bytes()
