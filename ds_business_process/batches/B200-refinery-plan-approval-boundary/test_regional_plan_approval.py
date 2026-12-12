"""Verify the approved clause scope and the current Core build replay."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
CORE_OUTPUTS = HISTORY["CORE_OUTPUTS"]
B200_COMMIT = "ac3a0d8adb5325d0ff44521a8d8dc80798eab19c"


def test_only_the_five_reviewed_scope_notes_change():
    baseline = Graph().parse(data=subprocess.check_output(
        ["git", "--no-replace-objects", "show", "4707cec42ebbd30ee46e585ed54b2eb6818a492a:ds_business_process/ontology/core/core.ttl"],
        cwd=PROJECT.parent,
    ), format="turtle")
    trial = Graph() + baseline
    BUILDER["apply_scope"](trial)
    applied = Graph().parse(data=b200_output(CORE_OUTPUTS["--out"]), format="turtle")
    assert isomorphic(applied, trial)
    expected = {URIRef("https://w3id.org/ds-bp/ontology/process/DSBP-P-" + code)
                for code in ("000128", "000147", "000149", "000154", "000155")}
    for delta in (trial - baseline, baseline - trial):
        assert len(delta) == len(expected)
        assert {subject for subject, _, _ in delta} == expected
        assert {predicate for _, predicate, _ in delta} == {SKOS.scopeNote}


def b200_output(path):
    relative_path = path.relative_to(PROJECT.parent)
    return subprocess.check_output(
        ["git", "--no-replace-objects", "show", f"{B200_COMMIT}:{relative_path.as_posix()}"], cwd=PROJECT.parent,
    )


def test_historical_core_is_reproduced_by_the_batch_builder(tmp_path):
    outputs = {option: tmp_path / path.name for option, path in CORE_OUTPUTS.items()}
    args = [part for option, path in outputs.items() for part in (option, str(path))]
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), *args], check=True)
    for option, built in outputs.items():
        assert built.read_bytes() == b200_output(CORE_OUTPUTS[option]), built.name
