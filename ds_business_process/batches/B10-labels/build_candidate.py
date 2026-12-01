"""Batch B10: the label review, applied on top of batch B9 by script (DSBP-DEC-0081).

Batch B7 rewrote nine processes' definitions from public sources and left each label that no longer matched its
definition "to the label review". `labels.csv` lists those nine: the process, its label in B9's core, its new label
and the reason. The new label is verb first, as the core's activity labels are, and says no more than the definition.
For each row this script:
- sets the new preferred label and keeps the old one as the concept's prior preferred label
  (`core:priorPreferredLabel`), as batch B3 did for its renames; the IRI does not change;
- marks the process's migration-map row `relabeled` where it was `retained` (a row already `modified` stays so), and
  adds "relabeled (DSBP-DEC-0081)" after its note;
- adds a change note naming DSBP-DEC-0081.
`notes.csv` then replaces, in the scope notes that name a relabeled process by its old label, that one passage, which
must occur exactly once there. Each process a row changes gets the same change note.

Batch B11 (DSBP-DEC-0082) builds on this result, and batch B12 (DSBP-DEC-0083) on B11's, and writes the working core,
the migration map and the approved list; B12's test makes the byte comparison (DSBP-DEC-0050). This script can still write the three files, for a look at B10's
result on its own. `read_labels` and `read_notes` refuse a list that breaks these rules,
and `apply` refuses a row that does not match B9's core.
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

DECISION = "DSBP-DEC-0081"
LABELS = HERE / "labels.csv"
LABEL_COLUMNS = ["id", "label", "new_label", "reason"]
NOTES = HERE / "notes.csv"
NOTE_COLUMNS = ["id", "label", "field", "old", "new", "reason"]
NOTE_FIELDS = {"scopeNote": SKOS.scopeNote, "definition": SKOS.definition}
MAP_NOTE = f"relabeled ({DECISION})"


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B9 = _load("b9_build_candidate", "B9-process-moves")
MAP_COLUMNS = B9.MAP_COLUMNS


def _read(path: Path, columns: list[str]) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != columns:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {columns}")
        return list(reader)


def read_labels(path: Path = LABELS) -> list[dict]:
    """The relabels, refused when a row names an ID that is not a neutral process ID, relabels a process twice, gives
    an empty or unchanged label, or has no reason, so that a typo cannot be applied silently."""
    rows = _read(path, LABEL_COLUMNS)
    seen = set()
    for r in rows:
        if not d.NEW_ID.fullmatch(r["id"]):
            raise ValueError(f"{r['id']!r} is not a neutral process ID")
        if r["id"] in seen:
            raise ValueError(f"{r['id']}: two rows relabel the same process")
        seen.add(r["id"])
        if not r["new_label"].strip() or r["new_label"] == r["label"]:
            raise ValueError(f"{r['id']}: a relabel needs a new label that differs from the old one")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a relabel needs its reason")
    if len({r["new_label"] for r in rows}) != len(rows):
        raise ValueError("two rows give the same new label")
    return rows


def read_notes(path: Path = NOTES) -> list[dict]:
    """The note passages, refused like the relabels, and when a row names an unknown field or repeats another row."""
    rows = _read(path, NOTE_COLUMNS)
    seen = set()
    for r in rows:
        if not d.NEW_ID.fullmatch(r["id"]):
            raise ValueError(f"{r['id']!r} is not a neutral process ID")
        if r["field"] not in NOTE_FIELDS:
            raise ValueError(f"{r['id']}: unknown field {r['field']!r}")
        if not r["old"] or not r["new"] or r["old"] == r["new"]:
            raise ValueError(f"{r['id']}: a note row needs an old and a different new passage")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a note row needs its reason")
        key = (r["id"], r["field"], r["old"])
        if key in seen:
            raise ValueError(f"{r['id']}: two rows change the same passage")
        seen.add(key)
    return rows


def proc(local: str) -> URIRef:
    return URIRef(d.NEW_PROC + local)


def apply(g: rdflib.Graph, rows: list[dict], labels: list[dict], notes: list[dict]) -> set[str]:
    """Applies the relabels and then the note passages to g and rows in place; returns what check V3 must approve:
    each process either changes, by its 1.2 local ID."""
    procs = d.processes(g)
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    taken = {str(o) for s in procs for o in g.objects(s, SKOS.prefLabel)}
    changed: set[URIRef] = set()
    for r in labels:
        s = proc(r["id"])
        if s not in procs:
            raise ValueError(f"{r['id']}: not a process in B9's core")
        if str(g.value(s, SKOS.prefLabel)) != r["label"]:
            raise ValueError(f"{r['id']}: B9's core labels it {g.value(s, SKOS.prefLabel)!r}, not {r['label']!r}")
        if r["new_label"] in taken:
            raise ValueError(f"{r['id']}: another process in B9's core is labelled {r['new_label']!r}")
        old = g.value(s, SKOS.prefLabel)
        g.add((s, d.CORE.priorPreferredLabel, old))
        g.set((s, SKOS.prefLabel, Literal(r["new_label"], lang=old.language)))
        row = by_new[str(s)]
        if row["status"] == "retained":
            row["status"] = "relabeled"
        row["note"] = f"{row['note']}; {MAP_NOTE}" if row["note"] else MAP_NOTE
        changed.add(s)
    for r in notes:
        s = proc(r["id"])
        if s not in procs:
            raise ValueError(f"{r['id']}: not a process in B9's core")
        if str(g.value(s, SKOS.prefLabel)) != r["label"]:
            raise ValueError(f"{r['id']}: the core labels it {g.value(s, SKOS.prefLabel)!r}, not {r['label']!r}")
        pred = NOTE_FIELDS[r["field"]]
        hits = [o for o in g.objects(s, pred) for _ in range(str(o).count(r["old"]))]
        if len(hits) != 1:
            raise ValueError(f"{r['id']}: the passage occurs {len(hits)} times in its {r['field']}, not once")
        o = hits[0]
        g.remove((s, pred, o))
        g.add((s, pred, Literal(str(o).replace(r["old"], r["new"]), lang=o.language, datatype=o.datatype)))
        changed.add(s)
    for s in changed:
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B10 under {DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B9.build()
    approved |= apply(g, rows, read_labels(), read_notes())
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
