"""Check that the predecessor's working history left the published graphs and that the migration records keep it."""

import csv
from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

import pytest
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import SKOS, XSD

from ds_business_process.validation.dsbp_checks import company_neutral
from ds_business_process.validation.replay_structural_annotations import INPUTS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
HISTORY = runpy.run_path(str(HERE.parent / "B269-company-neutral-text/test_company_neutral_text.py"))
B270_FILES = HISTORY["B269_FILES"]
AT_REVISION = HISTORY["AT_REVISION"]
BEFORE = HISTORY["B269_REVISION"]
# The last revision whose Core and module files B270 built, before B271 changed them.
B270_REVISION = "f967fefce57365db5a5d72f6c331d7a0eea5db02"
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))
MODULES = BUILD["MODULES"]
DSBP = "https://w3id.org/ds-bp/ontology/"


def revision_graph(relative, revision=BEFORE):
    data = subprocess.check_output(["git", "show", f"{revision}:ds_business_process/{relative}"], cwd=REPO)
    return Graph().parse(data=data, format="turtle")


def read_rows(name):
    with (PROJECT / "migration" / name).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def as_triple(row):
    return URIRef(row["subject"]), URIRef(row["property"]), Literal(row["value"], lang=row["language"] or None)


@pytest.fixture(scope="module")
def built():
    return BUILD["build_with_history"]()


def test_build_reproduces_the_reviewed_revision_and_its_history(built, tmp_path):
    result, removed = built
    outputs = {flag: tmp_path / path.name for flag, path in B270_FILES.items()}
    parameters = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](result, SimpleNamespace(**parameters), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(B270_REVISION, B270_FILES[flag]), path.name
    BUILD["write_history"](removed, tmp_path / "history.csv")
    assert (tmp_path / "history.csv").read_bytes() == (PROJECT / "migration/core-history-notes.csv").read_bytes()


def test_core_history_is_kept_before_it_leaves():
    before = revision_graph("ontology/core/core.ttl")
    current = revision_graph("ontology/core/core.ttl", B270_REVISION)
    kept = {as_triple(row) for row in read_rows("core-history-notes.csv")}
    assert len(kept) == len(read_rows("core-history-notes.csv"))
    for predicate in BUILD["HISTORY_PROPERTIES"]:
        assert not list(current.triples((None, predicate, None)))
        assert set(before.triples((None, predicate, None))) <= kept
    assert kept <= set(before)
    assert kept.isdisjoint(current)
    _, gone, added = graph_diff(to_isomorphic(before), to_isomorphic(current))
    assert set(gone) == kept
    assert {(s, p) for s, p, _ in added} <= {(s, p) for s, p, _ in gone}


def test_module_history_matches_its_writer(tmp_path):
    rows = BUILD["module_history"]()
    BUILD["write_module_history"](rows, tmp_path / "module-history.csv")
    assert (tmp_path / "module-history.csv").read_bytes() == (PROJECT / "migration/module-history-notes.csv").read_bytes()
    assert {row["module"] for row in read_rows("module-history-notes.csv")} == set(MODULES)


@pytest.mark.parametrize("value", [Literal("1.2"), Literal("2026-10-19", datatype=XSD.date), URIRef(DSBP + "x")])
def test_history_files_refuse_a_value_they_cannot_keep_whole(value):
    with pytest.raises(ValueError, match="language-tagged text only"):
        BUILD["history_row"](URIRef(DSBP + "OfficeLane"), SKOS.note, value)


def test_history_files_refuse_a_term_without_a_name():
    with pytest.raises(ValueError, match="named terms only"):
        BUILD["history_row"](BNode(), SKOS.note, Literal("A note.", lang="en"))


def test_a_build_that_stops_writes_nothing(tmp_path, monkeypatch):
    names = BUILD["main"].__globals__
    written = []

    def stop():
        raise ValueError("The history files keep language-tagged text only.")

    monkeypatch.setitem(names, "build_with_history", lambda: ("result", []))
    monkeypatch.setitem(names, "module_history", stop)
    monkeypatch.setitem(names["WRITER"], "write_outputs", lambda *args, **kwargs: written.append(args))
    outputs = [flag for flag in B270_FILES]
    argv = [part for flag in outputs for part in (flag, str(tmp_path / flag.removeprefix("--")))]
    with pytest.raises(ValueError, match="language-tagged"):
        BUILD["main"](argv, tmp_path / "core-history.csv", tmp_path / "module-history.csv")
    assert written == [] and list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("module", MODULES)
def test_module_notes_that_leave_are_kept(module):
    relative = f"ontology/{module}/{module}.ttl"
    _, gone, added = graph_diff(to_isomorphic(revision_graph(relative)),
                                to_isomorphic(revision_graph(relative, B270_REVISION)))
    kept = {as_triple(row) for row in read_rows("module-history-notes.csv") if row["module"] == module}
    # A rewritten literal is kept too, so its old text stays on record.
    assert kept and set(gone) == kept
    assert {(s, p) for s, p, _ in added} <= {(s, p) for s, p, _ in gone}
    assert all(isinstance(value, Literal) for _, _, value in gone | added)
    assert HERE.name in INPUTS[module]


@pytest.mark.parametrize("module", ("core", "kpi", "lane", "market-data", "organization", "party", "system",
                                    "transport-mode", "value-stream"))
def test_published_graphs_carry_no_predecessor_working_trace(module):
    assert company_neutral(Graph().parse(PROJECT / f"ontology/{module}/{module}.ttl")) == []


@pytest.mark.parametrize(("value", "finding"), [
    ("Formerly CM-1-3-3-5-2.", "'CM-1'"),
    ("Per RF 1.2.1.", "'RF 1.'"),
    ("1.2's intake review kept it.", "\"1.2's\""),
])
def test_v5_finds_the_predecessor_codes_from_release_1_0_1(value, finding):
    graph = Graph()
    graph.add((URIRef(DSBP + "process/DSBP-P-999999"), SKOS.editorialNote, Literal(value, lang="en")))
    assert any(finding in fail for fail in company_neutral(graph))
    assert company_neutral(graph, register="1.0.0") == []
