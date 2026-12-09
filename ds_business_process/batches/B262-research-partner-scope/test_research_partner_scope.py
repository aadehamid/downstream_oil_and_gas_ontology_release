"""Verify Core replay, the research authority boundary, and the open domain."""

from pathlib import Path
import runpy
from types import SimpleNamespace

from rdflib import Graph
from rdflib.namespace import SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(
    str(HERE.parent / "B261-canonical-fact-definitions/test_canonical_fact_definitions.py")
)
B262_FILES = HISTORY["B261_FILES"]
B262_REVISION = "938c466fe79d07e5fffa8c23436fda1d4677d0c6"
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))


def test_build_reproduces_current_core(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B262_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == HISTORY["AT_REVISION"](B262_REVISION, B262_FILES[flag]), path.name


def test_research_authority_scope_and_open_domain():
    path = PROJECT / "ontology/core/core.ttl"
    raw = Graph().parse(path)
    previous = Graph().parse(data=HISTORY["AT_REVISION"](HISTORY["B261_REVISION"], path), format="turtle")
    term = BUILD["TERM"]
    assert set(raw.objects(term, SKOS.note)) == set(previous.objects(term, SKOS.note))
    assert raw.value(term, SKOS.broader, any=False) == BUILD["PARENT"]
    scope = str(raw.value(term, SKOS.scopeNote, any=False))
    assert "assigned contractual authority" in scope
    assert "decisions on legal intellectual-property terms" in scope
    assert "defined provenance, permitted-use rights, confidentiality classification" in scope

    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    core = prepare(raw)
    regression = PROJECT / "regression"
    queries = ["q128-research-partner-authority"]
    assert competency_questions(core, regression / "queries", regression / "answers", queries) == []
    core.set((term, BUILD["TERMS"].businessDomain, BUILD["TERMS"]["business-domain/cross-functional"]))
    failure, = competency_questions(core, regression / "queries", regression / "answers", queries)
    assert failure.endswith("(1 missing, 0 not expected)")
