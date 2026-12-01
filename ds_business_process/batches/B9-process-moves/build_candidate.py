"""Batch B9: four process-map moves the owner chose, applied on top of batch B8 by script.

The owner chose on 2026-12-01 (decision card "Which process-map moves should I make to unblock the remaining
groupings?", option "All four moves", DSBP-DEC-0077) to move five processes, with everything below them, out of their
groupings. Each grouping they leave has a sourced wording that failed the parent test (DSBP-DEC-0065) only because of
the process that moves. The owner's moves name the new parent of four of them; the new parent of the fifth, Refined
Product Demand Management, is Claude's provisional choice, delegated under DSBP-DEC-0040, which the owner can redirect.

`moves.csv` lists each move: the process, its parent in B8's core, and its new parent. This script takes B8's result
and, for each row:
- replaces the process's one `skos:broader` link, to the old parent, with one to the new parent;
- sets the taxonomy level of the process and of every process below it, so that each stays one level below its
  parent (check V4);
- adds to the process's migration-map row, after its note, the move in neutral words. Its IRI and status do not
  change: the concept lives on under the same IRI.
The moves change nothing else. Part 2 of the batch (DSBP-DEC-0079) then applies `followups.csv`, the follow-ups the
moves left: the scope notes that still described a moved process's old position, and the domain tags of two moved
subtrees. A `text` row replaces one passage of one of a process's scope notes or of its definition, a passage that
must occur exactly once there; a `tag` row sets a domain tag (`businessDomain`, or the deprecated literal
`responsibleDomain`) from one value to another on the process and every process below it that carries the old value.
Each process a row changes gets a change note naming DSBP-DEC-0079. `read_followups` refuses a row that breaks these
rules, and `apply_followups` refuses one that does not match the core.

Batch B10 (DSBP-DEC-0081) builds on this result, batch B11 (DSBP-DEC-0082) on B10's, and batch B12 (DSBP-DEC-0083)
on B11's, and writes the working core, the migration map and the approved list; B12's test makes the byte comparison (DSBP-DEC-0050). This script can still write the three files, for a look at B9's
result on its own. `read_moves` refuses a list that breaks these rules.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0077"
MOVES = HERE / "moves.csv"
MOVE_COLUMNS = ["id", "label", "from", "to", "reason"]
FOLLOWUP_DECISION = "DSBP-DEC-0079"
FOLLOWUPS = HERE / "followups.csv"
FOLLOWUP_COLUMNS = ["id", "label", "change", "field", "old", "new", "reason"]
TEXT_FIELDS = {"scopeNote": SKOS.scopeNote, "definition": SKOS.definition}
TAG_FIELDS = {"businessDomain": d.CORE.businessDomain, "responsibleDomain": d.CORE.responsibleDomain}
DOMAIN = str(d.CORE) + "business-domain/"


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B8 = _load("b8_build_candidate", "B8-planning-cycle")
MAP_COLUMNS = B8.MAP_COLUMNS


def read_moves(path: Path = MOVES) -> list[dict]:
    """The moves, refused when a row names an ID that is not a neutral process ID, moves a process twice, or gives
    it the parent it already has, so that a typo cannot be applied silently."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != MOVE_COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {MOVE_COLUMNS}")
        rows = list(reader)
    seen = set()
    for r in rows:
        for col in ("id", "from", "to"):
            if not d.NEW_ID.fullmatch(r[col]):
                raise ValueError(f"{r[col]!r} is not a neutral process ID")
        if r["id"] in seen:
            raise ValueError(f"{r['id']}: two rows move the same process")
        seen.add(r["id"])
        if r["from"] == r["to"]:
            raise ValueError(f"{r['id']}: the new parent is the old one")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a move needs its reason")
    return rows


def proc(local: str) -> URIRef:
    return URIRef(d.NEW_PROC + local)


def note(r: dict) -> str:
    """The neutral words a moved process's map row gains."""
    return f"moved from {r['from']} to {r['to']} ({DECISION})"


def check_moves(g: rdflib.Graph, moves: list[dict]) -> None:
    """Refuses moves that do not match B8's core: each process has its label and its one parent as listed, the new
    parent is a process, and no new parent lies inside a moved subtree: its own, which would make a cycle, or another
    row's, which would make the levels depend on the order of the rows."""
    procs = d.processes(g)
    moved = {r["id"]: B8.subtree(g, proc(r["id"])) for r in moves if proc(r["id"]) in procs}
    for r in moves:
        s = proc(r["id"])
        if s not in procs or proc(r["to"]) not in procs:
            raise ValueError(f"{r['id']}: it or its new parent {r['to']} is not a process in B8's core")
        if str(g.value(s, SKOS.prefLabel)) != r["label"]:
            raise ValueError(f"{r['id']}: B8's core labels it {g.value(s, SKOS.prefLabel)!r}, not {r['label']!r}")
        parents = [d.local_id(str(p)) for p in g.objects(s, SKOS.broader)]
        if parents != [r["from"]]:
            raise ValueError(f"{r['id']}: B8's core gives parents {parents}, not [{r['from']!r}]")
        if proc(r["to"]) in B8.subtree(g, s):
            raise ValueError(f"{r['id']}: its new parent {r['to']} is below it")
        inside = sorted(o for o, sub in moved.items() if o != r["id"] and proc(r["to"]) in sub)
        if inside:
            raise ValueError(f"{r['id']}: its new parent {r['to']} is inside the subtree that {inside[0]} moves")


def _set_levels(g: rdflib.Graph, root: URIRef, level: int) -> set[URIRef]:
    """Sets root's level and every level below it, each one below its parent; returns the processes it changed."""
    changed = set()
    todo = [(root, level)]
    kids: dict[URIRef, list[URIRef]] = {}
    for s, o in g.subject_objects(SKOS.broader):
        kids.setdefault(o, []).append(s)
    while todo:
        n, lv = todo.pop()
        old = [(p, o) for p in (d.CORE.taxonomyLevel, d.DSBP.taxonomyLevel) for o in g.objects(n, p)]
        if [int(str(o)) for _, o in old] != [lv]:
            for p, o in old:
                g.remove((n, p, o))
                g.add((n, p, Literal(lv, datatype=o.datatype)))
            changed.add(n)
        todo += [(k, lv + 1) for k in kids.get(n, [])]
    return changed


def apply(g: rdflib.Graph, rows: list[dict], moves: list[dict]) -> set[str]:
    """Applies the moves to g and rows in place; returns what check V3 must approve: each moved process and each
    process whose level changes, by its 1.2 local ID."""
    check_moves(g, moves)
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    changed: set[URIRef] = set()
    for r in moves:
        s = proc(r["id"])
        g.remove((s, SKOS.broader, proc(r["from"])))
        g.add((s, SKOS.broader, proc(r["to"])))
        changed.add(s)
    for r in moves:
        s = proc(r["id"])
        changed |= _set_levels(g, s, d.level(g, proc(r["to"])) + 1)
        row = by_new[str(s)]
        row["note"] = f"{row['note']}; {note(r)}" if row["note"] else note(r)
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def read_followups(path: Path = FOLLOWUPS) -> list[dict]:
    """The follow-ups, refused when a row names an ID that is not a neutral process ID, an unknown change or field,
    an empty or unchanged value, no reason, or repeats another row, so that a typo cannot be applied silently."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != FOLLOWUP_COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {FOLLOWUP_COLUMNS}")
        rows = list(reader)
    seen = set()
    for r in rows:
        if not d.NEW_ID.fullmatch(r["id"]):
            raise ValueError(f"{r['id']!r} is not a neutral process ID")
        fields = {"text": TEXT_FIELDS, "tag": TAG_FIELDS}.get(r["change"])
        if fields is None or r["field"] not in fields:
            raise ValueError(f"{r['id']}: unknown change {r['change']!r} or field {r['field']!r}")
        if not r["old"] or not r["new"] or r["old"] == r["new"]:
            raise ValueError(f"{r['id']}: a follow-up needs an old and a different new value")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a follow-up needs its reason")
        key = (r["id"], r["field"], r["old"])
        if key in seen:
            raise ValueError(f"{r['id']}: two rows change the same value")
        seen.add(key)
    return rows


def _tag_value(field: str, value: str):
    return URIRef(DOMAIN + value) if field == "businessDomain" else Literal(value, lang="en")


def apply_followups(g: rdflib.Graph, rows: list[dict], followups: list[dict]) -> set[str]:
    """Applies the follow-ups to g in place; returns what check V3 must approve: each process a row changes, by its
    1.2 local ID."""
    procs = d.processes(g)
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    changed: set[URIRef] = set()
    for f in followups:
        s = proc(f["id"])
        if s not in procs:
            raise ValueError(f"{f['id']}: not a process in the core the moves build")
        if str(g.value(s, SKOS.prefLabel)) != f["label"]:
            raise ValueError(f"{f['id']}: the core labels it {g.value(s, SKOS.prefLabel)!r}, not {f['label']!r}")
        if f["change"] == "text":
            pred = TEXT_FIELDS[f["field"]]
            hits = [o for o in g.objects(s, pred) for _ in range(str(o).count(f["old"]))]
            if len(hits) != 1:
                raise ValueError(f"{f['id']}: the passage occurs {len(hits)} times in its {f['field']}, not once")
            o = hits[0]
            g.remove((s, pred, o))
            g.add((s, pred, Literal(str(o).replace(f["old"], f["new"]), lang=o.language, datatype=o.datatype)))
            changed.add(s)
        else:
            pred, old, new = TAG_FIELDS[f["field"]], _tag_value(f["field"], f["old"]), _tag_value(f["field"], f["new"])
            if f["field"] == "businessDomain" and (new, SKOS.inScheme, d.CORE.BusinessDomain) not in g:
                raise ValueError(f"{f['id']}: {f['new']!r} is not a concept of the business domain list")
            hit = sorted(n for n in B8.subtree(g, s) if (n, pred, old) in g)
            if not hit:
                raise ValueError(f"{f['id']}: no process at or below it carries {f['field']} {f['old']!r}")
            for n in hit:
                g.remove((n, pred, old))
                g.add((n, pred, new))
            changed |= set(hit)
    for s in changed:
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B9 under {FOLLOWUP_DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def build_moves() -> tuple[rdflib.Graph, list[dict], set[str]]:
    """B8's result with the owner's moves (DSBP-DEC-0077), before the follow-ups."""
    g, rows, approved = B8.build()
    approved |= apply(g, rows, read_moves())
    return g, rows, approved


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = build_moves()
    approved |= apply_followups(g, rows, read_followups())
    return g, rows, approved


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    a = ap.parse_args()
    g, rows, approved = build()
    g.serialize(a.out, format="turtle")
    with a.map_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
