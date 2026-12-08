"""Check the exact incident update scope and the boundaries that it preserves."""

from pathlib import Path
import runpy

from rdflib import Literal
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography

HERE = Path(__file__).resolve().parent
BUILDER = runpy.run_path(str(HERE / "build_candidate.py"))
HISTORY = runpy.run_path(str(HERE.parent / "B161-external-affairs/test_external_affairs.py"))
RELEASE_FILES = HISTORY["CORE_OUTPUTS"]


def test_public_incident_updates_preserve_the_existing_process_and_reporting():
    previous, _, previous_approvals, _, _, facts, *_ = BUILDER["PREVIOUS"]["build"]()
    BUILDER["prune_archived_stubs"](BUILDER["read_map"](BUILDER["ARCHIVE_MAP"]), facts,
                                    BUILDER["load"](BUILDER["BASELINE_CORE"]), previous)
    graph, _, approvals, *_ = BUILDER["build"]()
    term = BUILDER["TERM"]
    process = BUILDER["PROCESS"]
    old_scope = previous.value(term, SKOS.scopeNote, any=False)
    updated_scope = (
        str(old_scope).removesuffix("This scope leaves public incident updates for a separate decision.")
        + "Prepare and issue approved public status updates about incidents and recovery using information confirmed "
        "by the responsible functions. Emergency warnings, incident command and statutory filings follow their "
        "assigned authorities and processes."
    )
    assert set(previous - graph) == {(term, SKOS.scopeNote, old_scope)}
    assert set(graph.objects(term, SKOS.scopeNote)) == {Literal(updated_scope, lang="en")}
    assert set(graph.objects(term, SKOS.definition)) == set(previous.objects(term, SKOS.definition))
    assert set(graph.objects(term, SKOS.broader)) == {process["DSBP-P-000681"]}
    assert not list(graph.subjects(SKOS.broader, term))

    for boundary in (process["DSBP-P-000731"], process["DSBP-P-000715"]):
        assert set(graph.predicate_objects(boundary)) == set(previous.predicate_objects(boundary))

    citations = set(graph.objects(term, DCTERMS.source))
    new_citations = citations - set(previous.objects(term, DCTERMS.source))
    assert len(citations) == 7 and len(new_citations) == 3
    assert approvals - previous_approvals == set(map(str, new_citations))
    for citation in new_citations:
        require_public_bibliography(graph, citation)


def test_chain_reproduces_the_reviewed_and_current_outputs(tmp_path):
    HISTORY["check_core_outputs"](
        HERE / "build_candidate.py",
        RELEASE_FILES,
        tmp_path,
        expected_commit="7b0a3a1136ffb00c45cc6069b78e8d465348c156",
        check_current=True,
    )
