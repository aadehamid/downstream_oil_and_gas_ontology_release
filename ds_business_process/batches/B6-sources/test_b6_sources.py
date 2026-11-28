"""Tests for batch B6, written before the change (validation first, DSBP-DEC-0011).

* On B5's core, 1.2's 47 checked sources still carry minted IRIs and the private workbook is cited; on the core this
  batch builds, each moved source's IRI is the web address that was opened, every citation follows it, and the
  workbook is gone. Checks V1 to V4 and V6 to V8 pass, and V5 finds fewer company-namespace IRIs.
* A source the page could not be read for has no access date, so check V6 refuses it for a new definition.
* The register is refused when a row has an unknown disposition, an access date that does not fit it, or a web
  address another row has.
* The taxonomy gate (DSBP-DEC-0045) holds.
* The release files are what build_candidate.py writes, byte for byte (DSBP-DEC-0050). This batch's test takes that
  comparison over from B5's.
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

_spec = importlib.util.spec_from_file_location("b6_build_candidate", HERE / "build_candidate.py")
b6 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b6)

IGNORE = frozenset({SKOS.notation})


@pytest.fixture(scope="module")
def baseline():
    return d.load(d.BASELINE_CORE)


@pytest.fixture(scope="module")
def b5():
    return b6.B5.build()


@pytest.fixture(scope="module")
def built():
    return b6.build()


@pytest.fixture(scope="module")
def register():
    return b6.read_register()


def copy(g):
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def old(r: dict) -> URIRef:
    return URIRef(b6.OLD_SOURCE + r["id"])


# Before and after ---------------------------------------------------------------------------------------------------

def test_b5s_core_has_the_minted_sources_and_the_workbook(b5, register):
    g = b5[0]
    assert all((old(r), RDF.type, DCTERMS.BibliographicResource) in g for r in register)
    assert (None, DCTERMS.source, b6.WORKBOOK) in g


def test_the_built_core_passes_the_release_checks(baseline, built):
    g, rows, approved = built
    # V1 reads this tree's 1.2 releases, which the runner's correction cut changes, so it is left to the pinned
    # test_v1_passes_on_the_real_releases (scripts/pinned-tests.txt), which a cut tree deselects.
    assert d.nothing_lost(baseline, rows, g) == []
    assert d.only_approved_changed(baseline, g, rows, approved, IGNORE) == []
    assert d.structure(g) == []
    assert d.evidence(baseline, g, rows) == []
    assert d.relationships_kept(baseline, g, rows) == []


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


def test_v5_finds_fewer_company_terms(b5, built):
    assert len(d.company_neutral(built[0])) < len(d.company_neutral(b5[0]))


def test_each_moved_source_takes_its_web_address_and_keeps_every_citation(b5, built, register):
    before, after = b5[0], built[0]
    for r in register:
        cited = set(before.subjects(DCTERMS.source, old(r)))
        if r["disposition"] in b6.MOVES:
            new = URIRef(r["url"])
            assert (old(r), None, None) not in after and (None, None, old(r)) not in after, r["id"]
            assert set(after.subjects(DCTERMS.source, new)) == cited, r["id"]
            assert str(after.value(new, DCTERMS.title)) == r["title"], r["id"]
        else:
            assert set(after.subjects(DCTERMS.source, old(r))) == cited, r["id"]


def test_the_workbook_is_gone(built):
    g = built[0]
    assert (b6.WORKBOOK, None, None) not in g and (None, None, b6.WORKBOOK) not in g


def test_a_checked_source_is_public_and_an_unchecked_one_is_not(built, register):
    g = built[0]
    for r in register:
        if r["disposition"] not in b6.MOVES:
            continue
        missing = d._public(g, URIRef(r["url"]))
        if r["disposition"] == "unverified":
            assert missing == ["access date (as a date, such as 2026-11-27)"], r["id"]
        else:
            assert missing == [], r["id"]


def test_v6_refuses_an_unverified_source_for_a_new_definition(baseline, built, register):
    g, rows, _ = built
    g = copy(g)
    unread = next(r for r in register if r["disposition"] == "unverified")
    s = URIRef(d.NEW_PROC + "DSBP-P-000003")
    for src in list(g.objects(s, DCTERMS.source)):
        g.remove((s, DCTERMS.source, src))
    g.set((s, SKOS.definition, Literal("A new definition.", lang="en")))
    g.add((s, DCTERMS.source, URIRef(unread["url"])))
    assert any("DSBP-P-000003" in f for f in d.evidence(baseline, g, rows))


# The register -------------------------------------------------------------------------------------------------------

def write(tmp_path, rows):
    path = tmp_path / "register.csv"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return path


def test_an_unknown_disposition_is_refused(tmp_path, register):
    with pytest.raises(ValueError, match="unknown disposition"):
        b6.read_register(write(tmp_path, [dict(register[0], disposition="probably")]))


def test_an_unverified_row_with_an_access_date_is_refused(tmp_path, register):
    r = next(r for r in register if r["disposition"] == "unverified")
    with pytest.raises(ValueError, match="access date"):
        b6.read_register(write(tmp_path, [dict(r, access_date="2026-11-28")]))


def test_a_verified_row_without_an_access_date_is_refused(tmp_path, register):
    r = next(r for r in register if r["disposition"] == "verified")
    with pytest.raises(ValueError, match="access date"):
        b6.read_register(write(tmp_path, [dict(r, access_date="")]))


def test_two_rows_with_one_web_address_are_refused(tmp_path, register):
    a, b = [r for r in register if r["disposition"] == "verified"][:2]
    with pytest.raises(ValueError, match="share a web address"):
        b6.read_register(write(tmp_path, [a, dict(b, url=a["url"])]))


def test_the_register_covers_every_minted_source_but_the_deferred_ones(b5, register):
    g = b5[0]
    minted = {d.local_id(str(o)) for o in g.objects(None, DCTERMS.source) if str(o).startswith(b6.OLD_SOURCE)}
    deferred = {"src-apqc-pcf-001", "step3c-definition-workbook"}  # APQC waits for Step 0's re-check
    assert {r["id"] for r in register} == minted - deferred


def test_every_dated_fact_is_a_date_and_every_note_says_why(register):
    for r in register:
        assert not r["access_date"] or d._is_date(r["access_date"]), r["id"]
        assert not r["issued"] or re.fullmatch(r"\d{4}(-\d{2}(-\d{2})?)?", r["issued"]), r["id"]
        if r["disposition"] not in ("verified",):
            assert r["note"], r["id"]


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


def unlisted_taxonomy_failures(failures: list[str]) -> tuple[list[str], dict[str, int]]:
    with KNOWN.open(encoding="utf-8") as fh:
        known = list(csv.DictReader(fh))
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
