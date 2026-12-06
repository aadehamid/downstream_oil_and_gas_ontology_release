import csv
import json
from pathlib import Path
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

    scheme = next(core.subjects(RDF.type, OWL.Ontology))
    processes = {s for s in core.subjects(SKOS.inScheme, scheme)
                 if not any(flag.toPython() is True for flag in core.objects(s, OWL.deprecated))}
    assert {row["iri"] for row in document} == {str(node) for node in core.objects(scheme, SKOS.hasTopConcept)}
    child_ids = {parent for _, parent in placed if parent is not None}
    with (ROOT / "regression/answers/q01a-children.csv").open(newline="", encoding="utf-8") as stream:
        expected = {tuple(row) for row in list(csv.reader(stream))[1:]}
    assert {(parent, row["id"]) for row, parent in placed if parent is not None} == expected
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
    scheme = next(core.subjects(RDF.type, OWL.Ontology))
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
