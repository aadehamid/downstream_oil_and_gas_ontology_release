"""Batch B8: the planning cycle's company-specific steps leave the reference, applied on top of batch B7 by script.

The owner chose on 2026-11-29 (decision card "Generalize stages, move steps out", DSBP-DEC-0069): the planning cycle
of Planning, Scheduling & Optimization stays as a few generic stages, each with a public source, and the steps under
it that one company's planning tools, meetings and screens define leave the reference ontology for the company layer,
each with a row in the migration map. No company system name may stand anywhere in the release, the map included, so
a moved step's map row carries its 1.2 IRI and one neutral note, and its wording stays only in KPI Store 1.2.

`steps.csv` lists every process under Planning, Scheduling & Optimization in B7's core, once, as `moves` or `stays`.
This script takes B7's result and, for each `moves` row:
- removes the concept and every statement that points to it, and the record of any Step 4 relationship fact that has
  it at one end (`factSubject` or `factObject`), since such a fact cannot hold without it;
- sets its migration-map row to `map-rows.csv`'s: no new IRI, status `excluded`, and the neutral note.
`stays` rows are not changed here. The generic stages proposed for the planning cycle are in `stages.csv`; a stage is
changed only once its wording has a public source by the evidence rule, and no stage has one yet, so none is.

It wrote the working core, the migration map and the approved list, and its tests failed when a committed file
differed by one byte from a fresh run (DSBP-DEC-0050), until batch B9's script took over those files on top of this
one's result (DSBP-DEC-0077); batch B10's script wrote them next (DSBP-DEC-0081), batch B11's next (DSBP-DEC-0082), and batch B12's writes them now (DSBP-DEC-0083). `read_steps` and `read_map_rows` refuse a list that breaks these rules.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0069"
STEPS = HERE / "steps.csv"
MAP_ROWS = HERE / "map-rows.csv"
ROOT_ID = "DSBP-P-000002"  # Planning, Scheduling & Optimization, whose subtree is the planning cycle
NOTE = "company-specific step, kept in 1.2"
CLASSES = {"moves", "stays"}
REASONS = {"moves": {"names a planning tool", "a meeting or its preparation", "a screen or data-entry step",
                     "a step of one company's planning cycle"},
           "stays": {"generic stage", "generic process with a public source", "generic process"}}
STEP_COLUMNS = ["id", "baseline_iri", "parent", "cites", "class", "reason"]
MAP_COLUMNS = ["baseline_iri", "new_iri", "status", "note"]


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B7 = _load("b7_build_candidate", "B7-sources")


def _rows(path: Path, columns: list[str]) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != columns:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {columns}")
        return list(reader)


def read_steps(path: Path = STEPS) -> list[dict]:
    """The classification of the planning cycle's processes, refused when a row has an unknown class or reason, a
    reason of the other class, or a second row for one process, so that a typo cannot be applied silently."""
    rows = _rows(path, STEP_COLUMNS)
    seen = set()
    for r in rows:
        if not d.NEW_ID.fullmatch(r["id"]):
            raise ValueError(f"{r['id']!r} is not a neutral process ID")
        if r["id"] in seen:
            raise ValueError(f"{r['id']}: two rows classify the same process")
        seen.add(r["id"])
        if r["class"] not in CLASSES:
            raise ValueError(f"{r['id']}: unknown class {r['class']!r}")
        if r["reason"] not in REASONS[r["class"]]:
            raise ValueError(f"{r['id']}: {r['reason']!r} is not a reason a {r['class']} row may give")
    return rows


def read_map_rows(path: Path = MAP_ROWS) -> list[dict]:
    """The moved steps' map rows: a 1.2 IRI, no new IRI, status excluded and the neutral note, nothing else."""
    rows = _rows(path, MAP_COLUMNS)
    seen = set()
    for r in rows:
        if not r["baseline_iri"].startswith(d.OLD_PROC):
            raise ValueError(f"{r['baseline_iri']!r} is not a 1.2 process IRI")
        if r["baseline_iri"] in seen:
            raise ValueError(f"{r['baseline_iri']}: two map rows for one step")
        seen.add(r["baseline_iri"])
        if r["new_iri"] or r["status"] != "excluded" or r["note"] != NOTE:
            raise ValueError(f"{r['baseline_iri']}: a moved step's row has no new IRI, status 'excluded' and the "
                             f"note {NOTE!r} only")
    return rows


def subtree(g: rdflib.Graph, root: URIRef) -> set[URIRef]:
    """root and every process below it, by parent links (not by code prefixes)."""
    kids: dict[URIRef, list[URIRef]] = {}
    for s, o in g.subject_objects(SKOS.broader):
        kids.setdefault(o, []).append(s)
    out, todo = set(), [root]
    while todo:
        n = todo.pop()
        out.add(n)
        todo += kids.get(n, [])
    return out


def check_steps(g: rdflib.Graph, rows: list[dict], steps: list[dict], map_rows: list[dict]) -> None:
    """Refuses a classification that does not match B7's core: every process under the root is listed once, with its
    1.2 IRI, parent and count of sources; a moved step cites no source and its parent moves too or stays; a staying
    process has no moved parent; and the map rows name exactly the moved steps."""
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    below = {d.local_id(str(s)) for s in subtree(g, URIRef(d.NEW_PROC + ROOT_ID))} - {ROOT_ID}
    listed = {r["id"] for r in steps}
    if below != listed:
        raise ValueError(f"steps.csv leaves out {sorted(below - listed)} and lists {sorted(listed - below)}, which "
                         f"are not under {ROOT_ID} in B7's core")
    cls = {r["id"]: r["class"] for r in steps}
    for r in steps:
        s = URIRef(d.NEW_PROC + r["id"])
        parent = d.local_id(str(g.value(s, SKOS.broader)))
        cites = len(set(g.objects(s, DCTERMS.source)))
        if by_new.get(str(s), {}).get("baseline_iri") != r["baseline_iri"]:
            raise ValueError(f"{r['id']}: its 1.2 IRI in the migration map is not {r['baseline_iri']!r}")
        if parent != r["parent"] or str(cites) != r["cites"]:
            raise ValueError(f"{r['id']}: B7's core gives parent {parent} and {cites} sources, not {r['parent']} and "
                             f"{r['cites']}")
        if r["class"] == "moves" and cites:
            raise ValueError(f"{r['id']} cites a source in B7's core; only unsourced steps move")
        if r["class"] == "stays" and cls.get(parent) == "moves":
            raise ValueError(f"{r['id']} stays but its parent {parent} moves")
    moved = {r["baseline_iri"] for r in steps if r["class"] == "moves"}
    mapped = {r["baseline_iri"] for r in map_rows}
    if moved != mapped:
        raise ValueError(f"map-rows.csv leaves out {sorted(moved - mapped)} and lists {sorted(mapped - moved)}")


def apply(g: rdflib.Graph, rows: list[dict], steps: list[dict], map_rows: list[dict]) -> set[str]:
    """Applies the moves to g and rows in place; returns what check V3 must approve: each moved step's 1.2 local ID,
    and every other subject whose statements change (a process that pointed to a moved step, a Step 4 fact record)."""
    check_steps(g, rows, steps, map_rows)
    new_map = {r["baseline_iri"]: r for r in map_rows}
    moved = {URIRef(d.NEW_PROC + r["id"]) for r in steps if r["class"] == "moves"}
    approved = set()
    facts = {f for m in moved for p in (d.CORE.factSubject, d.CORE.factObject) for f in g.subjects(p, m)}
    for f in facts:
        approved.add(str(f))
        g.remove((f, None, None))
        g.remove((None, None, f))
    for m in moved:
        for s, _, _ in list(g.triples((None, None, m))):
            if s not in moved:
                approved.add(d.local_id(str(s)) if str(s).startswith(d.NEW_PROC) else str(s))
        g.remove((m, None, None))
        g.remove((None, None, m))
    for r in rows:
        if r["baseline_iri"] in new_map:
            r.update(new_map[r["baseline_iri"]])
            approved.add(d.local_id(r["baseline_iri"]))
    return approved


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B7.build()
    approved |= apply(g, rows, read_steps(), read_map_rows())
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
