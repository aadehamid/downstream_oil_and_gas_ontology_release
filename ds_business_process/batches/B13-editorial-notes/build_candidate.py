"""Batch B13: part 1 of the rewrite of 1.2's editorial notes, applied on top of batch B12 by script (DSBP-DEC-0084).

The two notes BUILD-STATUS names for this batch, the "no PTC" that batch B12's README names, and no others:
- two scheme roots' editorial notes, Downstream Operations and Enabling Functions, name an earlier change of 1.2 by
  its number, written with a number sign; the stand-alone check (scripts/check_standalone.py) lets the core keep it
  only through an exception. Each now says "1.2's approval gate, as it stood after an earlier change of 1.2", and the exception
  goes;
- DSBP-P-000596's provenance says "no PTC", the predecessor's abbreviation for a parked tree change; it is spelled out;
- Develop Strategic Business Plan (DSBP-P-000144) still carries 1.2's implementation hold, which waited for the
  enterprise strategy-ownership decision. The owner took it (DSBP-DEC-0026), batch B3 moved the process under the new
  Strategy & Business Development area (DSBP-DEC-0050) and batch B5 defined it (DSBP-DEC-0053). `holds.csv` lifts the
  hold: the process loses its hold status and its hold reason, and its provenance gains a sentence that says so.

`passages.csv` lists 4 passages, on 4 processes; each must occur exactly `count` times in the row's field of the row's
subject, all in one of its values, and all of them are replaced. The old column is read with HTML entities decoded,
so the number sign is written `&num;` and this batch's files name no reference number. `holds.csv` lists the 1 hold
lifted. Each process either list changes gets the change note "Revised by batch B13 under DSBP-DEC-0084.". No IRI and
no migration-map row changes, and the hold-status code list keeps all its values.

It writes the working core, the migration map and the approved list, and the tests fail when a committed file differs
by one byte from a fresh run (DSBP-DEC-0050). `read_passages` and `read_holds` refuse a list that breaks these rules,
and `apply` refuses a row that does not match B12's core.
"""
from __future__ import annotations

import csv
import html
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0084"
PASSAGES = HERE / "passages.csv"
HOLDS = HERE / "holds.csv"
COLUMNS = ["id", "field", "old", "new", "count", "reason"]
HOLD_COLUMNS = ["id", "hold_status", "settled_by", "reason"]
FIELDS = {"scopeNote": SKOS.scopeNote, "editorialNote": SKOS.editorialNote, "provenance": DCTERMS.provenance,
          "holdReason": d.CORE.holdReason}
HOLD_STATUS = "https://w3id.org/mpc/ontology/modules/core/hold-status/"
HOLDS_LIFTABLE = {"decision-hold", "evidence-hold", "implementation-hold", "ownership-hold"}
DATE = re.compile(r"20\d\d-\d\d-\d\d")
DECISION_ID = re.compile(r"DSBP-DEC-\d{4}")
# A change named by a number sign and digits, and the predecessor's abbreviation for a parked tree change.
TRACES = re.compile(r"(?<![\w&/])#\d|\bPTC\b")


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B12 = _load("b12_build_candidate", "B12-parked-changes")
MAP_COLUMNS = B12.MAP_COLUMNS


def _rows(path: Path, columns: list[str]) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != columns:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {columns}")
        return list(reader)


def read_passages(path: Path = PASSAGES) -> list[dict]:
    """The passages, with the old column's HTML entities decoded; refused when a row names a subject that is not a
    neutral process ID, names an unknown field, has no old passage or no different new one, has a count that is not a
    whole number of 1 or more, has no reason, repeats another row, keeps a trace or a company term in its new passage,
    or drops, changes or adds a date."""
    rows = _rows(path, COLUMNS)
    terms = d.read_terms()
    seen = set()
    for r in rows:
        r["old"] = html.unescape(r["old"])
        if not d.NEW_ID.fullmatch(r["id"]):
            raise ValueError(f"{r['id']!r} is not a neutral process ID")
        if r["field"] not in FIELDS:
            raise ValueError(f"{r['id']}: unknown field {r['field']!r}")
        if not r["old"] or not r["new"] or r["old"] == r["new"]:
            raise ValueError(f"{r['id']}: a row needs an old and a different new passage")
        if not r["count"].isdigit() or int(r["count"]) < 1:
            raise ValueError(f"{r['id']}: the count must be a whole number of 1 or more")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a row needs its reason")
        new = r["new"]
        if (TRACES.search(html.unescape(new)) or d.TRACE_CODE.search(new) or d.TRACE_FILE.search(new)
                or any(rx.search(new) for _, rx, _ in terms)):
            raise ValueError(f"{r['id']}: the new passage still carries a trace or a company term")
        if DATE.findall(r["old"]) != DATE.findall(new):
            raise ValueError(f"{r['id']}: the new passage must keep the old one's dates, in order, and add none")
        key = (r["id"], r["field"], r["old"])
        if key in seen:
            raise ValueError(f"{r['id']}: two rows change the same passage")
        seen.add(key)
    return rows


def read_holds(path: Path = HOLDS) -> list[dict]:
    """The holds lifted; refused when a row names a subject that is not a neutral process ID, a value that is not a
    hold, no decision ID that settled it, or no reason, or repeats another row."""
    rows = _rows(path, HOLD_COLUMNS)
    seen = set()
    for r in rows:
        if not d.NEW_ID.fullmatch(r["id"]):
            raise ValueError(f"{r['id']!r} is not a neutral process ID")
        if r["hold_status"] not in HOLDS_LIFTABLE:
            raise ValueError(f"{r['id']}: {r['hold_status']!r} is not a hold")
        if not DECISION_ID.fullmatch(r["settled_by"]):
            raise ValueError(f"{r['id']}: settled_by must be a decision ID")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a row needs its reason")
        if r["id"] in seen:
            raise ValueError(f"{r['id']}: two rows lift a hold on one process")
        seen.add(r["id"])
    return rows


def apply(g: rdflib.Graph, rows: list[dict], passages: list[dict], holds: list[dict]) -> set[str]:
    """Replaces each passage in g in place, every one of its `count` occurrences, and lifts each hold: the process
    loses its hold status and hold reason. Returns what check V3 must approve: each process changed, by its 1.2 local
    ID. The map rows do not change."""
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    procs = d.processes(g)
    changed: set[URIRef] = set()
    for r in passages:
        s = URIRef(d.NEW_PROC + r["id"])
        if s not in procs:
            raise ValueError(f"{r['id']}: not a process in B12's core")
        pred = FIELDS[r["field"]]
        objs = [o for o in g.objects(s, pred) if r["old"] in str(o)]
        found = sum(str(o).count(r["old"]) for o in objs)
        if found != int(r["count"]) or len(objs) > 1:
            raise ValueError(f"{r['id']}: the passage occurs {found} times in {len(objs)} values of its {r['field']}, "
                             f"not {r['count']} in one")
        o = objs[0]
        g.remove((s, pred, o))
        g.add((s, pred, Literal(str(o).replace(r["old"], r["new"]), lang=o.language, datatype=o.datatype)))
        changed.add(s)
    for r in holds:
        s = URIRef(d.NEW_PROC + r["id"])
        status = URIRef(HOLD_STATUS + r["hold_status"])
        if s not in procs or (s, d.CORE.holdStatus, status) not in g:
            raise ValueError(f"{r['id']}: does not carry the hold {r['hold_status']!r} in B12's core")
        g.remove((s, d.CORE.holdStatus, None))
        g.remove((s, d.CORE.holdReason, None))
        changed.add(s)
    for s in changed:
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B13 under {DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B12.build()
    approved |= apply(g, rows, read_passages(), read_holds())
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
