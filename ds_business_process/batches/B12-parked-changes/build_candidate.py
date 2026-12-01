"""Batch B12: the predecessor's parked-tree-change codes leave the core's texts, applied on top of batch B11 by script
(DSBP-DEC-0083).

After batch B11, check V5 (company neutrality) fails on 1,051 places: 1,019 IRIs in the predecessor's namespace, which
is the owner's to settle (note of 2026-12-01: batch B20, DSBP-DEC-0091, moves the module's 104 terms to the new
namespace, as the owner approved, so 915 such IRIs
remained; batch B21, DSBP-DEC-0092, moves the 256 source records, so 659 remained; batch B22, DSBP-DEC-0093,
excludes the 639 canonical facts and the 17 scoped sequences on their evidence, so 3 remain), and 32 literals. This
batch takes the 20 literals that
carry the predecessor's parked-tree-change codes (PTC-001, PTC-001-B and PTC-002), on 13 processes, with the working
file names the same passages give (the parked-changes log, the process-map file and one tree proposal). `passages.csv`
lists 41 passages. Each names the change in words:
- PTC-001, the change that moved nodes out of Refinery Planning, as "1.2's change that moved nodes out of Refinery
  Planning", or "that change" once it has been named;
- PTC-001-B, the open decision on who owns enterprise strategy, as "the enterprise strategy-ownership decision";
- PTC-002, the decision of 2026-09-18 that Refinery Planning decides the slate and run rate and Supply & Trading
  advises, as "the slate and run-rate decision", or "1.2's ruling on it" where a scope note's exclusion
  already names that decision;
- the working files as "1.2's process map" and "1.2's tree proposal for that change", or drops them where the code's
  wording already says where the change was raised.
Each row replaces one passage, which must occur exactly `count` times in the row's field of the row's subject, all in
one of its values; all of them are replaced. (B11's rows each replaced one occurrence; here a short passage such as "(CM-1-1-4, PTC-002)"
recurs in one scope note, and a count keeps the list short without widening the passage.) Each process a row changes
gets the change note "Revised by batch B12 under DSBP-DEC-0083.". No IRI and no migration-map row changes: a process's
map row already carries its 1.2 IRI, and 1.2's own text keeps the code.

Batch B13 (DSBP-DEC-0084) builds on this result and writes the working core, the migration map and the approved list;
its test makes the byte comparison (DSBP-DEC-0050). This script can still write the three files, for a look at B12's
result on its own. `read_passages` refuses a list that breaks these rules, and `apply` refuses a row that does not
match B11's core.
"""
from __future__ import annotations

import csv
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

DECISION = "DSBP-DEC-0083"
PASSAGES = HERE / "passages.csv"
COLUMNS = ["id", "field", "old", "new", "count", "reason"]
FIELDS = {"scopeNote": SKOS.scopeNote, "editorialNote": SKOS.editorialNote, "provenance": DCTERMS.provenance,
          "holdReason": d.CORE.holdReason}
DATE = re.compile(r"20\d\d-\d\d-\d\d")


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B11 = _load("b11_build_candidate", "B11-company-traces")
MAP_COLUMNS = B11.MAP_COLUMNS


def read_passages(path: Path = PASSAGES) -> list[dict]:
    """The passages, refused when a row names a subject that is not a neutral process ID, names an unknown field, has
    no old passage or no different new one, has a count that is not a whole number of 1 or more, has no reason,
    repeats another row, keeps a trace or a company term in its new passage, or drops or changes a date the old passage
    gave."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    terms = d.read_terms()
    seen = set()
    for r in rows:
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
        if d.TRACE_CODE.search(new) or d.TRACE_FILE.search(new) or any(rx.search(new) for _, rx, _ in terms):
            raise ValueError(f"{r['id']}: the new passage still carries a trace or a company term")
        if DATE.findall(r["old"]) != DATE.findall(new):
            raise ValueError(f"{r['id']}: the new passage must keep the old one's dates, in order")
        key = (r["id"], r["field"], r["old"])
        if key in seen:
            raise ValueError(f"{r['id']}: two rows change the same passage")
        seen.add(key)
    return rows


def apply(g: rdflib.Graph, rows: list[dict], passages: list[dict]) -> set[str]:
    """Replaces each passage in g in place, every one of its `count` occurrences; returns what check V3 must approve:
    each process changed, by its 1.2 local ID. The map rows do not change."""
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    procs = d.processes(g)
    changed: set[URIRef] = set()
    for r in passages:
        s = URIRef(d.NEW_PROC + r["id"])
        if s not in procs:
            raise ValueError(f"{r['id']}: not a process in B11's core")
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
    for s in changed:
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B12 under {DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B11.build()
    approved |= apply(g, rows, read_passages())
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
