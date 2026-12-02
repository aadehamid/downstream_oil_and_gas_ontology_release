"""Tests for batch B28, each code-list value's neutral ID as its one notation, written before the release files were
rebuilt (validation first, DSBP-DEC-0011).

* Each code-list value that has no skos:notation in B27's core gets exactly one: its local path under the namespace
  (DSBP-DEC-0091's neutral ID, DSBP-DEC-0048's notation rule), as a plain literal. Those are the 36 values of 9 code
  lists. The 5 APQC mapping-decision values keep the codes they have.
* A value outside the namespace's list-and-slug paths, a value in no scheme or in two, and a notation that another value
  of the same scheme holds are refused.
* Nothing else changes: the core is B27's plus the 36 notation triples, and the maps, the approved list and the
  removals list are B27's.
* Check V5 stays at 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and the taxonomy gate
  (DSBP-DEC-0045) holds with this batch's `taxonomy-known.csv`, which is B26's less the TX-1 row: check_taxonomy.py's
  failures fall from 40 to 4.
* The README, the decision row, BUILD-STATUS and the dated notes in B20's, B26's and B27's records state the rule and the
  figures, each computed from the data.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B27's.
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

_spec = importlib.util.spec_from_file_location("b28_build_candidate", HERE / "build_candidate.py")
b28 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b28)

IGNORE = frozenset({SKOS.notation})
V5 = 3
GIVEN = 36  # B26's taxonomy-known.csv, TX-1
LISTS = ("business-domain", "cadence", "concept-kind", "evidence-basis", "governance-status", "hold-status",
         "lifecycle-status", "operating-mode", "planning-level")
APQC = {"adopted": "ADOPTED", "no-candidate": "NO CANDIDATE", "no-source": "NO SOURCE", "rejected": "REJECTED",
        "review-link": "REVIEW LINK"}
FAILS_BEFORE, FAILS_AFTER = 40, 4  # check_taxonomy.py on B27's core and on B28's


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b27():
    return b28.B27.build()


@pytest.fixture(scope="module")
def built():
    return b28.build()


def code_values(g: rdflib.Graph) -> list[URIRef]:
    procs = d.processes(g)
    return sorted({c for c in g.subjects(RDF.type, SKOS.Concept) if c not in procs}, key=str)


# The rule -------------------------------------------------------------------------------------------------------------

def test_each_value_with_no_notation_gets_its_local_path_as_its_one_notation(b27, built):
    before, after = b27[0], built[0]
    bare = [v for v in code_values(before) if (v, SKOS.notation, None) not in before]
    assert len(bare) == GIVEN
    assert sorted({str(v)[len(str(d.DSBP)):].split("/")[0] for v in bare}) == list(LISTS)
    for v in bare:
        got = list(after.objects(v, SKOS.notation))
        assert got == [Literal(str(v)[len(str(d.DSBP)):])], v
        assert got[0].language is None and got[0].datatype is None
    assert [r["value"] for r in built[7]] == [str(v) for v in bare]
    assert Literal("hold-status/no-hold") in set(after.objects(d.DSBP["hold-status/no-hold"], SKOS.notation))


def test_the_apqc_values_keep_their_codes(b27, built):
    for slug, code in APQC.items():
        v = d.DSBP[f"apqc-mapping-decision/{slug}"]
        assert list(b27[0].objects(v, SKOS.notation)) == list(built[0].objects(v, SKOS.notation)) == [Literal(code)]


def test_every_concept_now_has_exactly_one_notation_unique_in_its_scheme(built):
    g = built[0]
    seen = set()
    for c in set(g.subjects(RDF.type, SKOS.Concept)):
        codes = list(g.objects(c, SKOS.notation))
        assert len(codes) == 1, c
        for s in g.objects(c, SKOS.inScheme):
            assert (s, codes[0]) not in seen, c
            seen.add((s, codes[0]))


def bare_copy(b27) -> rdflib.Graph:
    g = rdflib.Graph()
    for t in b27[0]:
        g.add(t)
    return g


def test_a_value_outside_the_namespace_paths_is_refused(b27):
    g = bare_copy(b27)
    odd = URIRef("https://example.org/cadence/fortnightly")
    g.add((odd, RDF.type, SKOS.Concept))
    g.add((odd, SKOS.inScheme, d.DSBP.Cadence))
    with pytest.raises(ValueError, match="not a code-list value's local path"):
        b28.notations(g)


def test_a_value_in_two_schemes_is_refused(b27):
    g = bare_copy(b27)
    g.add((d.DSBP["cadence/daily"], SKOS.inScheme, d.DSBP.PlanningLevel))
    with pytest.raises(ValueError, match="in 2 schemes"):
        b28.notations(g)


def test_a_value_in_no_scheme_is_refused(b27):
    g = bare_copy(b27)
    g.remove((d.DSBP["cadence/daily"], SKOS.inScheme, None))
    with pytest.raises(ValueError, match="in 0 schemes"):
        b28.notations(g)


def test_a_notation_another_value_of_the_scheme_holds_is_refused(b27):
    g = bare_copy(b27)
    g.add((d.DSBP["cadence/weekly"], SKOS.notation, Literal("cadence/daily")))
    with pytest.raises(ValueError, match="already held by"):
        b28.notations(g)


def test_nothing_else_changes(b27, built):
    added = set(built[0]) - set(b27[0])
    assert not set(b27[0]) - set(built[0])
    assert len(added) == GIVEN
    assert {p for _, p, _ in added} == {SKOS.notation}
    for i in range(1, 7):
        assert built[i] == b27[i], i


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


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
KNOWN_BEFORE = HERE.parent / "B26-relationship-vocabulary" / "taxonomy-known.csv"
KNOWN_BEFORE_B26 = HERE.parent / "B22-fact-dispositions" / "taxonomy-known.csv"  # the last list before B26's


def known_counts(path: Path) -> dict[str, int]:
    with path.open(encoding="utf-8") as fh:
        return {r["id"]: int(r["count"]) for r in csv.DictReader(fh)}


def taxonomy_failures(g: rdflib.Graph, tmp_path: Path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    g.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    return [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]


def test_the_core_fails_check_taxonomy_only_where_this_batch_s_list_says(built, tmp_path):
    fails = taxonomy_failures(built[0], tmp_path)
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
    got = {r["id"]: 0 for r in known}
    unlisted = []
    for failure in fails:
        hits = [r["id"] for r in known if re.fullmatch(r["pattern"], failure)]
        if len(hits) == 1:
            got[hits[0]] += 1
        else:
            unlisted.append(failure)
    assert unlisted == []
    assert got == {r["id"]: int(r["count"]) for r in known}
    assert len(fails) == FAILS_AFTER


def test_b27s_core_fails_check_taxonomy_where_b26s_list_says(b27, tmp_path):
    assert len(taxonomy_failures(b27[0], tmp_path)) == FAILS_BEFORE


def test_the_list_is_b26s_less_exactly_the_tx_1_row():
    before = KNOWN_BEFORE.read_text(encoding="utf-8").splitlines()
    after = KNOWN.read_text(encoding="utf-8").splitlines()
    gone = [line for line in before if line not in after]
    assert len(gone) == 1 and gone[0].startswith("TX-1,notation,")
    assert f",{GIVEN}," in gone[0]
    assert after == [line for line in before if line != gone[0]]


# The record: every figure computed from the data ----------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"


def figures(pattern: str, text: str) -> list[int]:
    """Every figure the pattern finds, read as a whole number on word boundaries, so a digit put in front fails."""
    found = re.findall(pattern.replace("N", NUM), text)
    return [int(x.replace(",", "")) for m in found for x in (m if isinstance(m, tuple) else (m,))]


def flat(path: Path) -> str:
    """A file's text with its line breaks and runs of spaces read as one space."""
    return " ".join(path.read_text(encoding="utf-8").split())


def row(ident: str) -> str:
    register = (HERE.parents[1] / "registers" / "decision-register.md").read_text(encoding="utf-8")
    return next(line for line in register.splitlines() if line.startswith(f"| {ident} |"))


def local_path(value: URIRef) -> str:
    """A code-list value's list and slug, such as `hold-status/no-hold`, under either namespace."""
    return "/".join(str(value).rsplit("/", 2)[-2:])


@pytest.fixture(scope="module")
def counts(baseline, b27, built):
    table = built[7]
    per_list = {}
    for r in table:
        name = r["notation"].split("/")[0]
        per_list[name] = per_list.get(name, 0) + 1
    bare_before = {local_path(v) for v in code_values(baseline) if (v, SKOS.notation, None) not in baseline}
    bare_b27 = {local_path(v) for v in code_values(b27[0]) if (v, SKOS.notation, None) not in b27[0]}
    g = built[0]
    return {"given": len(table), "lists": len(per_list), "per_list": per_list, "apqc": len(APQC),
            "values": len(code_values(g)), "triples": len(set(g) - set(b27[0])),
            "processes": len(d.processes(g)),
            "code_lists": len({s for v in code_values(g) for s in g.objects(v, SKOS.inScheme)}),
            "baseline_bare": len(bare_before), "dropped": len(bare_before - bare_b27),
            "added": len(bare_b27 - bare_before), "known": known_counts(KNOWN)}


def test_the_figures_hold_together(counts):
    c = counts
    assert c["given"] == GIVEN == sum(c["per_list"].values()) == c["triples"]
    assert c["lists"] == len(LISTS)
    assert c["values"] == c["given"] + c["apqc"]
    assert FAILS_BEFORE - FAILS_AFTER == c["given"]
    assert c["code_lists"] == c["lists"] + 1  # the APQC mapping-decision list is the tenth
    assert c["baseline_bare"] - c["dropped"] + c["added"] == c["given"]
    assert known_counts(KNOWN_BEFORE_B26)["TX-1"] == c["baseline_bare"]
    assert known_counts(KNOWN_BEFORE)["TX-1"] == c["given"]
    assert sum(c["known"].values()) == FAILS_AFTER


LABELS = {"business-domain": "Business domain", "cadence": "Cadence", "concept-kind": "Concept kind",
          "evidence-basis": "Evidence basis", "governance-status": "Governance status", "hold-status": "Hold status",
          "lifecycle-status": "Lifecycle status", "operating-mode": "Operating mode", "planning-level": "Planning level"}


def test_the_readme_states_the_rule_and_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert figures(r"gives each of the N code-list values that had no notation exactly one", text) == [c["given"]]
    assert figures(r"lists N such failures as TX-1: every value of N of the core's N code lists", text) == [
        c["given"], c["lists"], c["code_lists"]]
    assert figures(r"The baseline has N; batch B26 dropped N values and added N", text) == [
        c["baseline_bare"], c["dropped"], c["added"]]
    assert figures(r"TX-3's N and TX-4's N stay", text) == [c["known"]["TX-3"], c["known"]["TX-4"]]
    assert "DSBP-DEC-0048" in text and "DSBP-DEC-0091" in text
    assert '`hold-status/no-hold` has the notation "hold-status/no-hold"' in text
    for name, n in c["per_list"].items():
        assert figures(rf"\| {LABELS[name]} \| `{name}/` \| N \|", text) == [n], name
    assert figures(r"\| Total \| \| N \|", text) == [c["given"]]
    assert figures(r"The core gains N triples", text) == [c["triples"]]
    assert figures(r"The N values of the APQC mapping-decision list keep their notations", text) == [c["apqc"]]
    for code in APQC.values():
        assert f'"{code}"' in text
    assert figures(r"falls from N failures to N", text) == [FAILS_BEFORE, FAILS_AFTER]
    assert figures(r"V5 stays at N", text) == [V5, V5]  # the result and the tests
    assert figures(r"The core still has N processes", text) == [c["processes"]]


def test_the_decision_row_holds_the_rule_and_figures(counts):
    text, c = row(b28.DECISION), counts
    cells = text.split(" | ")
    decision = cells[2]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert "DSBP-DEC-0048" in decision and "DSBP-DEC-0091" in decision
    assert figures(r"gives each of the N code-list values that had no `skos:notation` exactly one", decision) == [
        c["given"]]
    assert figures(r"The N are every value of N code lists", decision) == [c["given"], c["lists"]]
    assert figures(r"The N values of the APQC mapping-decision list keep", decision) == [c["apqc"]]
    assert figures(r"The core gains N triples", decision) == [c["triples"]]
    assert figures(r"falls from N failures to N", decision) == [FAILS_BEFORE, FAILS_AFTER]
    assert figures(r"V5 stays at N", decision) == [V5]
    assert figures(r"TX-3's N and TX-4's N stay", decision) == [c["known"]["TX-3"], c["known"]["TX-4"]]
    assert "DSBP-DEC-0048, under which a process concept's one notation is its own neutral ID, which this decision " \
           "extends to the code-list values" in decision
    assert "its test takes the byte comparison over from B27's" in decision
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B28 applied on top (DSBP-DEC-0100, " in status
    assert "B28 (the code-list values' notations) applied" in status
    assert figures(r"each of the N code-list values that had no notation gets its neutral ID", status) == [c["given"]]
    assert figures(r"so `check_taxonomy.py`'s known failures fall from N to N", status) == [FAILS_BEFORE, FAILS_AFTER]
    assert figures(r"the APQC mapping-decision list's N values keep 1.2's codes", status) == [c["apqc"]]
    assert figures(r"batch B28, DSBP-DEC-0100, gives each of the N its neutral ID as its one notation", status) == [
        c["given"]]


def test_the_earlier_decision_rows_point_to_this_batch(counts):
    note = (r"of 2026-12-01: batch B28, DSBP-DEC-0100, gives the N values left after batch B26 their neutral IDs as "
            r"their notations, each its local path under the new namespace")  # figures() reads a capital N as a figure
    for ident in ("DSBP-DEC-0048", "DSBP-DEC-0091"):
        text = row(ident)
        assert "(Note of 2026-12-01: batch B28, DSBP-DEC-0100, " in text, ident
        assert figures(note, text) == [counts["given"]], ident


def test_the_earlier_batches_dated_notes_state_the_change(counts):
    b20 = flat(HERE.parent / "B20-module-namespace" / "README.md")
    assert figures(r"batch B28, DSBP-DEC-0100, gives the N values left after batch B26 their neutral IDs as their "
                   r"notations", b20) == [counts["given"]]
    b26 = flat(HERE.parent / "B26-relationship-vocabulary" / "README.md")
    assert ("as the list's other values have none (TX-1). (Note of 2026-12-01: batch B28, DSBP-DEC-0100, gives these "
            "values and the other code-list values with none their neutral IDs as their notations.)") in b26
    b27 = flat(HERE.parent / "B27-marketing-drop" / "README.md")
    assert "(Note of 2026-12-01: batch B28's test takes the release files over, DSBP-DEC-0100; this batch's test keeps " \
           "comparing `dropped.csv`.)" in b27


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
    """Taken over from B27's test (DSBP-DEC-0092): no source the source map excludes or re-points to a web address is
    in the core under the new source namespace."""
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
    """Taken over from B27's test (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    """check.sh runs the batches' tests from batch_suite.py's list (DSBP-DEC-0103)."""
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/batch_suite.py tests" in text
    out = subprocess.run([sys.executable, str(HERE.parent / "batch_suite.py"), "tests"], capture_output=True, check=True)
    assert "ds_business_process/batches/B28-code-list-notations/test_b28_code_list_notations.py" in out.stdout.decode().split()
