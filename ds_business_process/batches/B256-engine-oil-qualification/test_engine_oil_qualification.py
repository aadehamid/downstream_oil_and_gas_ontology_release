"""Replay Core and check the two sides of the engine-oil qualification boundary."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(str(HERE.parent / "B255-evidence-property-definitions/test_evidence_property_definitions.py"))
B256_FILES = HISTORY["B255_FILES"]
QUALIFICATION_REVISION = "576ed837ddfbcbc96c327b7433046e1ba912f1ba"
AT_REVISION = HISTORY["AT_REVISION"]


def replay_snapshot(revision, path):
    """Apply the public citation's current edition wording to a historical replay expectation."""
    data = AT_REVISION(revision, path)
    if path.name != "core.ttl":
        return data
    old = (b'dcterms:hasVersion "Issue ' + b'26, sections 6, 7 and 8"@en')
    new = b'dcterms:hasVersion "26th issue, sections 6, 7 and 8"@en'
    assert data.count(old) == 1
    return data.replace(old, new, 1)
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")


def test_build_reproduces_the_engine_oil_qualification_snapshot(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    outputs = {flag: tmp_path / path.name for flag, path in B256_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == replay_snapshot(QUALIFICATION_REVISION, B256_FILES[flag]), path.name


def test_query_requires_qualification_and_change_authority():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    query = (PROJECT / "regression/queries/q125-engine-oil-qualification.rq").read_text()
    row, = graph.query(query)
    assert (row.development, row.change) == (PROCESS["DSBP-P-000503"], PROCESS["DSBP-P-000504"])
    assert str(row.developmentScope) == (HERE / "development-scope.txt").read_text().strip()
    assert str(row.changeScope) == (HERE / "change-scope.txt").read_text().strip()
    statement = (row.change, SKOS.scopeNote, row.changeScope)
    graph.remove(statement)
    assert list(graph.query(query)) == []
    graph.add(statement)
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    general = next(
        note for note in graph.objects(row.development, SKOS.scopeNote)
        if builder["REVIEWED_EXCLUSION"] in str(note)
    )
    former = str(general).replace(builder["REVIEWED_EXCLUSION"], builder["FORMER_EXCLUSION"])
    graph.remove((row.development, SKOS.scopeNote, general))
    graph.add((row.development, SKOS.scopeNote, Literal(former, lang="en")))
    assert list(graph.query(query)) == []
