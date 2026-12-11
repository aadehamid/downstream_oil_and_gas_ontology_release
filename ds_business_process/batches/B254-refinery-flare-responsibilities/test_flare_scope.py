"""Verify the reviewed flare responsibilities and the current Core replay."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B253-wastewater-treatment-scope/test_wastewater_treatment_scope.py"))
B254_FILES = HISTORY["B253_FILES"]
FLARE_REVISION = "8a5974eedf1404ecbbb531fdadefd1447c82daff"
AT_REVISION = HISTORY["AT_REVISION"]
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")


def test_build_reproduces_the_flare_snapshot_and_retains_us_scope(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    graph = result[0]
    outputs = {flag: tmp_path / path.name for flag, path in B254_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(FLARE_REVISION, B254_FILES[flag]), path.name
    base_file = AT_REVISION(HISTORY["WASTEWATER_REVISION"], B254_FILES["--out"])
    predecessor = Graph().parse(data=base_file.decode(), format="turtle")
    emissions = PROCESS["DSBP-P-000730"]
    us_scopes = {
        note for note in predecessor.objects(emissions, SKOS.scopeNote)
        if str(note).startswith("United States application.")
    }
    assert len(us_scopes) == 1
    assert us_scopes <= set(graph.objects(emissions, SKOS.scopeNote))


def test_query_requires_all_three_responsibilities():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q124-refinery-flare-responsibilities.rq").read_text(encoding="utf-8")
    row, = graph.query(query)
    assert [row.emissions, row.unit, row.reporting] == [
        PROCESS["DSBP-P-000730"], PROCESS["DSBP-P-000733"], PROCESS["DSBP-P-000715"]
    ]
    assert str(row.emissionsScope) == (HERE / "emissions-scope.txt").read_text(encoding="utf-8").strip()
    assert str(row.unitScope) == (HERE / "refining-scope.txt").read_text(encoding="utf-8").strip()
    for process, note in (
        (row.emissions, row.emissionsScope), (row.emissions, row.emissionsGeneralScope),
        (row.unit, row.unitScope), (row.reporting, row.reportingScope),
    ):
        statement = (process, SKOS.scopeNote, note)
        graph.remove(statement)
        assert list(graph.query(query)) == []
        graph.add(statement)
