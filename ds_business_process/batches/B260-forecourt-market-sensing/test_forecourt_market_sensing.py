"""Verify the new citation and the existing Market Sensing scope."""

from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

from rdflib import Graph
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions, require_public_bibliography

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BEFORE_B269 = "46e2996a228209f15a03e84a342641252ce7399d"
HISTORY = runpy.run_path(
    str(HERE.parent / "B259-it-data-governance/test_it_data_governance.py")
)
B260_FILES = HISTORY["B259_FILES"]
replay_snapshot = HISTORY["replay_snapshot"]
AT_REVISION = HISTORY["AT_REVISION"]
B260_REVISION = "87ce43fa52b5380d9ac03bf0819933230c0a47aa"
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))


def test_build_reproduces_the_forecourt_snapshot(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B260_FILES.items()}
    arguments = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**arguments), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == replay_snapshot(B260_REVISION, B260_FILES[flag]), path.name


def test_forecourt_citation_preserves_market_sensing_boundaries(tmp_path):
    core_path = PROJECT / "ontology/core/core.ttl"
    previous = Graph().parse(data=HISTORY["AT_REVISION"](HISTORY["B259_REVISION"], core_path), format="turtle")
    core = Graph().parse(data=AT_REVISION(B260_REVISION, core_path), format="turtle")
    term = BUILD["TERM"]
    source, = set(core.objects(term, DCTERMS.source)) - set(previous.objects(term, DCTERMS.source))
    require_public_bibliography(core, source)
    assert "subsequent offer trials" in str(core.value(source, DCTERMS.description, any=False))
    assert not previous - core
    delta = core - previous
    assert set(delta.subjects()) == {term, source}
    assert set(delta.predicates(term)) == {DCTERMS.source, SKOS.changeNote}

    prepare = runpy.run_path(str(HERE.parent / "B268-core-source-identity/release_identity.py"))["stage_history"]
    regression = PROJECT / "regression"
    # B269 rewrote a scope note this answer quotes (DSBP-DEC-0427), so the B260 build is checked against the answer
    # recorded before it.
    answers = tmp_path / "answers"
    answers.mkdir()
    (answers / "q102-market-sensing.csv").write_bytes(subprocess.check_output(
        ["git", "show", f"{BEFORE_B269}:ds_business_process/regression/answers/q102-market-sensing.csv"],
        cwd=PROJECT.parent))
    assert competency_questions(
        prepare(core), regression / "queries", answers, ["q102-market-sensing"],
    ) == []
