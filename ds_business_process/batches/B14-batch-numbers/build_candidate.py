"""Batch B14: part 2 of the rewrite of 1.2's editorial notes, the numbers of 1.2's intake and naming-pass batches,
applied on top of batch B13 by script (DSBP-DEC-0085).

1.2 approved its rows in numbered batches, and its notes open with the batch that approved each row ("Batch 17
(2026-09-20). ...") or name the naming-pass batch that renamed it ("naming pass — generic-operational Batch 4
(2026-09-21): renamed from ..."). The number is a mark of 1.2's working method: it identifies the batch only in 1.2's
own records. `rules.csv` lists 2 rules, each a regular expression applied to every editorial note and provenance of a
process:
- R1, 478 notes that open with an intake batch: "Batch 17 (2026-09-20)" becomes "1.2's intake review of 2026-09-20";
- R2, 47 naming-pass batches: "generic-operational Batch 4 (2026-09-21)" becomes "generic-operational batch of
  2026-09-21".
Each rule states how many matches it makes and in how many values, and gives an example that it must turn into its
stated result. The date stays in every match, and 1.2 keeps the number. 525 matches on 480 processes, in 480 values.
Each changed process gets the change note "Revised by batch B14 under DSBP-DEC-0085.". No IRI and no migration-map row
changes.

The batch numbers that other notes cite ("the batch 31 distinction", "b26 precedent") are left: naming a rule in words
needs a reading of 1.2's record for each, so they wait for a later part of the rewrite.

It writes the working core, the migration map and the approved list, and the tests fail when a committed file differs
by one byte from a fresh run (DSBP-DEC-0050). `read_rules` refuses a list that breaks these rules, and `apply` refuses
a rule whose matches on B13's core are not the ones it states.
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

DECISION = "DSBP-DEC-0085"
RULES = HERE / "rules.csv"
COLUMNS = ["id", "pattern", "replacement", "count", "values", "example_old", "example_new", "reason"]
FIELDS = (SKOS.editorialNote, DCTERMS.provenance)
DATE = re.compile(r"20\d\d-\d\d-\d\d")
BATCH_NUMBER = re.compile(r"\bBatch \d+\b")


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B13 = _load("b13_build_candidate", "B13-editorial-notes")
MAP_COLUMNS = B13.MAP_COLUMNS


def read_rules(path: Path = RULES) -> list[dict]:
    """The rules, each with its pattern compiled; refused when a rule has no ID or repeats one, has a pattern that does
    not compile or matches no batch number, has counts that are not whole numbers of 1 or more (or more values than
    matches), has no reason, or has an example that it does not turn into its stated result, that keeps a batch
    number, or whose dates differ from the old ones."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    seen = set()
    for r in rows:
        if not re.fullmatch(r"R\d+", r["id"]) or r["id"] in seen:
            raise ValueError(f"{r['id']!r}: a rule needs an ID of its own, R and a number")
        seen.add(r["id"])
        try:
            r["rx"] = re.compile(r["pattern"])
        except re.error as e:
            raise ValueError(f"{r['id']}: the pattern does not compile: {e}") from None
        if "Batch " not in r["pattern"]:
            raise ValueError(f"{r['id']}: the pattern must match a batch number")
        for col in ("count", "values"):
            if not r[col].isdigit() or int(r[col]) < 1:
                raise ValueError(f"{r['id']}: {col} must be a whole number of 1 or more")
        if int(r["values"]) > int(r["count"]):
            raise ValueError(f"{r['id']}: a rule cannot change more values than it makes matches")
        if not r["reason"].strip():
            raise ValueError(f"{r['id']}: a rule needs its reason")
        got = r["rx"].sub(r["replacement"], r["example_old"])
        if got != r["example_new"] or got == r["example_old"]:
            raise ValueError(f"{r['id']}: the example gives {got!r}, not {r['example_new']!r}")
        if BATCH_NUMBER.search(r["example_new"]):
            raise ValueError(f"{r['id']}: the example's result still carries a batch number")
        if DATE.findall(r["example_old"]) != DATE.findall(r["example_new"]):
            raise ValueError(f"{r['id']}: the result must keep the old dates, in order, and add none")
    return rows


def rewrite(text: str, rules: list[dict]) -> str:
    """The text with every rule applied, in order."""
    for r in rules:
        text = r["rx"].sub(r["replacement"], text)
    return text


def apply(g: rdflib.Graph, rows: list[dict], rules: list[dict]) -> set[str]:
    """Applies the rules to every editorial note and provenance of a process in g, in place. Refuses a rule whose
    matches or values on the core differ from what it states, and a change that drops, changes or adds a date. Returns
    what check V3 must approve: each process changed, by its 1.2 local ID. The map rows do not change."""
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    procs = d.processes(g)
    found = {r["id"]: [0, 0] for r in rules}
    edits = []
    for s in sorted(procs):
        for pred in FIELDS:
            for o in list(g.objects(s, pred)):
                text = str(o)
                for r in rules:
                    n = len(r["rx"].findall(text))
                    if n:
                        found[r["id"]][0] += n
                        found[r["id"]][1] += 1
                    text = r["rx"].sub(r["replacement"], text)
                if text != str(o):
                    if DATE.findall(text) != DATE.findall(str(o)):
                        raise ValueError(f"{d.local_id(str(s))}: a rule changed the dates")
                    edits.append((s, pred, o, text))
    for r in rules:
        if found[r["id"]] != [int(r["count"]), int(r["values"])]:
            raise ValueError(f"{r['id']}: matches {found[r['id']][0]} times in {found[r['id']][1]} values, "
                             f"not {r['count']} in {r['values']}")
    changed: set[URIRef] = set()
    for s, pred, o, text in edits:
        g.remove((s, pred, o))
        g.add((s, pred, Literal(text, lang=o.language, datatype=o.datatype)))
        changed.add(s)
    for s in changed:
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B14 under {DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B13.build()
    approved |= apply(g, rows, read_rules())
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
