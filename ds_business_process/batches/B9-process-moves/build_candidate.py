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
Nothing else changes. Scope notes that still describe a moved process's old position are listed in README.md for
a follow-up; they are not rewritten here.

It writes the working core, the migration map and the approved list, and the tests fail when a committed file differs
by one byte from a fresh run (DSBP-DEC-0050). `read_moves` refuses a list that breaks these rules.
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


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B8.build()
    approved |= apply(g, rows, read_moves())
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
