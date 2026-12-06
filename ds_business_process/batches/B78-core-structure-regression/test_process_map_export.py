import json
from pathlib import Path
import subprocess
import sys

import pytest
from rdflib import Graph, Literal
from rdflib.namespace import OWL, SKOS

ROOT = Path(__file__).resolve().parents[2]
AUTHORITY = ROOT / "process-authority"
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
    lane_codes = json.loads((AUTHORITY / "office_lanes.json").read_text(encoding="utf-8"))
    placed = list(placements(document))
    index = {row["id"]: (row, direct_parent) for row, direct_parent in placed}
    assert len(index) == len(placed)

    processes = {s for s in core.subjects(DS.taxonomyLevel, None)
                 if (s, OWL.deprecated, Literal(True)) not in core}
    assert set(index) == {str(core.value(process, SKOS.notation)) for process in processes}
    for process in processes:
        ident = str(core.value(process, SKOS.notation))
        row, direct_parent = index[ident]
        assert row["iri"] == str(process)
        assert row["name"] == str(core.value(process, SKOS.prefLabel))
        assert row["description"] == str(core.value(process, SKOS.definition))
        assert row["level"] == int(core.value(process, DS.taxonomyLevel))
        parent = core.value(process, SKOS.broader)
        assert direct_parent == (str(core.value(parent, SKOS.notation)) if parent is not None else None)
        office = lane.value(process, DS.officeLane)
        if office is None:
            assert "officeLane" not in row
        else:
            assert row["officeLane"] == str(lane.value(office, SKOS.notation))
            assert row["officeLane"] in lane_codes


def test_export_refuses_an_active_concept_with_a_missing_parent(inputs):
    core, lane = inputs
    bad = Graph() + core
    child, _ = next(core.subject_objects(SKOS.broader))
    bad.remove((child, SKOS.broader, None))
    with pytest.raises(ValueError, match="requires one direct parent"):
        build_map(bad, lane)


def test_export_refuses_a_lane_placement_to_an_unknown_concept(inputs):
    core, lane = inputs
    bad = Graph() + lane
    process, _ = next(lane.subject_objects(DS.officeLane))
    bad.set((process, DS.officeLane, DS["lane/unknown"]))
    with pytest.raises(ValueError, match="Unresolved office lane placement"):
        build_map(core, bad)
