"""Batch B48: the refining depth the owner approved on 2026-12-02, hydrocarbon accounting and inspection, applied on top
of batch B47 by script (DSBP-DEC-0128). It was built and reviewed on batch B37 and chained on B47, the last core batch
before it, when it was integrated on 2026-12-02; B37's script still lends it its readers and rules.

An outside industry review of 2026-12-02 found Refining thin: no process for hydrocarbon loss and yield accounting, and
none for risk-based inspection and corrosion work. The owner approved adding them ("All as recommended", item 3 of the
coordinator's five calls, 2026-12-02 17:44 UTC). This batch adds 6 processes: 3 at level 5 under Perform Production
Accounting (DSBP-P-000217), which already names the material balance, the yields and the loss in its definition, and 3
at level 4 under Manage Equipment Reliability and Maintenance (DSBP-P-000739), which already names the inspection of
process equipment. The files:

* `expected-changes.csv`: one row per new process in batch B3's columns, with the working key (`H-BAL`), the neutral
  ID from this batch's block, the label, the parent, the level, the evidence IDs and the definition;
* `evidence.csv`: one row per evidence ID, with the passage quoted from the opened page and its source's key;
* `sources.csv`: the sources new to the core, in the batches' columns;
* `scope-notes.csv`: the scope note of each new process, and for an existing process a sentence it gains (`append`).

Parallel batches build at the same time, so the IDs are not the next free ones: the integrator gave this batch the
block DSBP-P-000840 to DSBP-P-000859, and each row names its own ID, which the script refuses outside the block, when
two rows share it, or when the core or the migration map already holds it. Each new process is a skos:Concept in its
parent's scheme, with its label, definition, scope note, notation (its neutral ID), dsbp:taxonomyLevel, one
skos:broader link to its parent, a change note naming this batch's decision, and a dcterms:source for each source its
rows of `evidence.csv` name. A source new to the core gets its record as batch B5's script writes one; a source the
core holds is cited as it is.

It refuses what B37's script refuses for new processes and appended scope notes, and also a row whose ID is outside
the block, repeated or already held.

The migration, term, source and fact maps and the removals list are the core below's: a new process has no baseline
concept, so no map row. The approved list gains the 6 new IDs, the existing processes whose scope notes this batch
extends and the new source records. Its test fails when a written file differs by one byte from a fresh run
(DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0128"
EXPECTED = HERE / "expected-changes.csv"
EVIDENCE = HERE / "evidence.csv"
SOURCES = HERE / "sources.csv"
SCOPE_NOTES = HERE / "scope-notes.csv"
# The block of neutral IDs the integrator gave this batch (wave1/NUMBER-BLOCKS-2026-12-02.md).
BLOCK = range(840, 860)
ID = re.compile(r"^DSBP-P-(\d{6})$")
# The sources this batch cites that the core already holds, by this batch's key: their records stay as they are.
EXISTING = {
    "src-osha-psm-001": "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/"
                        "section-1910.119",
    "ei-hm31-3e": "https://www.energyinst.org/industry/publications/topics/hydrocarbon-management/"
                  "hm-31.-guide-to-hydrocarbon-management-in-petroleum-refinery-operations",
    "eia-refining-inputs-outputs": "https://www.eia.gov/energyexplained/oil-and-petroleum-products/"
                                   "refining-crude-oil-inputs-and-outputs.php",
}
LINK_ONLY: set[str] = set()
ADDED_NOTE = f"Added by batch B48 under {DECISION}."
SCOPE_NOTE = f"Scope note extended by batch B48 under {DECISION}."
MODES = {"new", "append"}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B37 = _load("b37_build_candidate", "B37-core-c2-processes")
# The core batch below this one. Re-chaining the batch on another changes this line only.
BELOW = _load("b47_build_candidate", "B47-handoff-chain")
B36 = B37.B36
B5 = B37.B5
MAP_COLUMNS = B37.MAP_COLUMNS
evidence_ids = B37.evidence_ids
_rows = B37._rows


def read_expected(path: Path = EXPECTED) -> list[dict]:
    """The new processes, refused as B36 refuses its own, and when a row's ID is not in the block or repeats."""
    rows = B36.read_expected(path)
    ids = [r["neutral_id"] for r in rows]
    for r in rows:
        m = ID.match(r["neutral_id"])
        if not m or int(m.group(1)) not in BLOCK:
            raise ValueError(f"{r['key']}: {r['neutral_id']!r} is not an ID of the block DSBP-P-{BLOCK[0]:06d} to "
                             f"DSBP-P-{BLOCK[-1]:06d}")
    if len(ids) != len(set(ids)):
        raise ValueError("two rows share a neutral ID")
    return rows


def read_evidence(path: Path = EVIDENCE) -> dict[str, dict]:
    rows = _rows(path)
    ids = [r["evidence_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("two evidence rows share an ID")
    for r in rows:
        if not r["source_key"].strip():
            raise ValueError(f"{r['evidence_id']}: an evidence row needs its source")
        if bool(r["passage"].strip()) == (r["source_key"] in LINK_ONLY):
            raise ValueError(f"{r['evidence_id']}: an evidence row needs its passage, except for a source cited by "
                             f"link and title only, which may have none")
    return {r["evidence_id"]: r for r in rows}


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's new sources, refused as B5 refuses its own, and when a key is also another batch's key or one of
    the core's sources this batch cites as they are."""
    sources = B5.read_sources(path)
    others = set(EXISTING)
    for other in sorted(HERE.parent.glob("*/sources.csv")):
        if other.parent != path.parent:
            others |= {r["key"] for r in _rows(other)}
    shared = sorted(set(sources) & others)
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is already another list's key")
    return sources


def read_scope_notes(path: Path = SCOPE_NOTES) -> list[dict]:
    rows = _rows(path)
    for r in rows:
        if r["mode"] not in MODES:
            raise ValueError(f"{r['target']}: unknown mode {r['mode']!r}")
        if not r["scope_note"].strip():
            raise ValueError(f"{r['target']}: a {r['mode']} row needs a scope note")
    seen = [(r["target"], r["mode"]) for r in rows]
    if len(seen) != len(set(seen)):
        raise ValueError("two scope-note rows share a target and a mode")
    return rows


def assign(g: rdflib.Graph, rows: list[dict], expected: list[dict]) -> dict[str, str]:
    """Working key -> the neutral ID its row names, refused when the core or the migration map already holds it."""
    held = {d.local_id(str(s)) for s in d.processes(g)}
    held |= {r["new_iri"].rsplit("/", 1)[-1] for r in rows if r.get("new_iri")}
    taken = sorted(r["neutral_id"] for r in expected if r["neutral_id"] in held)
    if taken:
        raise ValueError(f"{', '.join(taken)}: already held by the core or the migration map")
    return {r["key"]: r["neutral_id"] for r in expected}


def _cite(g: rdflib.Graph, node: URIRef, eid: str, evidence: dict[str, dict], sources: dict[str, dict],
          before: set) -> str:
    """Cites the source of one evidence row on node; returns the source's IRI."""
    key = evidence[eid]["source_key"]
    if key in sources:
        if URIRef(sources[key]["url"]) in before:
            raise ValueError(f"{key}: {sources[key]['url']} is already in the core below; cite it as it is")
        return B5.cite(g, node, sources[key])
    if key in EXISTING:
        iri = EXISTING[key]
        if URIRef(iri) not in before or g.value(URIRef(iri), d.DSBP.accessDate) is None:
            raise ValueError(f"{key}: {iri} is not a source of the core below with an access date")
        g.add((node, DCTERMS.source, URIRef(iri)))
        return iri
    raise ValueError(f"{eid}: its source {key!r} is neither a key of sources.csv nor one the core holds")


def _existing(g: rdflib.Graph, procs: set, target: str, label: str) -> URIRef:
    s = URIRef(d.NEW_PROC + target)
    if s not in procs or str(g.value(s, SKOS.prefLabel)) != label:
        raise ValueError(f"{target}: not a process of the core below labelled {label!r}")
    return s


def apply(g: rdflib.Graph, rows: list[dict], expected: list[dict], evidence: dict[str, dict],
          sources: dict[str, dict], notes: list[dict]) -> tuple[set[str], list[dict]]:
    """Applies the batch to g in place. Returns what check V3 must approve and one row per new process (its key, ID,
    label, parent ID, level and the source IRIs it cites)."""
    ids = assign(g, rows, expected)
    procs = d.processes(g)
    labels = {str(g.value(s, SKOS.prefLabel)).casefold() for s in procs}
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    approved: set[str] = set()
    table = []
    for r in expected:
        node = URIRef(d.NEW_PROC + ids[r["key"]])
        parent = URIRef(d.NEW_PROC + (ids.get(r["new_parent"]) or r["new_parent"]))
        if r["new_parent"] in ids:
            plevel = next(int(x["expected_level"]) for x in expected if x["key"] == r["new_parent"])
            scheme = g.value(URIRef(d.NEW_PROC + ids[r["new_parent"]]), SKOS.inScheme)
        elif parent in procs:
            plevel, scheme = d.level(g, parent), g.value(parent, SKOS.inScheme)
        else:
            raise ValueError(f"{r['key']}: its parent {r['new_parent']} is neither a process of the core below "
                             f"nor a key of this file")
        if int(r["expected_level"]) != plevel + 1:
            raise ValueError(f"{r['key']}: level {r['expected_level']} under a level-{plevel} parent")
        if r["new_label"].casefold() in labels:
            raise ValueError(f"{r['key']}: the label {r['new_label']!r} is already a process's label")
        labels.add(r["new_label"].casefold())
        g.add((node, RDF.type, SKOS.Concept))
        g.add((node, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
        g.add((node, SKOS.definition, Literal(r["draft_definition"], lang="en")))
        g.add((node, SKOS.notation, Literal(ids[r["key"]])))
        g.add((node, d.DSBP.taxonomyLevel, Literal(int(r["expected_level"]))))
        g.add((node, SKOS.broader, parent))
        g.add((node, SKOS.inScheme, scheme))
        g.add((node, SKOS.changeNote, Literal(ADDED_NOTE, lang="en")))
        for eid in evidence_ids(r):
            if eid not in evidence or evidence[eid]["process_key"] != r["key"]:
                raise ValueError(f"{r['key']}: {eid} is not an evidence row of {r['key']} in evidence.csv")
        own = sorted(e["evidence_id"] for e in evidence.values() if e["process_key"] == r["key"])
        if set(own) - set(evidence_ids(r)):
            raise ValueError(f"{r['key']}: an evidence row of {r['key']} that its row does not name")
        cited = []
        for eid in own:
            iri = _cite(g, node, eid, evidence, sources, before)
            if evidence[eid]["source_key"] in sources:
                approved.add(iri)
            if iri not in cited:
                cited.append(iri)
        approved.add(ids[r["key"]])
        table.append({"key": r["key"], "id": ids[r["key"]], "label": r["new_label"],
                      "parent": d.local_id(str(parent)), "level": int(r["expected_level"]), "sources": sorted(cited)})
    stray = sorted(e["evidence_id"] for e in evidence.values() if e["process_key"] not in ids)
    if stray:
        raise ValueError(f"{', '.join(stray)}: an evidence row for a key that is not a row of the file")
    unused = sorted(set(sources) - {e["source_key"] for e in evidence.values()})
    if unused:
        raise ValueError(f"{', '.join(unused)}: a source of sources.csv that no evidence row names")
    by_key = {r["key"]: r for r in expected}
    for n in notes:
        if n["mode"] == "new":
            if n["target"] not in by_key or by_key[n["target"]]["new_label"] != n["label"]:
                raise ValueError(f"{n['target']}: a new scope note for a key or label that is not a row of the file")
            g.add((URIRef(d.NEW_PROC + ids[n["target"]]), SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
            continue
        s = _existing(g, procs, n["target"], n["label"])
        g.add((s, SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
        g.add((s, SKOS.changeNote, Literal(SCOPE_NOTE, lang="en")))
        approved.add(n["target"])
    missing = sorted(set(by_key) - {n["target"] for n in notes if n["mode"] == "new"})
    if missing:
        raise ValueError(f"{', '.join(missing)}: a new process with no scope note")
    return approved, table


def build() -> tuple:
    """The core below with the 6 refining processes added and the scope notes the boundaries need; its maps and
    removals list, and its approved list with what this batch adds."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, *_ = BELOW.build()
    added, table = apply(g, rows, read_expected(), read_evidence(), read_sources(), read_scope_notes())
    return g, rows, approved | added, term_rows, source_rows, fact_rows, removals, table


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--term-map-out", type=Path, required=True, help="where to write the module terms' map (CSV)")
    ap.add_argument("--source-map-out", type=Path, required=True, help="where to write the source records' map (CSV)")
    ap.add_argument("--fact-map-out", type=Path, required=True, help="where to write the facts' map (CSV)")
    ap.add_argument("--removals-out", type=Path, required=True, help="where to write the removals for check V7")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    # The removals are check V7's: direct triples between processes. This batch removes none, so the list and its
    # header are the core below's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
