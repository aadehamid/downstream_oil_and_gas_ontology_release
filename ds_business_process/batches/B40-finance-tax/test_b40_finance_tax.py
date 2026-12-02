"""Tests for batch B40, the finance and tax additions (batch C5 of the balance sweep), written before the release files
were rebuilt (validation first, DSBP-DEC-0011).

* The six ready finance rows of the additions card are added, and only they: rows 4 to 8 and 10 of the balance sweep's
  combined table. Row 9, Plan Capital Spending, is near and waits. Each gets the next neutral ID of the range the
  integrator reserved, DSBP-P-000770 to 000779, in the file's order, and its label, definition, scope note, parent,
  level, notation, scheme, change note and at least one public source the core holds with an access date. An ID
  already used, or more additions than the range holds, is refused.
* The tax process is labelled "Manage Enterprise Taxes" (decision pack 7, X-1), and DSBP-P-000329 keeps "Manage
  Taxes". File Energy Statistics Reports sits under Finance, whose definition gains the clause for it (Part 9, E-Q1).
* The six transaction-tax processes are related both ways to Manage Enterprise Taxes, and no other skos:related link
  exists (T28, enabling H-6, option A). Operational Accounting gets Finance's own wording for its work (H-9). The three
  texts decision pack 7 names no longer name "EHS & Government Reporting".
* Nothing else changes: only the subjects on the approved list differ from the core below, the maps and the removals
  list are B43's, and the approved list is B43's plus this batch's processes and new sources.
* The script refuses an unknown parent, a wrong level, a label another concept has, a wording row whose label does not
  match, text not found exactly once, a changed definition with no source, an unknown source key, and a new source the
  core already holds.
* Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and the taxonomy gate holds with B28's list.
* The README, the decision row and BUILD-STATUS state the batch and its figures, computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B43's.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b40_build_candidate", HERE / "build_candidate.py")
b40 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b40)

IGNORE = frozenset({SKOS.notation})
V5 = 3
P = d.NEW_PROC + "DSBP-P-"
FINANCE, FPPM = "DSBP-P-000679", "DSBP-P-000687"
READY = {"E-F1": "Manage Treasury, Liquidity and Debt",
         "E-F2": "Report Financial Results and Maintain Internal Control",
         "E-F3": "Manage Enterprise Taxes",
         "E-F3a": "Manage Fuel Excise Taxes and Registrations",
         "E-R1": "File Energy Statistics Reports",
         "E-F4a": "Measure Financial Performance Against Plan"}
PARENTS = {"E-F1": FINANCE, "E-F2": FINANCE, "E-F3": FINANCE, "E-F3a": "E-F3", "E-R1": FINANCE, "E-F4a": FPPM}
TAX_LEAVES = ("000329", "000344", "000600", "000636", "000655", "000656")
OLD_NAME = "EHS & Government Reporting"
FIXED = ("000677", "000234", "000339")  # the three texts decision pack 7, Part 9 names
FINANCE_CLAUSE = "and file the statistical reports on its refinery operations that energy agencies require."


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def below():
    return b40.BELOW.build()


@pytest.fixture(scope="module")
def built():
    return b40.build()


def ids(table: list[dict]) -> dict[str, URIRef]:
    return {r["key"]: URIRef(d.NEW_PROC + r["id"]) for r in table}


def labelled(g: rdflib.Graph, label: str) -> list:
    return [s for s in g.subjects(SKOS.prefLabel, Literal(label, lang="en"))]


# The additions --------------------------------------------------------------------------------------------------------

def test_the_rows_are_the_six_ready_finance_rows(built):
    table = built[7]
    assert {r["key"]: r["label"] for r in table} == READY
    assert "E-F4b" not in {r["key"] for r in b40.read_expected()}
    assert not labelled(built[0], "Plan Capital Spending")


def test_the_ids_come_from_the_reserved_range_in_file_order(built):
    assert [r["id"] for r in built[7]] == [f"DSBP-P-{n:06d}" for n in range(770, 776)]


def test_an_id_already_used_or_a_full_range_is_refused(below):
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    with pytest.raises(ValueError, match="reserved range"):
        b40.minted(g, 11)
    g.add((URIRef(P + "000771"), RDF.type, SKOS.Concept))
    with pytest.raises(ValueError, match="DSBP-P-000771: already used"):
        b40.minted(g, 2)


def test_each_new_process_has_its_parent_level_and_statements(built):
    g, table = built[0], built[7]
    new = ids(table)
    for r in table:
        s = new[r["key"]]
        want = PARENTS[r["key"]]
        parent = new[want] if want in new else URIRef(d.NEW_PROC + want)
        assert g.value(s, SKOS.broader) == parent
        assert d.level(g, s) == d.level(g, parent) + 1
        assert [str(o) for o in g.objects(s, SKOS.prefLabel)] == [READY[r["key"]]]
        assert len(list(g.objects(s, SKOS.definition))) == 1
        assert len(list(g.objects(s, SKOS.scopeNote))) == 1
        assert [str(o) for o in g.objects(s, SKOS.notation)] == [r["id"]]
        assert set(g.objects(s, SKOS.inScheme)) == set(g.objects(parent, SKOS.inScheme)) != set()
        assert [str(o) for o in g.objects(s, SKOS.changeNote)] == [b40.ADDED]
        sources = list(g.objects(s, DCTERMS.source))
        assert sources and all(g.value(x, d.DSBP.accessDate) is not None for x in sources)


def test_the_levels_are_the_sweep_s(built):
    want = {r["key"]: int(r["expected_level"]) for r in b40.read_expected()}
    assert {r["key"]: r["level"] for r in built[7]} == want == {"E-F1": 2, "E-F2": 2, "E-F3": 2, "E-F3a": 3,
                                                                  "E-R1": 2, "E-F4a": 3}


def test_the_tax_process_is_manage_enterprise_taxes_and_000329_keeps_its_label(built):
    g = built[0]
    assert str(g.value(URIRef(P + "000329"), SKOS.prefLabel)) == "Manage Taxes"
    assert len(labelled(g, "Manage Enterprise Taxes")) == 1
    assert not labelled(g, "Manage Taxes")[1:]


def test_energy_statistics_sit_under_finance_and_finance_contains_them(built):
    g, new = built[0], ids(built[7])
    assert g.value(new["E-R1"], SKOS.broader) == URIRef(P + "000679")
    definition = str(g.value(URIRef(P + "000679"), SKOS.definition))
    assert definition.endswith(FINANCE_CLAUSE)
    assert "refinery operations" in str(g.value(new["E-R1"], SKOS.definition))
    assert URIRef("https://www.eia.gov/survey/form/eia_810/instructions.pdf") in set(
        g.objects(URIRef(P + "000679"), DCTERMS.source))


def test_the_new_sources_have_their_records(built):
    g = built[0]
    for r in b40.read_sources().values():
        iri = URIRef(r["url"])
        assert (iri, RDF.type, DCTERMS.BibliographicResource) in g
        assert str(g.value(iri, DCTERMS.title)) == r["title"]
        assert str(g.value(iri, d.DSBP.accessDate)) == r["access_date"]


def test_the_scope_notes_name_processes_that_exist(built):
    """Each name in the list is a process and is named by a batch text. The other way round, a name added to a note
    later and missing from the list, is not checked: the review has to catch it."""
    g = built[0]
    names = ("Settlements", "Perform Margining", "Manage Collateral", "Financial Planning and Performance Management",
             "Accounting", "Settlements & Accounting", "Operational Accounting", "Human Resources", "Manage Taxes",
             "Manage Tax Compliance", "Plan Budgets", "Develop Strategic Business Plan", "Perform Production Accounting",
             "Regulatory Reporting", "Finance", "Manage Enterprise Taxes", "File Energy Statistics Reports",
             "Report Financial Results and Maintain Internal Control", "Inventory Management")
    procs = d.processes(g)
    texts = " ".join([r["scope_note"] for r in b40.read_expected()] + [r["new"] for r in b40.read_wording()])
    for name in names:
        assert len([s for s in labelled(g, name) if s in procs]) == 1, name
        assert name in texts, f"{name} is named by no text of the batch; the list is stale"


# Links and wording ----------------------------------------------------------------------------------------------------

def test_the_six_tax_leaves_are_related_both_ways_to_the_enterprise_tax_process(built):
    g = built[0]
    tax = ids(built[7])["E-F3"]
    pairs = {(s, o) for s, o in g.subject_objects(SKOS.related)}
    want = {(tax, URIRef(P + n)) for n in TAX_LEAVES}
    assert pairs == want | {(o, s) for s, o in want}


def test_operational_accounting_gets_finance_s_wording(built):
    g = built[0]
    new = str(g.value(URIRef(P + "000632"), SKOS.definition))
    assert "ledger like capability" not in new
    assert new[0].isupper() and new[1:-1] in str(g.value(URIRef(P + "000679"), SKOS.definition))


def test_the_three_texts_no_longer_name_the_old_function(below, built):
    def texts(g, n):
        s = URIRef(P + n)
        return [str(o) for p in (SKOS.definition, SKOS.scopeNote) for o in g.objects(s, p)]
    for n in FIXED:
        assert any(OLD_NAME in x or "Government Reporting" in x for x in texts(below[0], n)), n
        assert not any("Government Reporting" in x for x in texts(built[0], n)), n


def remaining_mentions(g: rdflib.Graph) -> list[tuple[str, str]]:
    return sorted({(d.local_id(str(s)), d.local_id(str(p))) for s, p, o in g
                   if isinstance(o, Literal) and "Government Reporting" in str(o)})


def test_the_other_mentions_are_the_readme_s_pointer(built):
    """Decision pack 7 names three texts; the core has more. The README lists the rest for the integrator."""
    readme = (HERE / "README.md").read_text(encoding="utf-8")
    left = remaining_mentions(built[0])
    assert left
    for n, p in left:
        assert f"{n} ({p})" in readme, (n, p)


def test_every_changed_concept_has_the_revised_note(built):
    g = built[0]
    for r in b40.read_wording():
        assert Literal(b40.REVISED, lang="en") in set(g.objects(URIRef(d.NEW_PROC + r["id"]), SKOS.changeNote))


# Nothing else changes ---------------------------------------------------------------------------------------------------

def changed_names(built) -> set[str]:
    """What this batch changes or adds, as the approved list names it."""
    return {r["id"] for r in built[7]} | {r["id"] for r in b40.read_wording()} | {
        "DSBP-P-" + n for n in TAX_LEAVES} | {r["url"] for r in b40.read_sources().values()}


def test_only_the_batch_s_subjects_change(below, built):
    touched = {s for s, _, _ in set(below[0]) ^ set(built[0])}
    names = {d.local_id(str(s)) if str(s).startswith(d.NEW_PROC) else str(s) for s in touched}
    assert names == changed_names(built)
    for i in (1, 3, 4, 5, 6):
        assert built[i] == below[i], i


def test_the_approved_list_is_b43s_plus_the_batch_s_subjects(below, built):
    assert built[2] == below[2] | changed_names(built)


# Refusals ---------------------------------------------------------------------------------------------------------------

def rows_with(change: dict, index: int = 0) -> list[dict]:
    rows = b40.read_expected()
    rows[index] = {**rows[index], **change}
    return rows


def run(below, expected=None, wording=None, links=None, sources=None):
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    return b40.apply(g, expected if expected is not None else b40.read_expected(),
                     wording if wording is not None else b40.read_wording(),
                     links if links is not None else b40.read_links(),
                     sources if sources is not None else b40.read_sources())


@pytest.mark.parametrize("change, message", [
    ({"new_parent": "DSBP-P-999999"}, "not a process"),
    ({"new_parent": "NOPE"}, "neither a neutral ID"),
    ({"expected_level": "3"}, "at level 2"),
    ({"new_label": "Manage Taxes"}, "already a concept's"),
    ({"sources": "no-such-key"}, "neither a key"),
])
def test_a_bad_addition_is_refused(below, change, message):
    with pytest.raises(ValueError, match=message):
        run(below, expected=rows_with(change))


def test_a_row_with_no_source_is_refused(tmp_path):
    rows = b40.read_expected()
    path = tmp_path / "x.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows([{**rows[0], "sources": ""}])
    with pytest.raises(ValueError, match="at least one source"):
        b40.read_expected(path)


def test_a_wording_row_whose_label_or_text_does_not_match_is_refused(below):
    rows = b40.read_wording()
    with pytest.raises(ValueError, match="not 'Treasury'"):
        run(below, wording=[{**rows[0], "label": "Treasury"}])
    with pytest.raises(ValueError, match="exactly one place"):
        run(below, wording=[{**rows[0], "old": "words that are not there"}])


def test_a_replacement_whose_old_text_does_not_match_is_refused(below):
    row = next(r for r in b40.read_wording() if r["mode"] == "replace")
    with pytest.raises(ValueError, match="not the one text the row replaces"):
        run(below, wording=[{**row, "old": "a definition another batch wrote"}])


@pytest.mark.parametrize("change, message", [
    ({"mode": "append", "field": "definition", "old": ""}, "only a scope note is appended"),
    ({"mode": "append", "old": "some text"}, "names the text it replaces"),
    ({"mode": "replace", "old": ""}, "names the text it replaces"),
    ({"mode": "rewrite"}, "unknown field"),
])
def test_a_wording_row_with_a_bad_mode_is_refused(tmp_path, change, message):
    rows = b40.read_wording()
    path = tmp_path / "w.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows([{**rows[1], **change}])
    with pytest.raises(ValueError, match=message):
        b40.read_wording(path)


def test_a_duplicate_key_or_link_is_refused(tmp_path):
    rows = b40.read_expected()
    path = tmp_path / "x.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows([rows[0], {**rows[1], "key": rows[0]["key"]}])
    with pytest.raises(ValueError):
        b40.read_expected(path)
    links = b40.read_links()
    path = tmp_path / "l.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(links[0]))
        w.writeheader()
        w.writerows([links[0], {**links[0], "subject": links[0]["object"], "object": links[0]["subject"]}])
    with pytest.raises(ValueError, match="listed twice"):
        b40.read_links(path)


def test_a_link_to_an_unknown_process_or_one_already_in_the_core_is_refused(below):
    links = b40.read_links()
    with pytest.raises(ValueError):
        run(below, links=[{**links[0], "object": "DSBP-P-999999"}])
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    a, b = URIRef(d.NEW_PROC + links[0]["object"]), URIRef(P + "000344")
    g.add((a, SKOS.related, b))
    with pytest.raises(ValueError, match="already links them"):
        b40.link(g, [{**links[0], "subject": links[0]["object"], "object": "DSBP-P-000344"}], {})


def test_finance_contains_registration_and_disclosure_controls(built):
    g = built[0]
    finance = URIRef(P + "000679")
    definition = str(g.value(finance, SKOS.definition))
    assert "register for, report and pay the excise taxes it owes" in definition
    assert "maintain disclosure controls and procedures, and internal control over financial reporting" in definition
    assert URIRef("https://www.irs.gov/pub/irs-pdf/f637.pdf") in set(g.objects(finance, DCTERMS.source))


def test_a_changed_definition_with_no_source_is_refused(below):
    g = rdflib.Graph()
    for t in below[0]:
        g.add(t)
    s = URIRef(P + "000632")
    assert not list(g.objects(s, DCTERMS.source))
    row = next(r for r in b40.read_wording() if r["id"] == "DSBP-P-000632" and r["field"] == "definition")
    with pytest.raises(ValueError, match="needs a public source"):
        b40.reword(g, [{**row, "sources": ""}], {}, b40.earlier_sources(), set())


def test_a_new_source_the_core_already_holds_is_refused(below):
    own = b40.read_sources()
    own = {**own, "dup": {**own["eia-810-instructions"], "url": "https://www.law.cornell.edu/cfr/text/17/229.303"}}
    rows = rows_with({"sources": "dup"})
    with pytest.raises(ValueError, match="already in the core"):
        run(below, expected=rows, sources=own)


# Release checks -------------------------------------------------------------------------------------------------------

def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = built
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.terms_moved(baseline, term_rows, g) == []
    assert d.sources_moved(baseline, source_rows, g) == []
    assert d.facts_dispositioned(baseline, fact_rows, g, rows) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows, set(removals)) == []
    assert len(d.company_neutral(g)) == V5


def java_works() -> bool:
    if shutil.which("java") is None:
        return False
    try:
        return subprocess.run(["java", "-version"], capture_output=True, timeout=60).returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def test_the_built_core_passes_v8(built):
    pytest.importorskip("owlready2")
    if not java_works():
        pytest.skip("HermiT needs Java")
    assert d.logic(built[0]) == []


TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B28-code-list-notations" / "taxonomy-known.csv"


def taxonomy_failures(g: rdflib.Graph, tmp_path: Path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    g.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    return [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_the_taxonomy_gate_holds_with_b28s_list(below, built, tmp_path):
    with KNOWN.open(encoding="utf-8") as fh:
        known = sum(int(r["count"]) for r in csv.DictReader(fh))
    after, before = taxonomy_failures(built[0], tmp_path), taxonomy_failures(below[0], tmp_path)
    assert sorted(after) == sorted(before)
    assert len(after) == known


# The records --------------------------------------------------------------------------------------------------------------

def flat(path: Path) -> str:
    return re.sub(r"\s+", " ", path.read_text(encoding="utf-8"))


def test_the_readme_states_the_batch_and_its_figures(built):
    readme = flat(HERE / "README.md")
    for r in built[7]:
        assert f"| {r['id']} | {r['label']} |" in readme, r
    assert "DSBP-DEC-0115" in readme
    assert f"The core grows from {len(d.processes(b40.BELOW.build()[0]))} processes to {len(d.processes(built[0]))}" \
           in readme


def test_the_decision_row_records_the_batch():
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next(line for line in register.splitlines() if line.startswith("| DSBP-DEC-0115 |"))
    assert "batch B40" in row
    assert "the placement is the owner's, who chose it on a card of 2026-12-02" in row
    assert '"Under Finance, as its own L2"' in row
    assert '"Add the 29 ready ones now"' in row
    assert f"The core grows from {len(d.processes(b40.BELOW.build()[0]))} processes to " \
           f"{len(d.processes(b40.build()[0]))}" in row
    assert ("Proposed (delegated under DSBP-DEC-0040), pending the independent review" in row
            or "After that commit, only the status of this decision changed" in row)


INTEGRATION_CHECKED = "After f750fe3, only the record of this review changed."


@pytest.mark.parametrize("ident", ["DSBP-DEC-0115", "DSBP-DEC-0116", "DSBP-DEC-0118"])
def test_the_three_core_rows_record_the_quick_check_of_the_integration(ident):
    """The rows of B40, B41 and B43 end with the quick check of the integrated chain, quoted, and say that only the
    record of that review changed after it."""
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    owner = next(line for line in register.splitlines() if line.startswith(f"| {ident} |")).split(" | ")[3]
    assert owner.endswith(INTEGRATION_CHECKED)
    assert "rebased onto 83e14ba and then onto b4ddd6d" in owner
    assert ('"I agree with DSBP-DEC-0115, DSBP-DEC-0116 and DSBP-DEC-0118 as integrated at f750fe3: the chain B37, '
            'B41, B43, B40 rebuilds the seven committed release files byte for byte') in owner


def test_build_status_records_the_batch():
    status = flat(HERE.parents[1] / "BUILD-STATUS.md")
    assert "B40 (the finance and tax additions)" in status
    assert "the placement of File Energy Statistics Reports by the owner" in status


def test_b43s_records_hand_the_release_files_over():
    readme = flat(HERE.parent / "B43-procurement-lubricants" / "README.md")
    assert "(Note of 2026-12-02: batch B40's test takes the release files over, DSBP-DEC-0115;" in readme
    assert "(Note of 2026-12-02: batch B40's test compares the release files now, DSBP-DEC-0115.)" in readme
    test = (HERE.parent / "B43-procurement-lubricants" / "test_b43_procurement_lubricants.py").read_text(encoding="utf-8")
    assert not re.search(r"^RELEASE_FILES = ", test, re.MULTILINE)


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt"}


@pytest.fixture(scope="module")
def fresh_build(tmp_path_factory):
    out = tmp_path_factory.mktemp("fresh")
    paths = {flag: out / path.name for flag, path in RELEASE_FILES.items()}
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"),
                    *[x for flag, path in paths.items() for x in (flag, str(path))]], check=True, cwd=HERE)
    return paths


@pytest.mark.parametrize("flag", sorted(RELEASE_FILES))
def test_the_release_file_is_what_the_script_writes(fresh_build, flag):
    assert RELEASE_FILES[flag].read_bytes() == fresh_build[flag].read_bytes()


@pytest.mark.parametrize("flag", ["--map-out", "--term-map-out", "--source-map-out", "--fact-map-out"])
def test_the_release_maps_have_their_columns_and_unix_line_ends(flag):
    data = RELEASE_FILES[flag].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_the_release_removals_are_the_batch_list(built):
    assert d.read_removals(RELEASE_FILES["--removals-out"]) == set(built[6])


def test_the_release_maps_pass_v2(baseline):
    core = d.load(RELEASE_FILES["--out"])
    rows = d.read_map(RELEASE_FILES["--map-out"])
    assert d.terms_moved(baseline, d.read_map(RELEASE_FILES["--term-map-out"]), core) == []
    assert d.sources_moved(baseline, d.read_map(RELEASE_FILES["--source-map-out"]), core) == []
    assert d.facts_dispositioned(baseline, d.read_map(RELEASE_FILES["--fact-map-out"]), core, rows) == []


def test_the_release_core_holds_no_excluded_or_re_pointed_source_under_the_new_namespace():
    """Taken over from B43's test, which took it through B41's, B37's, B36's and B28's (DSBP-DEC-0092)."""
    core = d.load(RELEASE_FILES["--out"])
    rows = [r for r in d.read_map(RELEASE_FILES["--source-map-out"]) if r["status"] != "retained"]
    assert rows
    held = {str(x) for t in core for x in t if isinstance(x, URIRef)}
    assert not {d.moved_source_iri(r["baseline_iri"]) for r in rows} & held


def test_the_core_is_still_written_with_the_dsbp_prefix():
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert f"@prefix dsbp: <{d.DSBP}> ." in text.splitlines()
    assert not re.search(r"^@prefix ns\d+:", text, re.MULTILINE)


def test_no_term_b26_dropped_is_named_in_the_release_core():
    """Taken over from B43's test, which took it through B41's, B37's, B36's and B28's (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B40-finance-tax/test_b40_finance_tax.py" in out.stdout.decode().split()
