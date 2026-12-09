"""Replay the IT scope and check the separation of data and system responsibilities."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph, Literal
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(
    str(HERE.parent / "B258-petrochemical-feedstock-sourcing/test_petrochemical_feedstock_sourcing.py")
)
B259_FILES = HISTORY["B258_FILES"]
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))


def test_build_reproduces_current_core(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B259_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == B259_FILES[flag].read_bytes(), path.name


def test_data_governance_referral_and_it_children():
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    core = prepare(Graph().parse(PROJECT / "ontology/core/core.ttl"))
    area, before = BUILD["IT"], BUILD["BEFORE"]
    handoff = (HERE / "handoff.txt").read_text().strip()
    assert set(core.objects(area, SKOS.scopeNote)) == {Literal(f"{before} {handoff}", lang="en")}
    regression = PROJECT / "regression"
    queries = ["q127-it-data-governance-handoff", "q95-it-delivery-and-support"]
    assert competency_questions(core, regression / "queries", regression / "answers", queries) == []

    core.set((area, SKOS.scopeNote, before))
    failures = competency_questions(core, regression / "queries", regression / "answers", queries)
    failure, = failures
    assert "q127-it-data-governance-handoff.rq" in failure
    assert failure.endswith("(1 missing, 1 not expected)")
