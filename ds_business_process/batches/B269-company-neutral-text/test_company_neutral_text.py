"""Check that the published graphs name none of the predecessor's tools, teams or companies, and that V5 applies the
company-terms register of the release line a build was made for."""

from pathlib import Path
import re
import runpy
import subprocess
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.compare import graph_diff, to_isomorphic
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation import dsbp_checks
from ds_business_process.validation.dsbp_checks import company_neutral
from ds_business_process.validation.replay_structural_annotations import INPUTS, predecessor_outputs, replay

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
REPO = PROJECT.parent
HISTORY = runpy.run_path(str(HERE.parent / "B268-core-source-identity/test_core_source_identity.py"))
B269_FILES = HISTORY["B268_FILES"]
AT_REVISION = HISTORY["AT_REVISION"]
BEFORE = HISTORY["B268_REVISION"]
B269_REVISION = "0815569dcaaaef9c8d7d6ed31df00a5b3dd1d5dc"
BUILD = runpy.run_path(str(HERE / "build_candidate.py"))
RULES = BUILD["read_rules"]()
MODULES = ("kpi", "lane", "market-data", "organization", "party", "system", "transport-mode", "value-stream")
DSBP = "https://w3id.org/ds-bp/ontology/"


def revision_graph(relative, revision=BEFORE):
    data = subprocess.check_output(["git", "show", f"{revision}:ds_business_process/{relative}"], cwd=REPO)
    return Graph().parse(data=data, format="turtle")


def test_build_reproduces_the_reviewed_revision_outputs(tmp_path):
    outputs = {flag: tmp_path / path.name for flag, path in B269_FILES.items()}
    parameters = {flag.removeprefix("--").replace("-", "_"): path for flag, path in outputs.items()}
    BUILD["WRITER"]["write_outputs"](BUILD["build"](), SimpleNamespace(**parameters), canonical_end=True)
    for flag, path in outputs.items():
        assert path.read_bytes() == AT_REVISION(B269_REVISION, B269_FILES[flag]), path.name


def test_core_changes_only_literal_wording():
    _, gone, added = graph_diff(to_isomorphic(revision_graph("ontology/core/core.ttl")),
                                to_isomorphic(revision_graph("ontology/core/core.ttl", B269_REVISION)))
    # Beyond wording, an example that quotes a filing without naming the company now cites the filing.
    cited = {(URIRef(row["subject"]), DCTERMS.source, URIRef(row["source"])) for row in RULES["sources"]}
    assert cited and cited <= set(added)
    added = added - cited
    assert gone and added
    assert {(s, p) for s, p, _ in gone} == {(s, p) for s, p, _ in added}
    assert all(isinstance(value, Literal) for _, _, value in gone | added)


VENDOR_PAGES = {URIRef("https://www.aveva.com/en/products/aveva-pi-system/"),
                URIRef("https://lexisnexisrisk.com/en-us/business-services/products/bridger-insight-xg")}


@pytest.mark.parametrize("module", MODULES)
def test_module_changes_only_literal_wording(module):
    relative = f"ontology/{module}/{module}.ttl"
    _, gone, added = graph_diff(to_isomorphic(revision_graph(relative)),
                                to_isomorphic(revision_graph(relative, B269_REVISION)))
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
    names = rewritten_company_names()
    for subject, value in graph.subject_objects(SKOS.example):
        assert not [name for name in names if name in str(value)], subject
    for module_name, module_names in MODULE_NAMES.items():
        if module == module_name:
            for subject, predicate, value in graph:
                if isinstance(value, Literal) and subject not in dsbp_checks._cited_sources(graph):
                    assert not [name for name in module_names if name in str(value)], (subject, predicate)


# The companies and suppliers whose names B269 took out of the published text. The Core examples give them in
# core-literals.json; the module names are checked against the patches that removed them.
MODULE_NAMES = {"market-data": ("Delek US Holdings", "CVR Energy", "Marathon Petroleum Corporation", "Big Spring"),
                "party": ("World Fuel", "Oracle", "CHS", "West Shore")}


def rewritten_company_names():
    names = set()
    for row in RULES["exact"]:
        name = re.match(r"(.+?)'s FY2025 Form 10-K", row["before"]).group(1)
        assert name not in row["after"]
        names.add(name.removesuffix(" Corporation").removesuffix(", Inc.").removesuffix(" Inc."))
    for module, module_names in MODULE_NAMES.items():
        patch = (HERE / f"{module}-reviewed-edits.patch").read_text(encoding="utf-8").splitlines()
        removed = "\n".join(line for line in patch if line.startswith("-") and not line.startswith("---"))
        kept = "\n".join(line for line in patch if line.startswith("+") and not line.startswith("+++"))
        for name in module_names:
            assert name in removed and name not in kept, (module, name)
        names.update(module_names)
    return names


def test_rewritten_company_names_cover_the_filers_and_suppliers():
    assert {"MPLX LP", "MPC", "HF Sinclair", "PBF Energy", "Valero Energy", "CVR Energy", "Par Pacific Holdings",
            "World Fuel", "Oracle", "CHS", "West Shore"} <= rewritten_company_names()


def test_quoted_filings_stay_traceable():
    graph = Graph().parse(PROJECT / "ontology/core/core.ttl")
    for row in RULES["sources"]:
        assert (URIRef(row["subject"]), DCTERMS.source, URIRef(row["source"])) in graph
    for row in RULES["exact"]:
        subject = URIRef(row["subject"])
        addresses = re.findall(r"FY2025 Form 10-K at (\S+) \(", row["after"])
        sources = set(graph.objects(subject, DCTERMS.source))
        if addresses:
            assert URIRef(addresses[0]) in sources, subject
        else:
            assert len([s for s in sources if "10-K" in str(graph.value(s, DCTERMS.title))]) == 1, subject


def test_organization_replay_reproduces_the_working_files():
    for path, content in replay("organization", *predecessor_outputs("organization")).items():
        assert (PROJECT / path).read_bytes() == content, path


@pytest.mark.parametrize(("question", "subject"), [
    ("q102-market-sensing", "DSBP-P-000495"),
    ("q110-enterprise-tax-handoffs", "DSBP-P-000655"),
])
def test_working_core_answers_the_rewritten_scope_notes(question, subject):
    prepare = runpy.run_path(str(HERE.parent / "B268-core-source-identity/release_identity.py"))["stage_history"]
    regression = PROJECT / "regression"
    core = Graph().parse(PROJECT / "ontology/core/core.ttl")
    assert dsbp_checks.competency_questions(prepare(core), regression / "queries", regression / "answers",
                                            [question]) == []
    # The answer records B269's wording: the scope note as it stood before B269 fails it.
    process = URIRef(DSBP + "process/" + subject)
    old = set(revision_graph("ontology/core/core.ttl").objects(process, SKOS.scopeNote))
    new = set(core.objects(process, SKOS.scopeNote))
    assert old != new
    for value in new - old:
        core.remove((process, SKOS.scopeNote, value))
    for value in old - new:
        core.add((process, SKOS.scopeNote, value))
    fails = dsbp_checks.competency_questions(prepare(core), regression / "queries", regression / "answers", [question])
    assert [fail for fail in fails if question in fail]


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
    # Mixed case and other separators (DSBP-DEC-0429).
    ("Routes the result to the kpi store.", SKOS.scopeNote, "'KPI Store'"),
    ("Routes the result to the KPI store.", SKOS.scopeNote, "'KPI Store'"),
    ("Routes the result to the KPI-Store.", SKOS.scopeNote, "'KPI Store'"),
    ("Routes the result to the KPI_Store.", SKOS.scopeNote, "'KPI Store'"),
    ("Routes the result to the KPI\u00a0Store.", SKOS.scopeNote, "'KPI Store'"),
    ("Routes the result to the KPI  Store.", SKOS.scopeNote, "'KPI Store'"),
    ("Mpc's FY2025 Form 10-K describes it.", SKOS.example, "'MPC'"),
    ("mplx's FY2025 Form 10-K describes it.", SKOS.example, "'MPLX'"),
    ("Owned by the data-governance_workstream.", SKOS.scopeNote, "'Data Governance workstream'"),
    # The predecessor's acquired companies, former brands and subsidiaries (DSBP-DEC-0429).
    ("Tesoro's FY2016 Form 10-K describes it.", SKOS.example, "'Tesoro'"),
    ("Andeavor's terminals load it.", SKOS.example, "'Andeavor'"),
    ("Speedway's stores sell it.", SKOS.example, "'Speedway'"),
    ("Sold under the Arco brand.", SKOS.example, "'ARCO'"),
    ("The mcts trading desk buys it.", SKOS.example, "'MCTS'"),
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


def test_v5_keeps_exact_separators_for_release_1_0_0():
    graph = Graph()
    graph.add((URIRef(DSBP + "process/DSBP-P-999999"), SKOS.scopeNote, Literal("Planned in Planning-DB.", lang="en")))
    assert any("'Planning DB'" in fail for fail in company_neutral(graph))
    assert company_neutral(graph, register="1.0.0") == []


def test_party_fixture_check_takes_the_register(tmp_path, capsys):
    party, migration = PROJECT / "ontology/party", PROJECT / "migration"
    examples = Graph().parse(party / "examples.ttl")
    examples.add((URIRef("https://example.org/dsbp/party/jobber-co"), SKOS.example,
                  Literal("Tesoro's former jobber.", lang="en")))
    fixture = tmp_path / "examples.ttl"
    examples.serialize(fixture, format="turtle")
    arguments = ["--module", "party", "--candidate", str(party / "party.ttl"),
                 "--map", str(migration / "core-process-map.csv"), "--term-map", str(migration / "party-term-map.csv"),
                 "--approved", str(migration / "party-approved.txt"), "--shapes", str(party / "party-shapes.ttl"),
                 "--queries", str(PROJECT / "regression/queries"), "--answers", str(PROJECT / "regression/answers"),
                 "--query-fixture", str(fixture), "--skip", "V1", "V2", "V3", "V6", "V7", "V8"]
    assert dsbp_checks.main([*arguments, "--company-terms-register", "1.0.0"]) == 0
    capsys.readouterr()
    assert dsbp_checks.main(arguments) == 1
    assert "V4: V5:" in capsys.readouterr().out


def test_migrated_text_audit_applies_the_newest_register():
    scan = runpy.run_path(str(PROJECT / "batches/B66-release-file-map/build_files_map.py"))["migrated_text_scan"]()
    graph = b'<urn:s> <http://www.w3.org/2004/02/skos/core#example> "Marathon" .'
    assert scan("ontology.ttl", graph)["company_terms"] == 1
    assert scan("guide.md", b"Results go to the KPI-Store.")["company_terms"] == 1
    for guide in ("README.md", "HOW-TO-UPDATE.md"):
        assert scan(guide, (PROJECT / guide).read_bytes())["company_terms"] == 0, guide
