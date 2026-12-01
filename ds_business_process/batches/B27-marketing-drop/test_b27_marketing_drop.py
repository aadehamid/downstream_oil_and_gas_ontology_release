"""Tests for batch B27, the untested Marketing facts dropped on the owner's sample rule, written before the release files
were rebuilt (validation first, DSBP-DEC-0011).

* `sample.csv` holds the 20 facts the sample read: the 14 an earlier pass examined and the 6 drawn at random from the
  untested pool. It is pinned, and refused when it has another size, a row twice, an unknown kind or verdict, a fact
  outside the Marketing group, 5 or more passes, or drawn rows that a fresh run of the draw does not give.
* The pool is computed from the data: B22's held facts whose subject and object both sit under Marketing, two levels
  below the root, less the facts the earlier pass examined and the facts batches B24 and B25 restored. Every fact in it
  is dropped, the 6 drawn among them, and `dropped.csv` lists each.
* The core, the process, term and source maps, the approved list and the removals list are B26's. The fact map is B26's
  with each dropped fact's note turned from held to dropped, still excluded with no new IRI; a fact the fact map does
  not hold is refused.
* Check V5 stays at 3; checks V2 (with the term, source and fact maps) to V4 and V6 to V8 pass, and the taxonomy gate
  (DSBP-DEC-0045) holds with B26's `taxonomy-known.csv`.
* The README, the decision row, BUILD-STATUS and the dated notes in the earlier batches' records state the facts and
  figures, each computed from the data.
* The release files and `dropped.csv` are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's
  test takes that comparison over from B26's.
"""
from __future__ import annotations

import csv
import importlib.util
import random
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b27_build_candidate", HERE / "build_candidate.py")
b27 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b27)

IGNORE = frozenset({SKOS.notation})
V5 = 3
POOL = 179  # the owner's card asked about the untested facts; SAMPLE.md's method counts 179 of them
SAMPLE_COLUMNS = ["n", "how_chosen", "record", "subject", "subject_label", "predicate", "object", "object_label",
                  "verdict", "reason", "sources"]
PASSING = "https://w3id.org/mpc/ontology/fact/CM-1-3-6-6--governedBy--CM-1-3-7-4"  # restored by B25 as DSBP-F-000002
DRAWN = ["https://w3id.org/mpc/ontology/fact/CM-1-3-3-3--informedBy--CM-1-3-2-4",
         "https://w3id.org/mpc/ontology/fact/CM-1-3-4-3-3--informedBy--CM-1-3-4-5",
         "https://w3id.org/mpc/ontology/fact/CM-1-3-3-3-5--dependsOnOutputOf--CM-1-3-1-6",
         "https://w3id.org/mpc/ontology/fact/CM-1-3-4-3--enabledBy--CM-1-3-4-1",
         "https://w3id.org/mpc/ontology/fact/CM-1-3-3-6-5--dependsOnOutputOf--CM-1-3-1-6",
         "https://w3id.org/mpc/ontology/fact/CM-1-3-3-5--dependsOnOutputOf--CM-1-3-2-1"]
OWNER_QUESTION = "Drop the untested Marketing links if a 20-fact sample finds little evidence?"
OWNER_CHOICE = "Yes: sample 20, drop if under 5"
OTHER_OPTIONS = ("No: research every link", "Keep them held for now")
# The chosen option's description on the card, word for word. The register and the README quote it from "if fewer
# than 5", since the words before it put a number right before "held", which the register's graph check misreads.
OPTION_HEAD = "I test 20 of the 194 held Marketing links; "
OPTION_TAIL = "if fewer than 5 have public evidence, the rest are dropped with a record, and any can return later on evidence."
# Fixed historical facts of the thread, pinned as recorded: when the result was reported and when the owner answered.
REPORTED, ANSWERED = "19:58 UTC", "20:27 UTC"
WORDS = {3: "three", 6: "Six"}  # figures the README writes as words


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b26():
    return b27.B26.build()


@pytest.fixture(scope="module")
def built():
    return b27.build()


@pytest.fixture(scope="module")
def sample():
    return b27.read_sample()


def restored() -> set[str]:
    return {r["baseline_iri"] for r in b27.B24.read_restored() + b27.B25.read_restored()}


# The sample -----------------------------------------------------------------------------------------------------------

def test_the_sample_is_the_one_the_owner_s_rule_reads(sample):
    assert len(sample) == b27.SIZE == 20
    assert list(sample[0]) == SAMPLE_COLUMNS
    assert [r["n"] for r in sample] == [str(i) for i in range(1, len(sample) + 1)]
    earlier = [r for r in sample if r["how_chosen"] == "earlier pass"]
    drawn = [r["record"] for r in sample if r["how_chosen"] == "drawn"]
    assert len(earlier) == 14 and drawn == DRAWN
    passing = [r["record"] for r in sample if r["verdict"] == "passes"]
    assert passing == [PASSING] and PASSING in restored()
    assert len(passing) < b27.LINE == 5
    assert all(r["verdict"] == "not restorable" for r in sample if r["how_chosen"] == "drawn")
    for r in sample:
        assert r["reason"].strip() and "/mnt/" not in r["reason"] and "project-files" not in r["reason"]


def test_the_drawn_facts_are_what_the_draw_gives(b26, sample):
    pool = b27.pool(b26[0], b26[5], sample)
    records = sorted(r["record"] for r in pool)
    assert [r["record"] for r in pool] == records
    assert [r["record"] for r in random.Random(b27.SEED).sample(pool, len(DRAWN))] == DRAWN
    assert b27.SEED == 20261201


def write(tmp_path, rows: list[dict]) -> Path:
    path = tmp_path / "sample.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=SAMPLE_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


@pytest.mark.parametrize("change, message", [
    (lambda rows: rows.pop(), "the rule reads 20"),
    (lambda rows: rows.__setitem__(5, dict(rows[4])), "listed twice"),
    (lambda rows: rows[3].update(how_chosen="chosen"), "unknown kind or verdict"),
    (lambda rows: rows[3].update(verdict="maybe"), "unknown kind or verdict"),
    (lambda rows: rows[3].update(reason=" "), "no reason"),
])
def test_a_broken_sample_is_refused(sample, tmp_path, change, message):
    rows = [dict(r) for r in sample]
    change(rows)
    with pytest.raises(ValueError, match=message):
        b27.read_sample(write(tmp_path, rows))


def test_five_passes_keep_the_group(b26, sample):
    rows = [dict(r) for r in sample]
    for r in rows[1:5]:
        r["verdict"] = "passes"
    with pytest.raises(ValueError, match="fewer than 5"):
        b27.select(b26[0], b26[5], rows)


def test_a_sample_fact_outside_the_marketing_group_is_refused(b26, sample):
    held = b27.B24.held_facts()
    outside = next(r for r in held.values() if r["subject"] == "DSBP-P-000649")  # Operational Accounting, not Marketing
    rows = [dict(r) for r in sample]
    rows[2].update(record=outside["record"])
    with pytest.raises(ValueError, match="not a held fact of the Marketing group"):
        b27.select(b26[0], b26[5], rows)


def test_a_drawn_row_the_draw_does_not_give_is_refused(b26, sample):
    pool = b27.pool(b26[0], b26[5], sample)
    other = next(r["record"] for r in pool if r["record"] not in DRAWN)
    rows = [dict(r) for r in sample]
    next(r for r in rows if r["how_chosen"] == "drawn").update(record=other)
    with pytest.raises(ValueError, match="do not repeat the draw"):
        b27.select(b26[0], b26[5], rows)


def test_a_drawn_fact_that_passes_is_not_dropped(b26, sample):
    rows = [dict(r) for r in sample]
    next(r for r in rows if r["how_chosen"] == "drawn").update(verdict="passes")
    with pytest.raises(ValueError, match="a drawn fact that passes"):
        b27.select(b26[0], b26[5], rows)


def test_a_fact_the_fact_map_does_not_hold_is_refused(b26, sample):
    table = b27.select(b26[0], b26[5], sample)
    rows = [dict(r) for r in b26[5]]
    hit = next(r for r in rows if r["baseline_iri"] == table[0]["record"])
    hit["note"] = "dropped: " + hit["note"][len("held: "):]
    with pytest.raises(ValueError, match="does not hold"):
        b27.drop(rows, table)


# The pool and the drop ------------------------------------------------------------------------------------------------

def test_the_pool_is_the_untested_marketing_facts(b26, built, sample):
    g = b26[0]
    held = b27.B24.held_facts()
    marketing = next(p for p in d.processes(g) if str(g.value(p, SKOS.prefLabel)) == "Marketing")
    by_id = {d.local_id(str(p)): p for p in d.processes(g)}

    def under(pid: str) -> bool:
        return marketing in b27.B22.ancestors(g, by_id[pid]) | {by_id[pid]}

    group = {k for k, r in held.items() if under(r["subject"]) and under(r["object"])}
    examined = {r["record"] for r in sample if r["how_chosen"] == "earlier pass"}
    assert examined <= group and restored() <= group
    table = built[7]
    assert [r["record"] for r in table] == sorted(group - examined - restored())
    assert len(table) == POOL
    assert set(DRAWN) <= {r["record"] for r in table}
    assert not {r["record"] for r in table} & ({PASSING} | restored())


def test_dropped_csv_lists_each_fact_with_its_ends_and_reason(built):
    held = b27.B24.held_facts()
    for r in built[7]:
        h = held[r["record"]]
        assert list(r) == b27.DROPPED_COLUMNS
        for k in ("subject", "subject_label", "predicate", "object", "object_label"):
            assert r[k] == h[k], (r["record"], k)
        assert r["drawn"] == ("yes" if r["record"] in DRAWN else "no")
        assert r["reason"] == b27.reason(r["record"] in DRAWN)
        assert "DSBP-DEC-0098" in r["reason"] and "sample rule" in r["reason"]


def test_the_fact_map_turns_each_dropped_fact_from_held_to_dropped(b26, built):
    old = {r["baseline_iri"]: r for r in b26[5]}
    new = {r["baseline_iri"]: r for r in built[5]}
    assert list(old) == list(new)
    dropped = {r["record"] for r in built[7]}
    assert {k for k in old if old[k] != new[k]} == dropped
    for k in dropped:
        assert old[k]["status"] == new[k]["status"] == "excluded" and new[k]["new_iri"] == ""
        assert old[k]["note"].startswith("held: ")
        assert new[k]["note"] == "dropped: " + b27.reason(k in DRAWN)


def test_nothing_else_changes(b26, built):
    assert set(built[0]) == set(b26[0])
    assert built[1] == b26[1] and built[2] == b26[2] and built[3] == b26[3] and built[4] == b26[4]
    assert built[6] == b26[6]
    # each dropped fact's direct triple stays out of the core, so check V7 still lists it
    removals = set(built[6])
    for r in built[7]:
        old = d.local_id(r["record"]).split("--")
        assert f"{old[0]} {r['predicate']} {old[2]}" in removals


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


def test_this_batchs_files_name_no_company_system():
    """The owner's rule: no company system name anywhere in the release, the migration map included."""
    terms = [(t, rx) for t, rx, kind in d.read_terms() if kind == "system"]
    for path in sorted(HERE.iterdir()) + [HERE.parents[1] / "migration" / "core-fact-map.csv"]:
        if path.is_file() and path.suffix in {".md", ".csv", ".py", ".txt"}:
            text = path.read_text(encoding="utf-8")
            assert [t for t, rx in terms if rx.search(text)] == [], path.name


# The record: every figure computed from the data ----------------------------------------------------------------------

NUM = r"(?<![\d,])(\d[\d,]*)(?![\d,])"
CQ39 = ("dependsOnOutputOf", "informedBy")  # with triggeredBy, which has no held fact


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


@pytest.fixture(scope="module")
def counts(b26, built, sample):
    held = b27.B24.held_facts()
    dropped = {r["record"] for r in built[7]}
    still = {r["baseline_iri"] for r in built[5] if r["note"].startswith("held: ")}
    examined = {r["record"] for r in sample if r["how_chosen"] == "earlier pass"}
    group = dropped | examined | restored()
    return {
        "held": len(held), "restored": len(restored()), "dropped": len(dropped), "group": len(group),
        "sample": len(sample), "examined": len(examined), "drawn": len(DRAWN),
        "passes": sum(r["verdict"] == "passes" for r in sample),
        "drawn_passes": sum(r["verdict"] == "passes" for r in sample if r["how_chosen"] == "drawn"),
        "still": len(still), "out": len(held) - len(restored()),
        "marketing_still": len(still & group),
        "cq39": sum(held[k]["predicate"] in CQ39 for k in still),
        "processes": len(d.processes(built[0])),
        "edgar": sum("EDGAR" in r["reason"] for r in sample if r["how_chosen"] == "drawn"),
        "examined_still": len(examined - restored()),
    }


def test_the_figures_hold_together(counts):
    c = counts
    assert c["still"] == c["held"] - c["restored"] - c["dropped"]
    assert c["out"] == c["still"] + c["dropped"]
    assert c["group"] == c["dropped"] + c["examined"] + c["restored"] - 1  # B25's fact is examined and restored
    assert c["marketing_still"] == c["examined"] - 1
    assert c["sample"] == c["examined"] + c["drawn"]
    assert c["drawn_passes"] == 0 and c["passes"] == 1


def test_the_readme_states_the_facts_and_figures(counts):
    text, c = flat(HERE / "README.md"), counts
    assert f'to the question "{OWNER_QUESTION}": "{OWNER_CHOICE}"' in text
    for option in OTHER_OPTIONS:
        assert f'"{option}"' in text
    assert figures(r"N facts whose subject and object both sit under Marketing", text) == [c["group"]]
    assert figures(r"lists the N facts the sample read: the N an earlier pass examined", text) == [
        c["sample"], c["examined"]]
    assert figures(r"and the N drawn at random", text) == [c["drawn"]]
    assert figures(r"N of the N pass", text) == [c["passes"], c["sample"]]
    assert figures(r"one of the N drawn facts passes", text) == [c["drawn"]]
    assert figures(r"N is under the line of N", text) == [c["passes"], b27.LINE]
    assert figures(r"Only the N drawn facts estimate the rest of the group, and they found N of N", text) == [
        c["drawn"], c["drawn_passes"], c["drawn"]]
    assert "were not drawn at random" in text
    assert figures(r"less the N the earlier pass examined", text) == [c["examined"]]
    assert figures(r"N facts are left: the pool", text) == [c["dropped"]]
    assert figures(r"This batch drops the N facts of the pool, the N drawn among them", text) == [
        c["dropped"], c["drawn"]]
    assert figures(r"The fact map's N rows for them stay `excluded`", text) == [c["dropped"]]
    assert figures(r"N of B22's facts still wait for a restoring batch", text) == [c["still"]]
    assert figures(r"N of the N facts B22 held remain out of the core: the N and the N dropped", text) == [
        c["out"], c["held"], c["still"], c["dropped"]]
    assert figures(r"Batch B22 \(DSBP-DEC-0093\) held N of 1.2's", text) == [c["held"]]
    assert figures(r"less the N facts batches B24 and B25 restored", text) == [c["restored"]]
    assert figures(r"The N facts of the earlier pass were not drawn at random", text) == [c["examined"]]
    assert f"For {WORDS[c['edgar']]} of them, EDGAR" in text
    assert f"{WORDS[c['drawn']]} facts are a small sample. They give no sign that the rest would pass." in text
    assert f'"{OPTION_TAIL}"' in text and OPTION_HEAD not in text
    assert figures(r"The N other facts of the earlier pass had been examined before the card", text) == [
        c["examined_still"]]
    assert figures(r"which would drop N", text) == [c["dropped"] + c["examined_still"]]
    assert f"reported to the owner in the project thread at {REPORTED}, before the owner answered at {ANSWERED}" in text
    assert figures(r"N of the N passes:", text) == [c["passes"], c["sample"]]
    assert figures(r"Of the Marketing group, N still wait", text) == [c["marketing_still"]]
    assert figures(r"N of the facts still waiting are `dependsOnOutputOf` or `informedBy`", text) == [c["cq39"]]
    assert figures(r"The core still has N processes", text) == [c["processes"]]
    assert figures(r"V5 stays at N", text) == [V5, V5]
    assert "`random.Random(20261201).sample(pool, 6)`" in text


def test_the_decision_row_holds_the_facts_and_figures(counts):
    text, c = row(b27.DECISION), counts
    cells = text.split(" | ")
    decision, words = cells[2], cells[3]
    assert decision.endswith(" Proposed (delegated under DSBP-DEC-0040), pending the independent review.") or \
        decision.endswith(" Decided (delegated under DSBP-DEC-0040).")
    assert words.startswith(f'Owner, on the decision card of 2026-12-01 in the project thread: chose "{OWNER_CHOICE}" '
                            f'to the question "{OWNER_QUESTION}"')
    for option in OTHER_OPTIONS:
        assert f'"{option}"' in words
    assert figures(r"N of the N sampled facts pass", decision) == [c["passes"], c["sample"]]
    assert figures(r"none of the N drawn at random", decision) == [c["drawn"]]
    assert figures(r"drops the N untested facts", decision) == [c["dropped"]]
    assert figures(r"the N facts the earlier pass read and could not restore", decision) == [c["marketing_still"]]
    assert figures(r"N of B22's facts still wait for a restoring batch and N of the N facts B22 kept out pending "
                   r"evidence remain out of the core", decision) == [c["still"], c["out"], c["held"]]
    assert f'"{OPTION_TAIL}"' in words and OPTION_HEAD not in text
    assert f"reported to the owner in the project thread at {REPORTED}, before the owner answered at {ANSWERED}" \
        in decision
    assert figures(r"The N other facts of the earlier pass had been examined before the card", decision) == [
        c["examined_still"]]
    assert figures(r"read the N card and credit facts an earlier pass examined", decision) == [c["examined"]]
    assert figures(r"The N were not drawn at random", decision) == [c["examined"]]
    assert figures(r"so only the N estimate the rest", decision) == [c["drawn"]]
    assert figures(r"less the N restored facts", decision) == [c["restored"]]
    assert figures(r"N of the N sampled facts passes", decision) == [c["passes"], c["sample"]]
    assert figures(r"V5 stays at N", decision) == [V5]
    assert "were not drawn at random" in decision
    assert not re.search(r"\d held", text)


def test_build_status_records_the_batch(counts):
    status, c = flat(HERE.parents[1] / "BUILD-STATUS.md"), counts
    assert "B27 applied on top (DSBP-DEC-0098, " in status
    assert "B27 (the untested Marketing facts dropped on the owner's sample rule) applied" in status
    assert figures(r"batch B27, DSBP-DEC-0098, drops N untested Marketing facts on the owner's sample rule, since a "
                   r"sample of N found public evidence for N; N of the N facts B22 held remain out of the core, N of them still "
                   r"waiting for a restoring batch", status) == [c["dropped"], c["sample"], c["passes"], c["out"],
                                                                 c["held"], c["still"]]
    assert figures(r"so the N untested facts, the N drawn for the sample among them, turn from held to dropped",
                   status) == [c["dropped"], c["drawn"]]
    assert figures(r"and the N the earlier pass read stay held with their reasons", status) == [c["marketing_still"]]


def test_the_earlier_batches_dated_notes_state_the_change(counts):
    c = counts
    note = (r"of 2026-12-01: batch B27, DSBP-DEC-0098, drops N untested Marketing facts on the owner's sample rule; N of "
            r"B22's facts still wait for a restoring batch")  # "Note" left out: the pattern reads N as a figure
    for path in (HERE.parent / "B22-fact-dispositions" / "README.md", HERE.parent / "B24-relationships" / "README.md",
                 HERE.parent / "B24-relationships" / "PLAN.md", HERE.parent / "B25-relationships-2" / "README.md"):
        assert figures(note, flat(path)) == [c["dropped"], c["still"]], path
    b22 = flat(HERE.parent / "B22-fact-dispositions" / "README.md")
    assert figures(r"still wait for a restoring batch, N fewer", b22) == [c["dropped"]]
    assert figures(r"drops N of these held facts on the owner's sample rule; this file does not change", b22) == [
        c["dropped"]]
    vocab = flat(HERE.parent / "B24-relationships" / "VOCABULARY.md")
    assert ("Question 5 is not about the vocabulary and stays open. (Note of 2026-12-01: the owner answered it; batch "
            "B27, DSBP-DEC-0098, applies the answer.)") in vocab
    assert figures(r"The sample found public evidence for N of N facts", vocab) == [c["passes"], c["sample"]]
    plan = flat(HERE.parent / "B24-relationships" / "PLAN.md")
    assert figures(r"The sample found public evidence for N of N facts", plan) == [c["passes"], c["sample"]]
    assert f'Note of 2026-12-01: the owner chose "{OWNER_CHOICE}"' in vocab
    assert "Batch B27, DSBP-DEC-0098, applies it" in vocab
    b26 = flat(HERE.parent / "B26-relationship-vocabulary" / "README.md")
    assert "batch B27's test takes the release files over, DSBP-DEC-0098" in b26
    assert f'(Note of 2026-12-01: the owner chose "{OWNER_CHOICE}"; batch B27, DSBP-DEC-0098, applies it.)' in b26


# The taxonomy gate ---------------------------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE.parent / "B26-relationship-vocabulary" / "taxonomy-known.csv"


def test_the_core_fails_check_taxonomy_only_where_b26s_list_says(built, tmp_path):
    path = tmp_path / "candidate.ttl"
    built[0].serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), f"--code-property={DCTERMS.identifier}", str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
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


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt",
                 "--term-map-out": RELEASE / "migration" / "core-term-map.csv",
                 "--source-map-out": RELEASE / "migration" / "core-source-map.csv",
                 "--fact-map-out": RELEASE / "migration" / "core-fact-map.csv",
                 "--removals-out": RELEASE / "migration" / "core-removals.txt",
                 "--dropped-out": HERE / "dropped.csv"}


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
    """Taken over from B26's test (DSBP-DEC-0092): no source the source map excludes or re-points to a web address is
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
    """Taken over from B26's test (DSBP-DEC-0097)."""
    text = RELEASE_FILES["--out"].read_text(encoding="utf-8")
    assert not re.search(r"\b(ScopedSequence|evidenceRow|sourceRow|ScopeUnits)\b", text)


def test_check_sh_runs_this_test():
    text = (HERE.parents[2] / "scripts" / "check.sh").read_text(encoding="utf-8")
    assert "ds_business_process/batches/B27-marketing-drop/test_b27_marketing_drop.py" in text
