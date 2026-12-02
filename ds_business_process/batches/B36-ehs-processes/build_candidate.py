"""Batch B36: 17 new Environment, Health & Safety processes, applied on top of batch B28 by script (DSBP-DEC-0111).

The owner approved the research thread's new core processes on a decision card of 2026-12-02 and chose to add them in
two batches; this one, C1, adds the 17 EHS processes: 5 at level 2 under Environment, Health & Safety
(DSBP-P-000678), and 12 at level 3 under the first of them, Manage Process Safety. The research files are copied into
this folder as they were handed back:

* `expected-changes.csv`: one row per new process in batch B3's columns, with the working key (`C1-PS`), the label,
  the parent (a neutral ID or another row's key), the level, the evidence IDs and the definition;
* `evidence.csv`: one row per evidence ID, with the passage quoted from the opened page and its source's key (ISO
  45001 is cited by link and title only, with no passage);
* `sources.csv`: the sources new to the core, in the batches' columns;
* `scope-notes.csv`: the scope note of each new process, and the sentence each of 4 existing processes gains, so that
  each boundary the research names is written on both sides.

The script gives the new processes the next free neutral IDs, in the file's order, after the highest ID the core and
the migration map hold. Each new process is a skos:Concept in its parent's scheme, with its label, definition, scope
note, notation (its neutral ID), dsbp:taxonomyLevel, one skos:broader link to its parent, a change note naming this
batch's decision, and a dcterms:source for each source its rows of `evidence.csv` name. A source new to the core gets its record
as batch B5's script writes one; a source already in the core (the PSM standard and ISO 45001) is cited as it is.

It refuses a row whose parent is not in the core or the file, whose level is not one below its parent's, whose label
another process holds, or whose evidence ID is not a row of `evidence.csv` for the same key; an evidence row for a key
the file does not hold, or whose source is neither a key of this batch's `sources.csv` nor a source the core already holds with an access date; a
source of this batch's list the core already holds; and a scope-note row whose target is unknown, or, for an existing
process, whose label is not the core's.

The migration, term, source and fact maps and the removals list are B28's: a new process has no baseline concept, so
no map row. The approved list gains the 17 new IDs, the 4 existing processes that gain a sentence and the new source
records. Its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0111"
EXPECTED = HERE / "expected-changes.csv"
EVIDENCE = HERE / "evidence.csv"
SOURCES = HERE / "sources.csv"
SCOPE_NOTES = HERE / "scope-notes.csv"
ID = re.compile(r"DSBP-P-(\d{6})")
# The two sources the research cites that the core already holds, by the research's key: their records stay as they
# are, under the web address 1.2's record and batch B6 gave them.
EXISTING = {"src-osha-psm-001": "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/"
                                "section-1910.119",
            "iso-45001": "https://www.iso.org/standard/45001"}
# ISO's catalogue pages are cited by link and title only, with no quoted text: the owner's choice "Link only, no
# quotes" on the decision card of 2026-12-02. Such a row backs no term alone.
LINK_ONLY = {"iso-45001"}
ADDED_NOTE = f"Added by batch B36 under {DECISION}."
SCOPE_NOTE = f"Scope note extended by batch B36 under {DECISION}."


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B28 = _load("b28_build_candidate", "B28-code-list-notations")
B5 = B28.B27.B24.B5
MAP_COLUMNS = B28.MAP_COLUMNS


def _rows(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def evidence_ids(r: dict) -> list[str]:
    return [x.strip() for x in r["evidence"].split(";") if x.strip()]


def read_expected(path: Path = EXPECTED) -> list[dict]:
    """The new processes, refused when a row is not an add, repeats a key or names no evidence."""
    rows = _rows(path)
    keys = [r["key"] for r in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("two rows share a working key")
    for r in rows:
        if r["change"] != "add" or r["baseline_id"]:
            raise ValueError(f"{r['key']}: this batch only adds processes, with no baseline ID")
        if not r["new_label"].strip() or not r["draft_definition"].strip():
            raise ValueError(f"{r['key']}: a new process needs a label and a definition")
        if not evidence_ids(r):
            raise ValueError(f"{r['key']}: a new process needs its evidence")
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
        if r["mode"] not in {"new", "append"} or not r["scope_note"].strip():
            raise ValueError(f"{r['target']}: unknown mode {r['mode']!r} or no scope note")
    targets = [r["target"] for r in rows]
    if len(targets) != len(set(targets)):
        raise ValueError("two scope-note rows share a target")
    return rows


def next_number(g: rdflib.Graph, rows: list[dict]) -> int:
    """One more than the highest neutral ID the core or the migration map holds, so no number is used twice."""
    held = [int(m.group(1)) for s in d.processes(g) if (m := ID.search(str(s)))]
    held += [int(m.group(1)) for r in rows if (m := ID.search(r.get("new_iri", "")))]
    return max(held) + 1


def assign(g: rdflib.Graph, rows: list[dict], expected: list[dict]) -> dict[str, str]:
    """Working key -> neutral ID, in the file's order."""
    n = next_number(g, rows)
    return {r["key"]: f"DSBP-P-{n + i:06d}" for i, r in enumerate(expected)}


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
            raise ValueError(f"{r['key']}: its parent {r['new_parent']} is neither a process of B28's core nor a key "
                             f"of this file")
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
        cited = []
        for row in (e for e in evidence.values() if e["process_key"] == r["key"]):
            eid, key = row["evidence_id"], row["source_key"]
            if key in sources:
                if URIRef(sources[key]["url"]) in before:
                    raise ValueError(f"{key}: {sources[key]['url']} is already in B28's core; cite it as it is")
                iri = B5.cite(g, node, sources[key])
                approved.add(iri)
            elif key in EXISTING:
                iri = EXISTING[key]
                if URIRef(iri) not in before or g.value(URIRef(iri), d.DSBP.accessDate) is None:
                    raise ValueError(f"{key}: {iri} is not a source of B28's core with an access date")
                g.add((node, DCTERMS.source, URIRef(iri)))
            else:
                raise ValueError(f"{eid}: its source {key!r} is neither a key of sources.csv nor one the core holds")
            if iri not in cited:
                cited.append(iri)
        approved.add(ids[r["key"]])
        table.append({"key": r["key"], "id": ids[r["key"]], "label": r["new_label"],
                      "parent": d.local_id(str(parent)), "level": int(r["expected_level"]), "sources": cited})
    stray = sorted(e["evidence_id"] for e in evidence.values() if e["process_key"] not in ids)
    if stray:
        raise ValueError(f"{', '.join(stray)}: an evidence row for a key that is not a row of the file")
    unused = sorted(set(sources) - {e["source_key"] for e in evidence.values()})
    if unused:
        raise ValueError(f"{', '.join(unused)}: a source of sources.csv that no evidence row of a new process names")
    by_key = {r["key"]: r for r in expected}
    for n in notes:
        if n["mode"] == "new":
            if n["target"] not in by_key or by_key[n["target"]]["new_label"] != n["label"]:
                raise ValueError(f"{n['target']}: a new scope note for a key or label that is not a row of the file")
            g.add((URIRef(d.NEW_PROC + ids[n["target"]]), SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
            continue
        s = URIRef(d.NEW_PROC + n["target"])
        if s not in procs or str(g.value(s, SKOS.prefLabel)) != n["label"]:
            raise ValueError(f"{n['target']}: not a process of B28's core labelled {n['label']!r}")
        g.add((s, SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
        g.add((s, SKOS.changeNote, Literal(SCOPE_NOTE, lang="en")))
        approved.add(n["target"])
    missing = sorted(set(by_key) - {n["target"] for n in notes if n["mode"] == "new"})
    if missing:
        raise ValueError(f"{', '.join(missing)}: a new process with no scope note")
    return approved, table


def build() -> tuple:
    """B28's core with the 17 EHS processes added and 4 existing scope notes extended; B28's maps and removals list,
    and its approved list with what this batch adds."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = B28.build()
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
    # header are B28's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
