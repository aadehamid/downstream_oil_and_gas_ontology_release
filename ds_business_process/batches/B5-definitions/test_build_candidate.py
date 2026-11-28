"""Tests for batch B5, written before the change (validation first, DSBP-DEC-0011).

* On B3's core, check V6 fails on the 8 new concepts and V4 on the 2 missing definitions; on the core this batch
  builds, checks V1 to V4, V6 and V7 pass. V5 (company terms) still fails, on 1.2's namespace and editorial text,
  and waits for its batches.
* A change row that names the wrong concept, an unknown source, or a source without its facts is refused.
* Every scope note this batch writes that names another process has a sentence naming it back, unless the two are
  parent and child (the quality bar, point 4).
* The taxonomy gate (DSBP-DEC-0045) holds: every check_taxonomy.py failure is one taxonomy-known.csv lists.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes
  that comparison over from B3's.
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
from rdflib.namespace import DCTERMS, SKOS, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

# Loaded by path: B3's folder also has a build_candidate.py, and B5's script puts B3's folder on sys.path.
_spec = importlib.util.spec_from_file_location("b5_build_candidate", HERE / "build_candidate.py")
b5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b5)

IGNORE = frozenset({SKOS.notation})


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b3():
    return b5.build_b3()


@pytest.fixture(scope="module")
def built():
    return b5.build()


@pytest.fixture(scope="module")
def changes():
    return b5.read_changes()


@pytest.fixture(scope="module")
def sources():
    return b5.read_sources()


def copy(g):
    """A copy that keeps the prefixes, so that it serializes as the original does."""
    out = rdflib.Graph()
    for prefix, ns in g.namespaces():
        out.bind(prefix, ns, override=True, replace=True)
    for t in g:
        out.add(t)
    return out


def concept(cid: str) -> URIRef:
    return URIRef(d.NEW_PROC + cid)


# Before and after ---------------------------------------------------------------------------------------------------

def test_b3s_core_fails_v4_and_v6(baseline, b3):
    g, rows, _ = b3
    assert len(d.structure(g)) == 2
    assert len(d.evidence(baseline, g, rows)) == 8


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved = built
    # V1 reads this tree's 1.2 releases, which the runner's correction cut changes, so it is left to the pinned
    # test_v1_passes_on_the_real_releases (scripts/pinned-tests.txt), which a cut tree deselects.
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows) == []


def test_every_changed_concept_has_a_change_note_and_no_internal_source(built, changes):
    g, _, _ = built
    for c in changes:
        if c["change"] == "exclude":
            continue
        s = concept(c["id"])
        assert any(b5.DECISION in str(n) and c["decision"] in str(n) for n in g.objects(s, SKOS.changeNote)), c["id"]
        assert not any(d.INTERNAL_SOURCE.search(str(x)) for x in g.objects(s, DCTERMS.source)), c["id"]


def test_each_row_writes_its_definition_scope_notes_editorial_note_and_sources(b3, built, changes, sources):
    before, after = b3[0], built[0]
    for c in (c for c in changes if c["change"] != "exclude"):
        s = concept(c["id"])
        old_def = before.value(s, SKOS.definition)
        assert after.value(s, SKOS.definition) == (Literal(c["definition"], lang="en") if c["definition"] else old_def), c["id"]
        old_notes, notes = set(before.objects(s, SKOS.scopeNote)), set(after.objects(s, SKOS.scopeNote))
        note = Literal(c["scope_note"], lang="en")
        expected = {"replace": {note}, "append": old_notes | {note}, "none": old_notes}[c["scope_mode"]]
        assert notes == expected, c["id"]
        editorial = set(after.objects(s, SKOS.editorialNote)) - set(before.objects(s, SKOS.editorialNote))
        assert editorial == ({Literal(c["editorial_note"], lang="en")} if c["editorial_note"] else set()), c["id"]
        cited = set(after.objects(s, DCTERMS.source))
        for key in b5.source_keys(c):
            src, iri = sources[key], URIRef(sources[key]["url"])
            assert iri in cited, (c["id"], key)
            assert after.value(iri, DCTERMS.title) == Literal(src["title"], lang="en"), key
            assert after.value(iri, DCTERMS.publisher) == Literal(src["publisher"], lang="en"), key
            assert after.value(iri, DCTERMS.hasVersion) == Literal(src["version"], lang="en"), key
            assert after.value(iri, d.DSBP.accessDate) == Literal(src["access_date"], datatype=XSD.date), key
            assert (after.value(iri, DCTERMS.issued) == b5.issued(src["issued"])) if src["issued"] else \
                after.value(iri, DCTERMS.issued) is None, key
        kept = {x for x in before.objects(s, DCTERMS.source) if not d.INTERNAL_SOURCE.search(str(x))}
        assert cited == kept | {URIRef(sources[k]["url"]) for k in b5.source_keys(c)}, c["id"]


def test_the_excluded_concept_leaves_the_core_and_the_map_says_why(built, changes):
    g, rows, _ = built
    for c in (c for c in changes if c["change"] == "exclude"):
        s = concept(c["id"])
        assert (s, None, None) not in g and (None, None, s) not in g
        row = next(r for r in rows if r["status"] == "excluded" and c["decision"] in r["note"]
                   and c["evidence"] in r["note"])
        assert row["new_iri"] == ""


def test_v3_fails_when_a_concept_the_batch_does_not_list_changes(baseline, built):
    g, rows, approved = built
    g = copy(g)
    g.set((concept("DSBP-P-000003"), SKOS.definition, Literal("Edited.", lang="en")))
    fails = d.only_approved_changed(baseline, g, rows, approved, IGNORE)
    assert len(fails) == 1, fails
    assert fails[0].startswith("V3: ") and "(now DSBP-P-000003) changed but is not on the approved list" in fails[0]


def test_v6_fails_when_a_cited_source_loses_its_access_date(baseline, built, sources):
    g, rows, _ = built
    g = copy(g)
    g.remove((URIRef(sources["iso-31000"]["url"]), d.DSBP.accessDate, None))
    assert any("Enterprise" in f or "DSBP-P-000711" in f for f in d.evidence(baseline, g, rows))


# The change list and the source list --------------------------------------------------------------------------------

def test_a_row_with_the_wrong_label_is_refused(b3, changes, sources):
    g, rows, _ = b3
    bad = dict(changes[0], label="Not its label")
    with pytest.raises(ValueError, match="not 'Not its label'"):
        b5.apply(copy(g), [dict(r) for r in rows], [bad], sources)


def test_a_row_for_a_concept_b3_lacks_is_refused(b3, changes, sources):
    g, rows, _ = b3
    with pytest.raises(ValueError, match="not a concept"):
        b5.apply(copy(g), [dict(r) for r in rows], [dict(changes[0], id="DSBP-P-000999")], sources)


def test_an_unknown_change_kind_is_refused(tmp_path):
    path = tmp_path / "changes.csv"
    text = b5.CHANGES.read_text(encoding="utf-8").splitlines()
    path.write_text("\n".join([text[0], text[1].replace(",rewrite,", ",retitle,", 1)]) + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="unknown change"):
        b5.read_changes(path)


def write_rows(path, rows):
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


BAD_ROWS = {
    "a definition on a reciprocal row": ("DSBP-P-000021", dict(definition="Assign it."), "may not carry a definition"),
    "sources on a scope row": ("DSBP-P-000678", dict(sources="iso-31000"), "may not carry sources"),
    "a rewrite without sources": ("DSBP-P-000002", dict(sources=""), "needs sources"),
    "an add without a definition": ("DSBP-P-000708", dict(definition=""), "needs a definition"),
    "a replace with no scope note": ("DSBP-P-000694", dict(scope_note=""), "needs a scope note"),
    "a none mode with a scope note": ("DSBP-P-000128", dict(scope_note="Dropped."), "may not carry a scope note"),
    "an exclude that replaces": ("DSBP-P-000103", dict(scope_mode="replace"), "may not use scope mode"),
    "a malformed decision": ("DSBP-P-000021", dict(decision="DEC-49"), "is not a list of DSBP-DEC IDs"),
}


@pytest.mark.parametrize("case", sorted(BAD_ROWS))
def test_a_row_that_breaks_the_rules_of_its_kind_is_refused(changes, tmp_path, case):
    cid, edit, message = BAD_ROWS[case]
    rows = [dict(r, **edit) if r["id"] == cid else dict(r) for r in changes]
    with pytest.raises(ValueError, match=message):
        b5.read_changes(write_rows(tmp_path / "changes.csv", rows))


def test_two_rows_for_one_concept_are_refused(changes, tmp_path):
    with pytest.raises(ValueError, match="same concept"):
        b5.read_changes(write_rows(tmp_path / "changes.csv", [dict(r) for r in changes] + [dict(changes[0])]))


@pytest.mark.parametrize("field", ["key", "url"])
def test_two_sources_with_one_key_or_web_address_are_refused(sources, tmp_path, field):
    rows = [dict(r) for r in sources.values()]
    rows[1][field] = rows[0][field]
    with pytest.raises(ValueError, match="share a key or a web address"):
        b5.read_sources(write_rows(tmp_path / "sources.csv", rows))


@pytest.mark.parametrize("text", ["2026-13", "2026-02-31", "2026", "26-02-01"])
def test_an_issue_date_that_is_not_a_real_month_or_date_is_refused(text):
    with pytest.raises(ValueError, match="neither a month"):
        b5.issued(text)


def test_an_access_date_that_is_not_a_real_date_is_refused(sources, tmp_path):
    rows = [dict(r) for r in sources.values()]
    rows[0]["access_date"] = "2026-11-31"
    with pytest.raises(ValueError, match="is not a date"):
        b5.read_sources(write_rows(tmp_path / "sources.csv", rows))


def test_a_map_row_with_no_baseline_iri_is_skipped_when_mapping_ids(b3, changes, sources):
    g, rows, _ = b3
    rows = [dict(r) for r in rows] + [dict(baseline_iri="", new_iri=str(concept("DSBP-P-000708")), status="new",
                                           note="")]
    assert "DSBP-P-000708" in b5.apply(copy(g), rows, [c for c in changes if c["id"] == "DSBP-P-000708"], sources)


def test_every_source_key_is_listed_and_every_listed_source_is_cited(changes, sources):
    cited = {k for c in changes for k in b5.source_keys(c)} | {"iso-690"}  # iso-690: dsbp:accessDate's source
    assert cited == set(sources)


def test_every_source_has_the_facts_v6_asks_for(sources):
    for key, s in sources.items():
        assert s["url"].startswith("https://") and s["title"] and s["publisher"] and s["version"], key
        assert d._is_date(s["access_date"]), key
        assert not s["issued"] or b5.issued(s["issued"]) is not None, key


def test_every_rewrite_or_add_has_a_definition_and_a_public_source(changes):
    for c in changes:
        if c["change"] in ("rewrite", "add"):
            assert c["definition"] and b5.source_keys(c), c["id"]
            assert b5.DECISION_IDS.fullmatch(c["decision"]), c["id"]


def test_the_access_date_property_is_an_annotation_property_with_no_range(built):
    # A datatype property with the range xsd:date stops the reasoner (check V8): xsd:date is not in the OWL 2
    # datatype map, and HermiT reasons over that map only.
    g, _, _ = built
    p = d.DSBP.accessDate
    assert (p, rdflib.RDF.type, rdflib.OWL.AnnotationProperty) in g
    assert (p, rdflib.RDFS.range, None) not in g and (p, rdflib.RDFS.domain, None) not in g
    assert g.value(p, SKOS.definition) is not None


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


# Reciprocal scope notes (quality bar, point 4) ----------------------------------------------------------------------

def named_processes(g: rdflib.Graph, text: str, own: URIRef) -> set[URIRef]:
    """The processes whose label the text names. A longer label wins over a shorter one inside it."""
    found = set()
    for label, s in sorted(((str(g.value(s, SKOS.prefLabel)), s) for s in d.processes(g)), key=lambda x: -len(x[0])):
        pattern = r"(?<!\w)(?<!& )" + re.escape(label) + r"(?!\w)(?! &)"
        if re.search(pattern, text):
            text = re.sub(pattern, " ", text)
            if s != own:
                found.add(s)
    return found


def unreciprocated(g: rdflib.Graph, changes: list[dict]) -> list[str]:
    """For each scope note a row writes, as it stands in the graph: each process it names, other than a parent or a
    child, must name the row's concept back in one of its own scope notes, by the same label matching."""
    missing = []
    for c in changes:
        if c["change"] == "exclude" or not c["scope_note"]:
            continue
        s = concept(c["id"])
        note = Literal(c["scope_note"], lang="en")
        if (s, SKOS.scopeNote, note) not in g:
            missing.append(f"{c['id']}: its scope note is not in the core")
            continue
        for o in named_processes(g, str(note), s):
            if (s, SKOS.broader, o) in g or (o, SKOS.broader, s) in g:
                continue
            back = " ".join(str(x) for x in g.objects(o, SKOS.scopeNote))
            if s not in named_processes(g, back, o):
                missing.append(f"{c['id']} names {d.local_id(str(o))}, whose scope note does not name it back")
    return missing


def test_a_label_inside_a_longer_label_is_not_a_mention(built):
    # "Trading" inside "Supply & Trading", or "Supply" before " & Trading", names Supply & Trading only.
    g = built[0]
    found = named_processes(g, "Buying it belongs to Supply & Trading.", concept("DSBP-P-000002"))
    assert found == {concept("DSBP-P-000229")}


def test_every_scope_note_that_names_a_process_is_named_back(built, changes):
    assert unreciprocated(built[0], changes) == []


def test_the_reciprocal_check_catches_a_missing_sentence(built, changes):
    g = copy(built[0])
    refining = concept("DSBP-P-000684")
    for n in list(g.objects(refining, SKOS.scopeNote)):
        if "Lubricants & Specialties" in str(n):
            g.remove((refining, SKOS.scopeNote, n))
    assert unreciprocated(g, changes) == [
        "DSBP-P-000712 names DSBP-P-000684, whose scope note does not name it back",
        "DSBP-P-000713 names DSBP-P-000684, whose scope note does not name it back",
        "DSBP-P-000684: its scope note is not in the core"]


# The taxonomy gate (DSBP-DEC-0045) ----------------------------------------------------------------------------------

TAXONOMY = HERE.parents[2] / "skills" / "ontology" / "scripts" / "check_taxonomy.py"
KNOWN = HERE / "taxonomy-known.csv"
CODE_PROPERTIES = (str(d.CORE.evidenceRow), str(d.CORE.sourceRow), str(DCTERMS.identifier))


def taxonomy_failures(graph: rdflib.Graph, tmp_path) -> list[str]:
    path = tmp_path / "candidate.ttl"
    graph.serialize(path, format="turtle")
    out = subprocess.run([sys.executable, str(TAXONOMY), *(f"--code-property={c}" for c in CODE_PROPERTIES), str(path)],
                         capture_output=True, text=True)
    fails = [line[len("FAIL "):] for line in out.stdout.splitlines() if line.startswith("FAIL ")]
    assert out.returncode == (1 if fails else 0), out.stderr
    assert out.stderr.strip() == (f"{len(fails)} check(s) failed" if fails else ""), out.stderr
    return fails


def known_taxonomy_failures() -> list[dict]:
    with KNOWN.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def unlisted_taxonomy_failures(failures: list[str]) -> tuple[list[str], dict[str, int]]:
    known = known_taxonomy_failures()
    counts = {row["id"]: 0 for row in known}
    unlisted = []
    for failure in failures:
        hits = [row["id"] for row in known if re.fullmatch(row["pattern"], failure)]
        if len(hits) == 1:
            counts[hits[0]] += 1
        else:
            unlisted.append(failure)
    return unlisted, {row["id"]: counts[row["id"]] for row in known if counts[row["id"]] != int(row["count"])}


def test_the_core_fails_check_taxonomy_only_where_listed(built, tmp_path):
    assert unlisted_taxonomy_failures(taxonomy_failures(built[0], tmp_path)) == ([], {})


def test_the_taxonomy_gate_catches_an_untagged_source_fact(built, sources, tmp_path):
    g = copy(built[0])
    iri = URIRef(sources["nist-csf-2"]["url"])
    g.set((iri, DCTERMS.publisher, Literal("National Institute of Standards and Technology")))
    unlisted, miscounted = unlisted_taxonomy_failures(taxonomy_failures(g, tmp_path))
    assert len(unlisted) == 1 and unlisted[0].startswith("untagged:") and "csrc.nist.gov" in unlisted[0], unlisted
    assert miscounted == {}, miscounted


def test_every_known_taxonomy_failure_names_the_batch_that_fixes_it():
    for row in known_taxonomy_failures():
        assert row["reason"] and row["fixed_by"], row["id"]


# The definition review ----------------------------------------------------------------------------------------------

def test_the_definition_review_covers_every_row(changes):
    review = (HERE / "definition-review.md").read_text(encoding="utf-8")
    reviewed = set(re.findall(r"^\| `(DSBP-P-\d{6})`", review, re.M))
    assert reviewed == {c["id"] for c in changes}
    assert re.search(r"^\| `dsbp:accessDate`", review, re.M), "the property this batch declares has no row"


# The applied batch: the release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050) -----------

RELEASE = HERE.parents[1]
RELEASE_FILES = {"--out": RELEASE / "ontology" / "core" / "core.ttl",
                 "--map-out": RELEASE / "migration" / "core-process-map.csv",
                 "--approved-out": RELEASE / "migration" / "core-approved.txt"}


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


def test_the_release_map_has_its_columns_and_unix_line_ends():
    data = RELEASE_FILES["--map-out"].read_bytes()
    assert data.splitlines()[0] == b"baseline_iri,new_iri,status,note"
    assert b"\r" not in data


def test_the_release_approved_list_is_the_batch_list(built):
    assert d.read_approved(RELEASE_FILES["--approved-out"]) == built[2]


def test_b3s_approved_list_is_gone():
    assert not (RELEASE / "migration" / "core-b3-approved.txt").exists()
