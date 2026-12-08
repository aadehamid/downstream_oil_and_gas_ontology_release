"""Verify the approved IT scopes and the reproducible Core outputs."""

from pathlib import Path
import runpy
import subprocess

from rdflib import Namespace
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]
DS = Namespace("https://w3id.org/ds-bp/ontology/")
PROCESS = BUILDER["PROCESS"]
CYBER = PROCESS["DSBP-P-000785"]


def test_it_delivery_and_support_preserve_the_existing_authorities():
    previous, *_ = BUILDER["PREVIOUS"]["build"]()
    graph, _, approved, *_ = BUILDER["build"]()
    parent = BUILDER["PARENT"]
    delivery, support = (PROCESS[identifier] for identifier in BUILDER["ADDITIONS"])
    assert set(previous) <= set(graph)
    assert set(graph.subjects(SKOS.broader, parent)) == set(previous.subjects(SKOS.broader, parent)) | {delivery, support}
    for protected in (parent, CYBER, PROCESS["DSBP-P-000665"]):
        assert set(graph.predicate_objects(protected)) == set(previous.predicate_objects(protected))

    definitions = {
        delivery: "Design, build, test and transition IT solutions and changes into supported operation under the applicable release controls.",
        support: "Monitor live service performance and reliability. Respond to service requests, resolve or refer service problems and restore service under the applicable support arrangements.",
    }
    evidence = set()
    for term, definition in definitions.items():
        assert str(graph.value(term, SKOS.definition, any=False)) == definition
        assert graph.value(term, SKOS.notation, any=False).toPython() in approved
        assert set(graph.objects(term, SKOS.broader)) == {parent}
        assert graph.value(term, DS.taxonomyLevel, any=False).toPython() == 2
        citations = set(graph.objects(term, DCTERMS.source))
        assert len(citations) == 4
        for citation in citations:
            require_public_bibliography(graph, citation)
        evidence.update(citations)

    assert {subject for subject, _, _ in graph - previous} == {delivery, support} | evidence
    scope = str(graph.value(delivery, SKOS.scopeNote, any=False))
    assert "assigned deployment approval and release controls" in scope
    assert "Procurement and contracting stay with the assigned purchasing processes." in scope
    assert "Data governance retains policy and stewardship." in scope
    scope = str(graph.value(support, SKOS.scopeNote, any=False))
    assert "including after emergency service restoration" in scope
    assert "Manage Cybersecurity Risk retains specialist investigation and response." in scope
    assert "Engineering and operations retain authority over physical plant changes." in scope


def test_chain_reproduces_working_core_and_migration_outputs(tmp_path):
    expected_commit = "b2c9e5292e800ed396cb6817fd0970cc676a1522"
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit=expected_commit,
    )
    repo = HERE.parents[2]
    for path in RELEASE_FILES.values():
        revision = f"{expected_commit}:{path.relative_to(repo).as_posix()}"
        assert path.read_bytes() == subprocess.check_output(
            ["git", "-C", str(repo), "show", revision]
        )
