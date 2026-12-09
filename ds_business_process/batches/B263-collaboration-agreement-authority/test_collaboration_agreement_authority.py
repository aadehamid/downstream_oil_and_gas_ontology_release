"""Check the two reviewed scope notes and detect a regression in either."""

import json
from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Literal, URIRef
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(
    str(HERE.parent / "B262-research-partner-scope/test_research_partner_scope.py")
)
RELEASE_FILES = HISTORY["B262_FILES"]
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))


def test_build_reproduces_current_core(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in RELEASE_FILES.items()}
    parameters = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**parameters), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name


def test_collaboration_agreement_scopes_detect_either_old_note():
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    core = prepare(Graph().parse(PROJECT / "ontology/core/core.ttl"))
    assert set(core.subjects(SKOS.broader, BUILD["PARENT"])) == BUILD["CHILDREN"]
    regression = PROJECT / "regression"
    names = ["q128-research-partner-authority", "q129-collaboration-agreement-authority"]
    assert competency_questions(core, regression / "queries", regression / "answers", names) == []
    rows = json.loads((HERE / "scope-notes.json").read_text(encoding="utf-8"))
    for row in rows:
        broken = Graph() + core
        broken.set((URIRef(row["process"]), SKOS.scopeNote, Literal(row["current_scope_note"], lang="en")))
        failure, = competency_questions(broken, regression / "queries", regression / "answers", names)
        assert "q129-collaboration-agreement-authority" in failure and "1 missing, 1 not expected" in failure
