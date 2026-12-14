"""Check that the published graphs name none of the predecessor's tools, teams or companies, and that V5 applies the
company-terms register of the release line a build was made for."""

from pathlib import Path
import runpy
import subprocess
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation import dsbp_checks
from ds_business_process.validation.dsbp_checks import company_neutral
from ds_business_process.validation.replay_structural_annotations import INPUTS

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
HISTORY = runpy.run_path(str(HERE.parent / "B268-core-source-identity/test_core_source_identity.py"))
RELEASE_FILES = HISTORY["B268_FILES"]
AT_REVISION = HISTORY["AT_REVISION"]
BEFORE = HISTORY["B268_REVISION"]
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))
MODULES = ("kpi", "lane", "market-data", "organization", "party", "system", "transport-mode", "value-stream")
DSBP = "https://w3id.org/ds-bp/ontology/"


def revision_graph(relative, revision=BEFORE):
    data = subprocess.check_output(["git", "show", f"{revision}:ds_business_process/{relative}"], cwd=REPO)
    return Graph().parse(data=data, format="turtle")


def test_build_reproduces_current_core(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in RELEASE_FILES.items()}
    parameters = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**parameters), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == RELEASE_FILES[flag].read_bytes(), path.name


def test_core_changes_only_literal_wording():
    _, gone, added = graph_diff(to_isomorphic(revision_graph("ontology/core/core.ttl")),
                                to_isomorphic(Graph().parse(PROJECT / "ontology/core/core.ttl")))
    assert gone and added
    assert {(s, p) for s, p, _ in gone} == {(s, p) for s, p, _ in added}
    assert all(isinstance(value, Literal) for _, _, value in gone | added)


VENDOR_PAGES = {URIRef("https://www.aveva.com/en/products/aveva-pi-system/"),
                URIRef("https://lexisnexisrisk.com/en-us/business-services/products/bridger-insight-xg")}


@pytest.mark.parametrize("module", MODULES)
def test_module_changes_only_literal_wording(module):
    relative = f"ontology/{module}/{module}.ttl"
    _, gone, added = graph_diff(to_isomorphic(revision_graph(relative)),
                                to_isomorphic(Graph().parse(PROJECT / relative)))
    if module == "system":
        # The one change beyond wording: two capabilities trade a vendor's product page for an example of the work.
        records = {triple for triple in gone if triple[0] in VENDOR_PAGES}
        old_examples = {triple for triple in gone if triple[1] == SKOS.example}
        new_examples = {triple for triple in added if triple[1] == SKOS.example}
        assert {s for s, _, _ in records} == {o for _, _, o in old_examples} == VENDOR_PAGES
        assert {s for s, _, _ in old_examples} == {s for s, _, _ in new_examples} and len(new_examples) == 2
        assert all(isinstance(o, Literal) and o.language == "en" for _, _, o in new_examples)
        gone, added = gone - records - old_examples, added - new_examples
    assert gone and {(s, p) for s, p, _ in gone} == {(s, p) for s, p, _ in added}
    assert all(isinstance(value, Literal) for _, _, value in gone | added)


@pytest.mark.parametrize("module", ("core", *MODULES))
def test_published_graphs_name_no_predecessor_tool_or_company(module):
    graph = Graph().parse(PROJECT / f"ontology/{module}/{module}.ttl")
    assert company_neutral(graph) == []
    for subject, value in graph.subject_objects(SKOS.example):
        assert not any(name in str(value) for name in ("MPC", "MPLX", "Marathon", "Delek", "CVR", "Valero")), subject


@pytest.mark.parametrize("module", ("market-data", "transport-mode"))
def test_unreplayed_module_patch_reproduces_the_working_files(module, tmp_path):
    assert module not in INPUTS
    paths = [Path(f"ontology/{module}/{module}.ttl"), Path(f"ontology/{module}/manifest.json")]
    for path in paths:
        target = tmp_path / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(subprocess.check_output(
            ["git", "show", f"{BEFORE}:ds_business_process/{path.as_posix()}"], cwd=REPO))
    subprocess.run(["git", "-c", "core.autocrlf=false", "apply", "--whitespace=error-all",
                    str(HERE / f"{module}-reviewed-edits.patch")], cwd=tmp_path, check=True)
    for path in paths:
        assert (tmp_path / path).read_bytes() == (PROJECT / path).read_bytes(), path


@pytest.mark.parametrize(("value", "property_", "finding"), [
    ("Routes the result to the KPI Store.", SKOS.scopeNote, "'KPI Store'"),
    ("Owned by the Data Governance workstream.", SKOS.scopeNote, "'Data Governance workstream'"),
    ("MPC's FY2025 Form 10-K describes it.", SKOS.example, "'MPC'"),
    ("A data historian such as PI System.", SKOS.example, "'PI System'"),
    ("Screened in Bridger Insight XG.", SKOS.example, "'Bridger Insight'"),
])
def test_v5_applies_the_added_terms_from_release_1_0_1(value, property_, finding):
    graph = Graph()
    graph.add((URIRef(DSBP + "process/DSBP-P-999999"), property_, Literal(value, lang="en")))
    assert any(finding in fail for fail in company_neutral(graph))
    assert any(finding in fail for fail in company_neutral(graph, register="1.0.1"))
    if property_ != SKOS.example:
        assert company_neutral(graph, register="1.0.0") == []


def test_v5_names_the_register_it_applies():
    assert dsbp_checks.CURRENT_REGISTER == "1.0.1"
    assert dsbp_checks.REGISTERS["1.0.0"] == (dsbp_checks.TERMS,)
    with pytest.raises(ValueError, match="no company-terms register"):
        company_neutral(Graph(), register="0.9")


def test_v5_command_line_takes_the_register(tmp_path):
    candidate = tmp_path / "candidate.ttl"
    graph = Graph()
    graph.add((URIRef(DSBP + "process/DSBP-P-999999"), SKOS.scopeNote, Literal("Sent to the KPI Store.", lang="en")))
    graph.serialize(candidate, format="turtle")
    arguments = ["--candidate", str(candidate), "--map", str(PROJECT / "migration/core-process-map.csv"),
                 "--skip", "V1", "V2", "V3", "V4", "V6", "V7", "V8", "V9"]
    assert dsbp_checks.main(arguments) == 1
    assert dsbp_checks.main([*arguments, "--company-terms-register", "1.0.0"]) == 0


def test_v5_still_lets_a_cited_record_name_the_predecessor():
    graph = Graph()
    process, record = URIRef(DSBP + "process/DSBP-P-999999"), URIRef("https://www.sec.gov/example/mpc-10k.htm")
    graph.add((process, DCTERMS.source, record))
    graph.add((record, DCTERMS.publisher, Literal("Marathon Petroleum Corporation", lang="en")))
    graph.add((record, DCTERMS.title, Literal("MPLX LP Form 10-K", lang="en")))
    assert company_neutral(graph) == []
    graph.add((process, SKOS.example, Literal("A pipeline partnership's Form 10-K.", lang="en")))
    assert company_neutral(graph) == []


def test_v5_lets_no_cited_record_name_a_product():
    graph = Graph()
    process, record = URIRef(DSBP + "process/DSBP-P-999999"), URIRef("https://example.com/historian")
    graph.add((process, DCTERMS.source, record))
    graph.add((record, DCTERMS.title, Literal("PI System", lang="en")))
    assert any("'PI System'" in fail for fail in company_neutral(graph))
    assert company_neutral(graph, register="1.0.0") == []
