"""Tests for batch B46, the transport-mode module, written before the module was built (validation first,
DSBP-DEC-0011).

The owner approved the module on 2026-12-02 ("All as recommended", answering the coordinator's first call: keep the
office lanes and also build a transport-mode module for pipeline, marine, rail and truck). It is a new module with no
1.2 predecessor, so the module checks that compare with a 1.2 release (V1 to V3, V7 and V9 in module mode) have nothing
to compare; these tests run the checks that read the module alone (V4 with its shapes over the module and the predecessor
core, V5, V6 and V8) and the batch's own checks:

* T-1 no IRI under https://w3id.org/mpc/ and no company term in the module, its shapes or its manifest.
* T-2 the code list holds exactly the five values (pipeline, marine, rail, truck, terminal transfer), each with one
  label, one notation, one definition, its scheme and its top-concept link, and the list names them all.
* T-3 every definition in the module cites a complete public source (V6, every definition counted as new), and every
  source the module cites is a tier 1 source listed in this batch's or batch B32's sources.csv.
* T-4 every term the term check lists is word for word in its concept's definition, its passage words are word for
  word in the evidence row's passage, and every content word of each checked definition is inside some listed term.
* T-5 the placements are exactly placements.csv's placed rows: each on a process of the working core whose label
  names its mode; every core process whose label names a mode is either placed or excluded with a reason.
* T-6 the module adds nothing about a core process but its transport mode, and changes no core file.
* T-7 the shapes conform on the module and the working core, and reject a value outside the list and a value with no
  notation.
* T-8 HermiT finds the module consistent (V8).
* T-9 the written files are what build_candidate.py writes, byte for byte, and the manifest's hashes match them.
* T-11 a scope note that names a tax term of 26 CFR 48.4081-1 also names its limit, taxable fuel.
* T-10 the decision row DSBP-DEC-0126 cites the owner's answer of 2026-12-02 and states the figures computed here.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import migration_map  # validation/migration_map.py, which ds_business_process/conftest.py loads

import pytest
import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

_spec = importlib.util.spec_from_file_location("b46_build_candidate", HERE / "build_candidate.py")
b46 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b46)

MODES = {"pipeline": "Pipeline", "marine": "Marine", "rail": "Rail", "truck": "Truck",
         "terminal-transfer": "Terminal Transfer"}
# What a label must say to name each mode, read as whole words in any letter case.
MODE_WORDS = {"pipeline": r"\bpipelines?\b", "marine": r"\b(marine|vessels?|barges?|tankers?)\b",
              "rail": r"\b(rail|railcars?)\b", "truck": r"\btrucks?\b", "terminal-transfer": r"\b(terminal|rack)\b"}
DECISION = "DSBP-DEC-0126"
STOP = {"the", "of", "and", "or", "a", "an", "by", "in", "on", "into", "at", "to", "as", "such", "with", "that",
        "those", "their", "them", "its", "any", "other", "than", "not", "is", "be", "for", "from", "between", "through",
        "two", "one", "means", "which"}


# This batch built for release 1.0.0, so V5 applies that release's company-terms register; 1.0.1 added terms
# (DSBP-DEC-0427).
V5_REGISTER = "1.0.0"


def read_csv(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


@pytest.fixture(scope="module")
def core():
    return b46.historical_core()


@pytest.fixture(scope="module")
def outputs():
    return b46.build()


@pytest.fixture(scope="module")
def module(outputs):
    return rdflib.Graph().parse(data=outputs["module"], format="turtle")


def copy(g: rdflib.Graph) -> rdflib.Graph:
    out = rdflib.Graph()
    for t in g:
        out.add(t)
    return out


def mode(slug: str) -> URIRef:
    return URIRef(f"{d.DSBP}transport-mode/{slug}")


def proc(ident: str) -> URIRef:
    return URIRef(f"{d.NEW_PROC}{ident}")


# T-1 ---------------------------------------------------------------------------------------------------------------

def t1(module: rdflib.Graph, texts: list[str]) -> list[str]:
    fails = [f"old namespace in {t[:40]!r}" for t in texts if "w3id.org/mpc" in t]
    fails += [str(x) for t in module for x in t if isinstance(x, URIRef) and "w3id.org/mpc" in str(x)]
    return fails + d.company_neutral(module, register=V5_REGISTER)


def test_t1_no_old_namespace_or_company_name(module, outputs):
    assert t1(module, [outputs["module"], outputs["shapes"], outputs["manifest"]]) == []


def test_t1_fails_on_a_copy_with_a_company_name(module):
    bad = copy(module)
    bad.add((mode("pipeline"), SKOS.example, Literal("XPIMS movements", lang="en")))
    assert t1(bad, [])
    assert t1(module, ["https://w3id.org/mpc/core/"])


# T-2 ---------------------------------------------------------------------------------------------------------------

def t2(module: rdflib.Graph) -> list[str]:
    fails = []
    values = set(module.subjects(RDF.type, d.DSBP.TransportMode))
    if values != {mode(s) for s in MODES}:
        fails.append(f"the values are {sorted(d.local_id(str(v)) for v in values)}, not the five modes")
    if set(module.objects(d.DSBP.TransportModes, SKOS.hasTopConcept)) != {mode(s) for s in MODES}:
        fails.append("the code list does not name exactly the five values as its top concepts")
    for slug, label in MODES.items():
        v = mode(slug)
        labels = list(module.objects(v, SKOS.prefLabel))
        if labels != [Literal(label, lang="en")]:
            fails.append(f"{slug}: label {labels}")
        for p in (SKOS.notation, SKOS.definition):
            if len(list(module.objects(v, p))) != 1:
                fails.append(f"{slug}: {len(list(module.objects(v, p)))} values of {p}")
        if (v, SKOS.inScheme, d.DSBP.TransportModes) not in module:
            fails.append(f"{slug}: not in the code list")
        if (v, SKOS.topConceptOf, d.DSBP.TransportModes) not in module:
            fails.append(f"{slug}: not a top concept of the code list")
    return fails


def test_t2_five_values(module):
    assert t2(module) == []


def test_t2_fails_on_a_copy_with_a_sixth_value_or_a_second_label(module):
    bad = copy(module)
    bad.add((mode("air"), RDF.type, d.DSBP.TransportMode))
    assert any("not the five modes" in f for f in t2(bad))
    bad = copy(module)
    bad.add((mode("rail"), SKOS.prefLabel, Literal("Railroad", lang="en")))
    assert any(f.startswith("rail: label") for f in t2(bad))


# T-3 ---------------------------------------------------------------------------------------------------------------

def listed_sources() -> dict[str, dict]:
    rows = read_csv("sources.csv")
    for key, batch in b46.REUSED_SOURCES.items():
        with (HERE.parent / batch / "sources.csv").open(newline="", encoding="utf-8") as fh:
            rows += [r for r in csv.DictReader(fh) if r["key"] == key]
    return {r["url"]: r for r in rows}


def t3(module: rdflib.Graph) -> list[str]:
    fails = d.evidence(rdflib.Graph(), module, [])
    listed = listed_sources()
    for s, src in module.subject_objects(DCTERMS.source):
        row = listed.get(str(src))
        if row is None:
            fails.append(f"{d.local_id(str(s))} cites {src}, which no sources.csv lists")
        elif row["tier"] != "1":
            fails.append(f"{d.local_id(str(s))} cites {row['key']}, tier {row['tier']}, not tier 1")
    return fails


def test_t3_every_definition_cites_a_complete_tier_1_source(module):
    assert t3(module) == []


def test_t3_fails_on_a_copy_with_an_unlisted_source_or_no_access_date(module):
    bad = copy(module)
    bad.add((mode("rail"), DCTERMS.source, URIRef("https://example.org/rail")))
    assert any("no sources.csv lists" in f for f in t3(bad))
    bad = copy(module)
    for src in set(bad.objects(None, DCTERMS.source)):
        bad.remove((src, d.DSBP.accessDate, None))
    assert any(f.startswith("V6:") for f in t3(bad))


# T-4 ---------------------------------------------------------------------------------------------------------------

def checked_definitions(module: rdflib.Graph) -> dict[str, str]:
    out = {slug: str(module.value(mode(slug), SKOS.definition)) for slug in MODES}
    for name in ("TransportMode", "TransportModes"):
        out[name] = str(module.value(d.DSBP[name], SKOS.definition))
    return out


def t4(definitions: dict[str, str], terms: list[dict], evidence: dict[str, str]) -> list[str]:
    fails = []
    for r in terms:
        text = definitions.get(r["concept"])
        if text is None:
            fails.append(f"{r['concept']}: not a checked concept")
            continue
        if r["term"] not in text:
            fails.append(f"{r['concept']}: the term {r['term']!r} is not in its definition")
        passage = evidence.get(r["evidence_id"])
        if passage is None:
            fails.append(f"{r['concept']}: no evidence row {r['evidence_id']}")
        elif r["passage_words"] not in passage:
            fails.append(f"{r['concept']}: {r['passage_words']!r} is not in {r['evidence_id']}'s passage")
    for concept, text in definitions.items():
        covered = {w.lower() for r in terms if r["concept"] == concept for w in re.findall(r"[A-Za-z/-]+", r["term"])}
        for word in re.findall(r"[A-Za-z/-]+", text):
            if word.lower() not in STOP and word.lower() not in covered:
                fails.append(f"{concept}: the word {word!r} of its definition is in no checked term")
    return fails


def evidence_passages() -> dict[str, str]:
    return {r["evidence_id"]: r["passage"] for r in read_csv("evidence.csv")}


def test_t4_every_term_of_every_definition_is_backed(module):
    assert t4(checked_definitions(module), read_csv("term-check.csv"), evidence_passages()) == []


def test_t4_fails_on_an_unbacked_word_or_a_misquoted_passage(module):
    defs = checked_definitions(module)
    defs["rail"] += " Includes unit trains."
    assert any("'unit'" in f for f in t4(defs, read_csv("term-check.csv"), evidence_passages()))
    passages = evidence_passages()
    passages["E-174.1"] = passages["E-174.1"].replace("in or on rail cars", "by railroad")
    assert any("E-174.1" in f for f in t4(checked_definitions(module), read_csv("term-check.csv"), passages))


def test_t4_every_evidence_row_names_a_listed_source():
    keys = {r["key"] for r in listed_sources().values()}
    assert sorted({r["source_key"] for r in read_csv("evidence.csv")} - keys) == []


READ_VIA = {"ecfr-": "eCFR's versioner API (full text of 2026-11-27) and its versions list",
            "eia-": "the live page, opened on the access date"}


def test_t4_each_evidence_row_says_how_its_own_source_was_read():
    """An eCFR section was read through eCFR's versioner API, an EIA page live (DSBP-DEC-0126, PR-review fix)."""
    rows = read_csv("evidence.csv")
    kinds = {r["source_key"]: next((k for k in READ_VIA if r["source_key"].startswith(k)), None) for r in rows}
    assert sorted(key for key, kind in kinds.items() if kind is None) == []
    assert [r["evidence_id"] for r in rows if r["read_via"] != READ_VIA[kinds[r["source_key"]]]] == []
    assert sum(1 for r in rows if kinds[r["source_key"]] == "eia-") == 6


# T-5 ---------------------------------------------------------------------------------------------------------------

def label_hits(core: rdflib.Graph) -> dict[str, set[str]]:
    out = {}
    for p in d.processes(core):
        label = str(core.value(p, SKOS.prefLabel))
        hits = {slug for slug, pat in MODE_WORDS.items() if re.search(pat, label, re.I)}
        if hits:
            out[d.local_id(str(p))] = hits
    return out


def t5(module: rdflib.Graph, core: rdflib.Graph, rows: list[dict]) -> list[str]:
    fails = []
    placed = {(r["process"], r["mode"]) for r in rows if r["status"] == "placed"}
    found = {(d.local_id(str(s)), d.local_id(str(o))) for s, o in module.subject_objects(d.DSBP.transportMode)}
    if found != placed:
        fails.append(f"placements differ from placements.csv: {sorted(found ^ placed)}")
    procs = {d.local_id(str(p)) for p in d.processes(core)}
    hits = label_hits(core)
    for p, m in sorted(found):
        if p not in procs:
            fails.append(f"{p} is not a process of the working core")
        elif m not in hits.get(p, set()):
            fails.append(f"{p}'s label does not name {m}")
    listed = {r["process"] for r in rows}
    fails += [f"{p}'s label names {sorted(h)} but placements.csv does not list it" for p, h in sorted(hits.items())
              if p not in listed]
    for r in rows:
        if r["status"] == "excluded" and not r["reason"].strip():
            fails.append(f"{r['process']} is excluded with no reason")
        if r["process"] in procs and r["label"] != str(core.value(proc(r["process"]), SKOS.prefLabel)):
            fails.append(f"{r['process']}: placements.csv's label is not the core's")
    return fails


def test_terminal_transfer_covers_loading_and_its_controls(module):
    transfer = mode("terminal-transfer")
    expected = {"DSBP-P-000427", "DSBP-P-000428", "DSBP-P-000430"}
    actual = {d.local_id(str(p)) for p in module.subjects(d.DSBP.transportMode, transfer)}
    assert actual == expected
    scheme_note = str(module.value(d.DSBP.TransportModes, SKOS.note))
    assert "Placement requires work specific to the method or terminal transfer." in scheme_note


def test_t5_placements_follow_the_labels(module, core):
    assert t5(module, core, read_csv("placements.csv")) == []


def test_t5_fails_on_a_dropped_moved_or_unlisted_placement(module, core):
    rows = read_csv("placements.csv")
    bad = copy(module)
    bad.remove((proc("DSBP-P-000311"), d.DSBP.transportMode, None))
    assert any("differ" in f for f in t5(bad, core, rows))
    bad = copy(module)
    bad.set((proc("DSBP-P-000311"), d.DSBP.transportMode, mode("truck")))
    assert any("does not name truck" in f for f in t5(bad, core, rows))
    assert any("does not list it" in f for f in t5(module, core, [r for r in rows if r["process"] != "DSBP-P-000556"]))


def test_t5_counts(module):
    rows = read_csv("placements.csv")
    assert len(list(module.subject_objects(d.DSBP.transportMode))) == b46.counts()["placements"]
    assert sum(r["status"] == "placed" for r in rows) == b46.counts()["placements"]


# T-6 ---------------------------------------------------------------------------------------------------------------

def test_t6_nothing_about_a_core_process_but_its_mode(module, core):
    procs = d.processes(core)
    extra = sorted((d.local_id(str(s)), str(p)) for s, p, _ in module if s in procs and p != d.DSBP.transportMode)
    assert extra == []


T6_OUTPUTS = {Path("ontology") / "transport-mode" / name
              for name in ("transport-mode.ttl", "transport-mode-shapes.ttl", "manifest.json")}


def t6_guarded() -> dict[str, str]:
    """The SHA-256 of every tracked file of the core, the migration folder (its receipt) and every module folder but
    this batch's, and of every file of the migration map, which Git ignores and only the owner's copy has
    (validation/migration_map.py)."""
    folders = ["ontology/core", "migration"] + sorted(
        f"ontology/{p.name}" for p in (DSBP_ROOT / "ontology").iterdir() if p.is_dir() and p.name != b46.MODULE)
    out = subprocess.run(["git", "ls-files", "-z", "--", *folders], cwd=DSBP_ROOT, capture_output=True)
    if out.returncode != 0:
        pytest.skip("git is not available to list the tracked files")
    names = [n for n in out.stdout.decode("utf-8").split("\0") if n]
    names += sorted(n.removeprefix("ds_business_process/") for n in migration_map.files())
    return {n: hashlib.sha256((DSBP_ROOT / n).read_bytes()).hexdigest() for n in names}


def test_t6_no_core_file_changes(core, tmp_path):
    """The build writes exactly the module's three named files and nothing else: no tracked file of the core, the
    migration folder or another module changes while it runs, and building the module leaves the core it reads as it
    was. The test reads the build itself, not the history, which a squash merge rewrites (DSBP-DEC-0126, the quick
    checks of 025c42a and 2de1c6f)."""
    assert {p.relative_to(DSBP_ROOT) for p in b46.OUT.values()} == T6_OUTPUTS
    guarded = t6_guarded()
    assert any(n.startswith("ontology/core/") for n in guarded)
    assert f"migration/{migration_map.RECEIPT}" in guarded
    assert any(n.startswith("migration/") and n != f"migration/{migration_map.RECEIPT}" for n in guarded) == (
        migration_map.present())
    subprocess.run([sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(tmp_path)], check=True, cwd=HERE)
    assert {p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file()} == T6_OUTPUTS
    assert t6_guarded() == guarded
    before = copy(core)
    b46.build_module(before)
    assert set(before) == set(core)


# T-7 ---------------------------------------------------------------------------------------------------------------

def shapes_fails(module: rdflib.Graph, shapes_text: str, core: rdflib.Graph, tmp_path: Path) -> list[str]:
    path = tmp_path / "shapes.ttl"
    path.write_text(shapes_text, encoding="utf-8")
    return [f for f in d.structure(module, path, core) if "SHACL" in f or "shape" in f.lower()]


def test_t7_shapes_conform(module, outputs, core, tmp_path):
    assert shapes_fails(module, outputs["shapes"], core, tmp_path) == []


def test_t7_shapes_reject_a_value_off_the_list_and_a_value_with_no_notation(module, outputs, core, tmp_path):
    bad = copy(module)
    bad.add((proc("DSBP-P-000311"), d.DSBP.transportMode, URIRef(f"{d.DSBP}lane/operations")))
    assert shapes_fails(bad, outputs["shapes"], core, tmp_path)
    bad = copy(module)
    bad.add((mode("air"), RDF.type, d.DSBP.TransportMode))
    bad.add((mode("air"), SKOS.inScheme, d.DSBP.TransportModes))
    bad.add((mode("air"), SKOS.prefLabel, Literal("Air", lang="en")))
    bad.add((mode("air"), SKOS.notation, Literal("air", datatype=rdflib.namespace.XSD.string)))
    bad.add((mode("air"), SKOS.definition, Literal("Transport by aircraft.", lang="en")))
    bad.add((proc("DSBP-P-000311"), d.DSBP.transportMode, mode("air")))
    assert shapes_fails(bad, outputs["shapes"], core, tmp_path)
    bad = copy(module)
    bad.remove((mode("rail"), SKOS.notation, None))
    assert shapes_fails(bad, outputs["shapes"], core, tmp_path)


# T-8 ---------------------------------------------------------------------------------------------------------------

def test_t8_consistent(module):
    if shutil.which("java") is None:
        pytest.skip("no Java for HermiT")
    assert d.logic(module) == []


# T-9 ---------------------------------------------------------------------------------------------------------------

def test_t9_builder_reproduces_the_merged_b46_snapshot(outputs):
    expected = {
        "manifest": "65a0a57102a9276e541281efe683ab656c7bf1cd2c34bb5c137176b5904c5819",
        "module": "7d36fe4f35cce29ba684742fb8036a65824ff8aa17bc22b514b7706757e9b5bc",
        "shapes": "be4e12a352531dc6d1af9704dc0c8b5cd4a8c0fe30591b5ffb240b0be3639147",
    }
    assert {key: hashlib.sha256(text.encode("utf-8")).hexdigest() for key, text in outputs.items()} == expected


def test_t9_manifest_hashes_match():
    m = json.loads(b46.OUT["manifest"].read_text(encoding="utf-8"))
    for name, digest in m["files"].items():
        assert hashlib.sha256((b46.OUT["manifest"].parent / name).read_bytes()).hexdigest() == digest
    assert m["module"] == "transport-mode" and m["baseline"] is None
    # B269 added DSBP-DEC-0427 when it rewrote the module header.
    assert m["decisions"] == [DECISION, b46.PLACEMENT_DECISION, "DSBP-DEC-0152", "DSBP-DEC-0117", "DSBP-DEC-0162",
                              "DSBP-DEC-0427"]
    assert set(m["requires"]) == {"core", "organization", "party"}


# T-10 --------------------------------------------------------------------------------------------------------------

def test_t10_decision_row_cites_the_owner_and_the_figures():
    text = (DSBP_ROOT / "registers" / "decision-register.md").read_text(encoding="utf-8")
    row = next((line for line in text.splitlines() if line.startswith(f"| {DECISION} |")), None)
    assert row is not None
    assert "All as recommended" in row and "2026-12-02" in row
    c = b46.counts()
    amendment = next(line for line in text.splitlines()
                     if line.startswith(f"| {b46.PLACEMENT_DECISION} |"))
    assert f"{c['placements']} placements" in amendment
    assert f"{c['excluded']} processes" in amendment
    assert b46.PLACEMENT_DECISION in row


# T-11 --------------------------------------------------------------------------------------------------------------

TAX_TERMS = ("bulk transfer", "bulk transfer/terminal system")


def t11(module: rdflib.Graph) -> list[str]:
    fails = []
    for slug in MODES:
        for note in module.objects(mode(slug), SKOS.scopeNote):
            text = str(note)
            if any(t in text for t in TAX_TERMS) and "taxable fuel (gasoline, diesel fuel and kerosene)" not in text:
                fails.append(f"{slug}: a scope note names a tax term without its taxable-fuel limit")
        if any(t in str(module.value(mode(slug), SKOS.definition)) for t in TAX_TERMS):
            fails.append(f"{slug}: its definition names a tax term")
    return fails


def test_t11_tax_terms_keep_their_limit(module):
    assert t11(module) == []


def test_t11_fails_on_a_note_without_the_limit(module):
    bad = copy(module)
    bad.set((mode("truck"), SKOS.scopeNote, Literal("A truck is not in the bulk transfer/terminal system.", lang="en")))
    assert t11(bad)
