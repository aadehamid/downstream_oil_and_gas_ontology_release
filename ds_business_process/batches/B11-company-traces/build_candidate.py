"""Batch B11: the predecessor's working traces leave the core's texts, applied on top of batch B10 by script
(DSBP-DEC-0082).

Check V5 (company neutrality) fails on 1,127 places in B10's core. This batch takes the slice that needs no new source
and no rewording of what a text claims: passages that cite the predecessor's own working records by code or file
name. `passages.csv` lists 80 of them:
- the predecessor's change-proposal codes (MPC-Pnn) in the provenance, change notes and scope notes of 51 processes;
  each passage keeps the date of the decision it cites, and drops the code;
- one script name in an editorial note, which the new passage names in words;
- the predecessor's working file names in the citations (`dcterms:bibliographicCitation`) of 25 module properties,
  which the new passage names in words, keeping the question or section and its date.
Each row replaces one passage, which must occur exactly once in the row's field of the row's subject. Each process a
row changes gets the change note "Revised by batch B11 under DSBP-DEC-0082."; a property gets none, since the core's
properties carry no change notes. No IRI and no migration-map row changes: a process's map row already carries its
1.2 IRI, and 1.2's own text keeps the code.

Batch B12 (DSBP-DEC-0083) builds on this result and writes the working core, the migration map and the approved list;
its test makes the byte comparison (DSBP-DEC-0050). This script can still write the three files, for a look at B11's
result on its own. `read_passages` refuses a list that breaks these rules, and `apply`
refuses a row that does not match B10's core.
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

DECISION = "DSBP-DEC-0082"
PASSAGES = HERE / "passages.csv"
COLUMNS = ["id", "field", "old", "new", "reason"]
FIELDS = {"scopeNote": SKOS.scopeNote, "definition": SKOS.definition, "changeNote": SKOS.changeNote,
          "editorialNote": SKOS.editorialNote, "provenance": DCTERMS.provenance,
          "bibliographicCitation": DCTERMS.bibliographicCitation}
PROPERTY_NAME = re.compile(r"[a-z][A-Za-z]+")
PROPOSAL_CODE = re.compile(r"MPC-P\d")
DATE = re.compile(r"20\d\d-\d\d-\d\d")


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B10 = _load("b10_build_candidate", "B10-labels")
MAP_COLUMNS = B10.MAP_COLUMNS


def read_passages(path: Path = PASSAGES) -> list[dict]:
    """The passages, refused when a row names a subject that is neither a neutral process ID nor a property name,
    names an unknown field, has no old passage or no different new one, has no reason, repeats another row, keeps a
    trace or a company term in its new passage, or drops or changes a date the old passage gave."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    terms = d.read_terms()
    seen = set()
    for r in rows:
        if not (d.NEW_ID.fullmatch(r["id"]) or PROPERTY_NAME.fullmatch(r["id"])):
            raise ValueError(f"{r['id']!r} is not a neutral process ID or a property name")
        if r["field"] not in FIELDS:
            raise ValueError(f"{r['id']}: unknown field {r['field']!r}")
        if not r["old"] or not r["new"] or r["old"] == r["new"]:
            raise ValueError(f"{r['id']}: a row needs an old and a different new passage")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a row needs its reason")
        new = r["new"]
        if (PROPOSAL_CODE.search(new) or d.TRACE_CODE.search(new) or d.TRACE_FILE.search(new)
                or any(rx.search(new) for _, rx, _ in terms)):
            raise ValueError(f"{r['id']}: the new passage still carries a trace or a company term")
        if DATE.findall(r["old"]) != DATE.findall(new):
            raise ValueError(f"{r['id']}: the new passage must keep the old one's dates, in order")
        key = (r["id"], r["field"], r["old"])
        if key in seen:
            raise ValueError(f"{r['id']}: two rows change the same passage")
        seen.add(key)
    return rows


def subject(g: rdflib.Graph, local: str) -> URIRef:
    """A process by its neutral ID, or a property by its local name; refused unless exactly one subject fits."""
    if d.NEW_ID.fullmatch(local):
        s = URIRef(d.NEW_PROC + local)
        if s in d.processes(g):
            return s
        raise ValueError(f"{local}: not a process or property in B10's core")
    procs = d.processes(g)
    hits = {s for s in g.subjects() if isinstance(s, URIRef) and s not in procs and d.local_id(str(s)) == local}
    if len(hits) != 1:
        raise ValueError(f"{local}: not a process or property in B10's core ({len(hits)} subjects fit)")
    return hits.pop()


def apply(g: rdflib.Graph, rows: list[dict], passages: list[dict]) -> set[str]:
    """Replaces each passage in g in place; returns what check V3 must approve: each process changed, by its 1.2
    local ID, and each property changed, by its local name. The map rows do not change."""
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    procs = d.processes(g)
    changed: set[URIRef] = set()
    for r in passages:
        s = subject(g, r["id"])
        pred = FIELDS[r["field"]]
        hits = [o for o in g.objects(s, pred) for _ in range(str(o).count(r["old"]))]
        if len(hits) != 1:
            raise ValueError(f"{r['id']}: the passage occurs {len(hits)} times in its {r['field']}, not once")
        o = hits[0]
        g.remove((s, pred, o))
        g.add((s, pred, Literal(str(o).replace(r["old"], r["new"]), lang=o.language, datatype=o.datatype)))
        changed.add(s)
    approved = set()
    for s in changed:
        if s in procs:
            g.add((s, SKOS.changeNote, Literal(f"Revised by batch B11 under {DECISION}.", lang="en")))
            approved.add(d.local_id(by_new[str(s)]["baseline_iri"]))
        else:
            approved.add(d.local_id(str(s)))
    return approved


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B10.build()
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
