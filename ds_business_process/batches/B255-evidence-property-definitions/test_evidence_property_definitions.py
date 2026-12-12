"""Check the two definitions and preserve the declared property contracts."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Literal
from rdflib.compare import graph_diff
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
HISTORY = runpy.run_path(str(HERE.parent / "B254-refinery-flare-responsibilities/test_flare_scope.py"))
B255_FILES = HISTORY["B254_FILES"]
EVIDENCE_REVISION = "366a296f36e56a5e6dbc4111a971999f2a1b8dee"
AT_REVISION = HISTORY["AT_REVISION"]


def test_only_the_two_definitions_and_change_notes_differ(tmp_path):
    builder = runpy.run_path(str(HERE / "build_candidate.py"))
    result = builder["build"]()
    previous_core = HISTORY["AT_REVISION"](HISTORY["FLARE_REVISION"], B255_FILES["--out"])
    previous = Graph().parse(data=previous_core.decode(), format="turtle")
    _, removed, added = graph_diff(previous, result[0])

    expected_removed = set()
    expected_added = set()
    for row in builder["definitions"]():
        term = builder["TERMS"][row["term"]]
        expected_removed.add((term, SKOS.definition, Literal(row["old_definition"], lang="en")))
        expected_added.add((term, SKOS.definition, Literal(row["new_definition"], lang="en")))
        expected_added.add((term, SKOS.changeNote, builder["CHANGE"]))
    assert set(removed) == expected_removed
    assert set(added) == expected_added
    assert len(expected_removed) == 2

    outputs = {flag: tmp_path / path.name for flag, path in B255_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    builder["WRITER"]["write_outputs"](result, SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(EVIDENCE_REVISION, B255_FILES[flag]), path.name
