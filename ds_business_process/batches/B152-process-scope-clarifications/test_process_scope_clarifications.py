"""Check the reviewed Core scope and reproducibility of all output files."""

from pathlib import Path
import runpy
import subprocess
import sys

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import competency_questions

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
PROCESSES = Namespace("https://w3id.org/ds-bp/ontology/process/")
LUBRICANTS = PROCESSES["DSBP-P-000712"]

RELEASE_FILES = {
    "--out": PROJECT / "ontology/core/core.ttl",
    "--map-out": PROJECT / "migration/core-process-map.csv",
    "--approved-out": PROJECT / "migration/core-approved.txt",
    "--term-map-out": PROJECT / "migration/core-term-map.csv",
    "--source-map-out": PROJECT / "migration/core-source-map.csv",
    "--fact-map-out": PROJECT / "migration/core-fact-map.csv",
    "--removals-out": PROJECT / "migration/core-removals.txt",
}

def test_q88_checks_sourcing_and_packaging_at_the_parent():
    graph = Graph().parse(RELEASE_FILES["--out"])
    prepare = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))["prepare_core"]
    regression = PROJECT / "regression"

    def replay():
        return competency_questions(prepare(graph), regression / "queries", regression / "answers",
                                    ["q88-lubricants-manufacturing"])

    assert len(set(graph.objects(LUBRICANTS, DCTERMS.source))) == 10
    assert replay() == []
    graph.set((LUBRICANTS, SKOS.scopeNote, Literal("Package all internally made products.", lang="en")))
    assert any("3 missing" in result for result in replay())


def test_core_and_migration_outputs_reproduce(tmp_path):
    outputs = {flag: tmp_path / source.name for flag, source in RELEASE_FILES.items()}
    cli = [arg for flag, path in outputs.items() for arg in (flag, str(path))]
    builder = HERE / "build_candidate.py"
    subprocess.run([sys.executable, str(builder), *cli], check=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name
