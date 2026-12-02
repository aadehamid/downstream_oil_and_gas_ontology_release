"""Batch B49: the Renewable Fuels area, applied on top of batch B48 by script (DSBP-DEC-0129). It was built and reviewed
on batch B37 and chained on B48, the last core batch before it, when it was integrated on 2026-12-02; B37's script
still lends it its readers and rules.

The owner's answer of 2026-12-02 (17:44 UTC, "All as recommended", item 4) gives renewable fuels an area of their own
for feedstock, pretreatment and carbon-intensity credits, which supersedes DSBP-DEC-0023 (a product line, not an
area). This batch adds that area under Downstream Operations, beside Refining, Lubricants & Specialties and
Petrochemicals, with four processes at level 2, and moves the existing feedstock-records process into it. The files:

* `expected-changes.csv`: one row per new process in batch B3's columns, with the working key (`R-AREA`), the neutral
  ID the integrator reserved for it, the label, the parent (a neutral ID or another row's key), the level, the
  evidence IDs and the definition;
* `evidence.csv`: one row per evidence ID, with the passage quoted from the opened page and its source's key;
* `sources.csv`: the sources new to the core, in the batches' columns;
* `scope-notes.csv`: the scope note of each new process, and for an existing process a sentence it gains (`append`);
* `amendments.csv`: a dated sentence added to an existing text, with the old text and the new one, which keeps the old
  text whole and adds to its end;
* `moves.csv`: the existing process this batch moves, its old parent and its new parent (a neutral ID or a key).

Unlike B36 and B37, the IDs are not the next free ones: five threads built batches at once on 2026-12-02, so the
integrator gave each a block (`wave1/NUMBER-BLOCKS-2026-12-02.md` in the project's files). This batch's block is
DSBP-P-000860 to DSBP-P-000879; the script refuses an ID outside it, or one the core or the migration map holds.

A new process is built as B37 builds one. A move replaces the process's one parent link, sets its level and the levels
below it (check V4), adds a change note and adds "moved from (old) to (new) (DSBP-DEC-0129)" to its migration-map row,
as batch B9 does. The term, source and fact maps and the removals list are the core below's. The approved list gains the
new IDs, the existing processes this batch changes and the new source records. Its test fails when a written file
differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0129"
EXPECTED = HERE / "expected-changes.csv"
EVIDENCE = HERE / "evidence.csv"
SOURCES = HERE / "sources.csv"
SCOPE_NOTES = HERE / "scope-notes.csv"
AMENDMENTS = HERE / "amendments.csv"
MOVES = HERE / "moves.csv"
# The block of neutral IDs the integrator reserved for this batch (NUMBER-BLOCKS-2026-12-02).
RESERVED = range(860, 880)
# The sources the batch cites that the core already holds, by the source register's key: cited as they are.
EXISTING = {
    "ccr-17-95491-1": "https://ww2.arb.ca.gov/sites/default/files/2025-08/2025_lcfs_fro_oal-approved_unofficial_08112025.pdf",
    "irs-45z": "https://www.irs.gov/credits-deductions/clean-fuel-production-credit",
    "mpc-10k": "https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm",
    "vlo-10k": "https://www.sec.gov/Archives/edgar/data/1035002/000162828026011499/vlo-20251231.htm",
    "psx-10k": "https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm",
    "dino-10k": "https://www.sec.gov/Archives/edgar/data/1915657/000191565726000016/dino-20251231.htm",
    "cvi-10k": "https://www.sec.gov/Archives/edgar/data/1376139/000137613926000014/cvi-20251231.htm",
}
ADDED_NOTE = f"Added by batch B49 under {DECISION}."
SCOPE_NOTE = f"Scope note extended by batch B49 under {DECISION}."
REVISED_NOTE = f"Scope note revised by batch B49 under {DECISION}."
MOVED_NOTE = f"Moved by batch B49 under {DECISION}."


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B37 = _load("b37_build_candidate", "B37-core-c2-processes")
# The core batch below this one. Re-chaining the batch on another changes this line only.
BELOW = _load("b48_build_candidate", "B48-refining-depth")
B36 = B37.B36
B5 = B37.B5
MAP_COLUMNS = B37.MAP_COLUMNS
evidence_ids = B37.evidence_ids
_rows = B37._rows


def read_expected(path: Path = EXPECTED) -> list[dict]:
    """The new processes, refused as B36 refuses its own, and when a reserved ID is missing, repeated or outside the
    block."""
    rows = B36.read_expected(path)
    ids = [r["neutral_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("two rows share a neutral ID")
    for r in rows:
        n = r["neutral_id"]
        if not n.startswith("DSBP-P-") or not n[7:].isdigit() or int(n[7:]) not in RESERVED:
            raise ValueError(f"{r['key']}: {n!r} is not inside the reserved block DSBP-P-{RESERVED[0]:06d} to "
                             f"DSBP-P-{RESERVED[-1]:06d}")
    return rows


def read_evidence(path: Path = EVIDENCE) -> dict[str, dict]:
    rows = _rows(path)
    ids = [r["evidence_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("two evidence rows share an ID")
    for r in rows:
        if not r["source_key"].strip() or not r["passage"].strip():
            raise ValueError(f"{r['evidence_id']}: an evidence row needs its source and its passage")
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
        if r["mode"] not in {"new", "append"}:
            raise ValueError(f"{r['target']}: this batch only writes new scope notes and appends sentences")
        if not r["scope_note"].strip():
            raise ValueError(f"{r['target']}: a scope-note row needs its note")
    seen = [(r["target"], r["mode"]) for r in rows]
    if len(seen) != len(set(seen)):
        raise ValueError("two scope-note rows share a target and a mode")
    return rows


def read_amendments(path: Path = AMENDMENTS) -> list[dict]:
    return B37.read_amendments(path)


def read_moves(path: Path = MOVES) -> list[dict]:
    rows = _rows(path)
    if len({r["id"] for r in rows}) != len(rows):
        raise ValueError("two moves share a process")
    return rows


def _cite(g: rdflib.Graph, node: URIRef, row: dict, sources: dict[str, dict], before: set) -> str:
    """Cites the source of one evidence row on node; returns the source's IRI."""
    key = row["source_key"]
    if key in sources:
        if URIRef(sources[key]["url"]) in before:
            raise ValueError(f"{key}: {sources[key]['url']} is already in the core below; cite it as it is")
        if row["source_url"] != sources[key]["url"]:
            raise ValueError(f"{row['evidence_id']}: its address is not its source's")
        return B5.cite(g, node, sources[key])
    if key in EXISTING:
        iri = EXISTING[key]
        if URIRef(iri) not in before or g.value(URIRef(iri), d.DSBP.accessDate) is None:
            raise ValueError(f"{key}: {iri} is not a source of the core below with an access date")
        if row["source_url"] != iri:
            raise ValueError(f"{row['evidence_id']}: its address is not its source's")
        g.add((node, DCTERMS.source, URIRef(iri)))
        return iri
    raise ValueError(f"{row['evidence_id']}: its source {key!r} is neither a key of sources.csv nor one the core holds")


def _existing(g: rdflib.Graph, procs: set, target: str, label: str) -> URIRef:
    s = URIRef(d.NEW_PROC + target)
    if s not in procs or str(g.value(s, SKOS.prefLabel)) != label:
        raise ValueError(f"{target}: not a process of the core below labelled {label!r}")
    return s


def _used(g: rdflib.Graph, rows: list[dict]) -> set[int]:
    """The neutral ID numbers the core and the migration map hold."""
    held = set()
    for s in d.processes(g):
        tail = d.local_id(str(s))
        if tail.startswith("DSBP-P-") and tail[7:].isdigit():
            held.add(int(tail[7:]))
    for r in rows:
        tail = d.local_id(r["new_iri"]) if r["new_iri"] else ""
        if tail.startswith("DSBP-P-") and tail[7:].isdigit():
            held.add(int(tail[7:]))
    return held


def apply(g: rdflib.Graph, rows: list[dict], expected: list[dict], evidence: dict[str, dict],
          sources: dict[str, dict], notes: list[dict], amendments: list[dict],
          moves: list[dict]) -> tuple[set[str], list[dict]]:
    """Applies the batch to g and rows in place. Returns what check V3 must approve and one row per new process (its
    key, ID, label, parent ID, level and the source IRIs it cites)."""
    ids = {r["key"]: r["neutral_id"] for r in expected}
    taken = sorted(int(n[7:]) for n in ids.values() if int(n[7:]) in _used(g, rows))
    if taken:
        raise ValueError(f"DSBP-P-{taken[0]:06d}: the core or the migration map already holds it")
    procs = d.processes(g)
    labels = {str(g.value(s, SKOS.prefLabel)).casefold() for s in procs}
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    approved: set[str] = set()
    table = []
    levels: dict[str, int] = {}
    for r in expected:
        node = URIRef(d.NEW_PROC + ids[r["key"]])
        if r["new_parent"] in ids:
            parent = URIRef(d.NEW_PROC + ids[r["new_parent"]])
            if r["new_parent"] not in levels:
                raise ValueError(f"{r['key']}: its parent {r['new_parent']} comes after it in the file")
            plevel = levels[r["new_parent"]]
        elif URIRef(d.NEW_PROC + r["new_parent"]) in procs:
            parent = URIRef(d.NEW_PROC + r["new_parent"])
            plevel = d.level(g, parent)
        else:
            raise ValueError(f"{r['key']}: its parent {r['new_parent']} is neither a process of the core below "
                             f"nor a key of this file")
        scheme = g.value(parent, SKOS.inScheme)
        if int(r["expected_level"]) != plevel + 1:
            raise ValueError(f"{r['key']}: level {r['expected_level']} under a level-{plevel} parent")
        levels[r["key"]] = int(r["expected_level"])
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
        own = [e for e in evidence.values() if e["process_key"] == r["key"]]
        if sorted(evidence_ids(r)) != sorted(e["evidence_id"] for e in own):
            raise ValueError(f"{r['key']}: its evidence column does not name exactly its rows of evidence.csv")
        cited = []
        for row in own:
            iri = _cite(g, node, row, sources, before)
            if row["source_key"] in sources:
                approved.add(iri)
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
        raise ValueError(f"{', '.join(unused)}: a source of sources.csv that no evidence row names")
    modes: dict[URIRef, set] = {}
    by_key = {r["key"]: r for r in expected}
    # The moves come before the existing processes' notes, so that a moved process is checked under its own label.
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    for m in moves:
        s = _existing(g, procs, m["id"], m["label"])
        parents = [d.local_id(str(p)) for p in g.objects(s, SKOS.broader)]
        if parents != [m["from"]]:
            raise ValueError(f"{m['id']}: the core below gives parents {parents}, not [{m['from']!r}]")
        to = ids.get(m["to"], m["to"])
        if URIRef(d.NEW_PROC + to) not in procs and m["to"] not in ids:
            raise ValueError(f"{m['id']}: its new parent {m['to']} is neither a process nor a key of this file")
        g.remove((s, SKOS.broader, URIRef(d.NEW_PROC + m["from"])))
        g.add((s, SKOS.broader, URIRef(d.NEW_PROC + to)))
        parent_level = d.level(g, URIRef(d.NEW_PROC + to))
        _set_levels(g, s, parent_level + 1)
        g.add((s, SKOS.changeNote, Literal(MOVED_NOTE, lang="en")))
        row = by_new[str(s)]
        moved = f"moved from {m['from']} to {to} ({DECISION})"
        row["note"] = f"{row['note']}; {moved}" if row["note"] else moved
        approved.add(m["id"])
    for n in notes:
        if n["mode"] == "new":
            if n["target"] not in by_key or by_key[n["target"]]["new_label"] != n["label"]:
                raise ValueError(f"{n['target']}: a new scope note for a key or label that is not a row of the file")
            g.add((URIRef(d.NEW_PROC + ids[n["target"]]), SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
            continue
        s = _existing(g, procs, n["target"], n["label"])
        g.add((s, SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
        modes.setdefault(s, set()).add(n["mode"])
        approved.add(n["target"])
    for a in amendments:
        s = _existing(g, procs, a["target"], a["label"])
        prop, old = B37.AMENDABLE[a["property"]], Literal(a["old"], lang="en")
        if (s, prop, old) not in g:
            raise ValueError(f"{a['target']}: no {a['property']} of the core below reads as the old text this "
                             f"row gives")
        g.remove((s, prop, old))
        g.add((s, prop, Literal(a["new"], lang="en")))
        modes.setdefault(s, set()).add("amend")
        approved.add(a["target"])
    for s, made in modes.items():
        g.add((s, SKOS.changeNote, Literal(SCOPE_NOTE if made == {"append"} else REVISED_NOTE, lang="en")))
    missing = sorted(set(by_key) - {n["target"] for n in notes if n["mode"] == "new"})
    if missing:
        raise ValueError(f"{', '.join(missing)}: a new process with no scope note")
    return approved, table


def _set_levels(g: rdflib.Graph, root: URIRef, level: int) -> None:
    """Sets root's level and every level below it, each one below its parent, as batch B9 does."""
    kids: dict[URIRef, list[URIRef]] = {}
    for s, o in g.subject_objects(SKOS.broader):
        kids.setdefault(o, []).append(s)
    todo = [(root, level)]
    while todo:
        n, lv = todo.pop()
        for p in (d.CORE.taxonomyLevel, d.DSBP.taxonomyLevel):
            for o in list(g.objects(n, p)):
                g.remove((n, p, o))
                g.add((n, p, Literal(lv, datatype=o.datatype)))
        todo += [(k, lv + 1) for k in kids.get(n, [])]


def build() -> tuple:
    """The core below with the Renewable Fuels area and its four processes added, one process moved into it and the
    boundary notes written; its term, source and fact maps and removals list; the migration map with the move noted;
    the approved list with what this batch adds."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, *_ = BELOW.build()
    added, table = apply(g, rows, read_expected(), read_evidence(), read_sources(), read_scope_notes(),
                         read_amendments(), read_moves())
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
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
