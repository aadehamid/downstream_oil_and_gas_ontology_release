"""Check that the working Core carries the release identity and that staging it changes nothing else."""

from pathlib import Path
import runpy
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
HISTORY = runpy.run_path(
    str(HERE.parent / "B263-collaboration-agreement-authority/test_collaboration_agreement_authority.py")
)
B268_FILES = HISTORY["B263_FILES"]
B268_REVISION = "46e2996a228209f15a03e84a342641252ce7399d"
AT_REVISION = HISTORY["AT_REVISION"]
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))
STAGE = runpy.run_path(str(HERE.parent / "B70-core-release-shapes/stage_core.py"))


def test_build_reproduces_the_reviewed_revision_outputs(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B268_FILES.items()}
    parameters = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**parameters), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(B268_REVISION, B268_FILES[flag]), path.name


def test_working_core_has_the_release_identity():
    text = (PROJECT / "ontology/core/core.ttl").read_text(encoding="utf-8")
    assert "w3id.org/mpc" not in text
    assert "All rights reserved" not in text
    core = Graph().parse(data=text, format="turtle")
    header = BUILD["RELEASE_HEADER"]
    assert set(core.subjects(RDF.type, OWL.Ontology)) == {header}
    assert set(core.objects(header, DCTERMS.rights)) == {BUILD["WORKING_RIGHTS"]}
    assert set(core.objects(header, DCTERMS.creator)) == {BUILD["DECISION_OWNER"]}
    assert not any((header, p, None) in core for p in (OWL.versionIRI, OWL.priorVersion, OWL.versionInfo))
    processes = set(core.subjects(SKOS.inScheme, header))
    assert len(processes) > 600
    assert set(core.subjects(SKOS.topConceptOf, header)) == set(core.objects(header, SKOS.hasTopConcept)) != set()


def test_staging_the_working_core_changes_only_package_metadata():
    working = Graph().parse(PROJECT / "ontology/core/core.ttl")
    staged = STAGE["prepare_core"](working)
    apqc = STAGE["DSBP"]["source/apqc-pcf-7.2.2"]
    ranges = {(note, RDFS.range, RDF.langString) for note in STAGE["HISTORICAL_ANNOTATIONS"]}
    assert set(working) - set(staged) == {(BUILD["RELEASE_HEADER"], DCTERMS.rights, BUILD["WORKING_RIGHTS"]),
                                          (apqc, DCTERMS.issued, Literal("2025-05-30"))} | ranges
    assert set(staged) - set(working) == {(apqc, DCTERMS.issued, Literal("2025-05-30", datatype=XSD.date))}


def test_staging_refuses_the_predecessor_header():
    previous = Graph().parse(data=AT_REVISION(HISTORY["B263_REVISION"], B268_FILES["--out"]), format="turtle")
    with pytest.raises(ValueError, match="release header"):
        STAGE["prepare_core"](previous)
    BUILD["give_release_identity"](previous)
    assert isomorphic(STAGE["prepare_core"](previous), STAGE["prepare_core"](
        Graph().parse(data=AT_REVISION(B268_REVISION, B268_FILES["--out"]), format="turtle")))
