"""Batch B15: part 3 of the rewrite of 1.2's editorial notes, the names of 1.2's steps, applied on top of batch B14 by
script (DSBP-DEC-0086).

1.2 built its taxonomy in numbered steps, and its notes name them: "Step 3d naming pass", "the Step 3d tree pass",
"the Step 3b human gate". The number is a mark of 1.2's working method. 1.2's worklog names step 3b its definition
triangulation, which ended at a human gate, and step 3d its tree reconciliation, which began with a naming pass and
ended with a consolidated tree pass. The notes also name step 3b bare ("scored STRONG at 3b"). `rules.csv` lists 7
rules, each a regular expression applied to every editorial note and provenance of a process:
- R1, 96 matches: "Step 3d naming pass" becomes "1.2's naming pass";
- R2, 3 matches: "the Step 3d tree pass" becomes "1.2's tree pass";
- R3, 2 matches: "Step 3d tree pass for 1.2's change" becomes "1.2's tree pass for its change";
- R4, 4 matches: "the Step 3b human gate" becomes "the human gate of 1.2's definition triangulation";
- R5, 1 match: "cosmetic Step 3d item" becomes "cosmetic item of 1.2's tree reconciliation";
- R6, 18 matches: "at 3b" becomes "in 1.2's definition triangulation";
- R7, 1 match: "Workbook 3b review note" becomes "1.2's definition-triangulation review note".
Each rule states how many matches it makes and in how many values, and gives an example that it must turn into its
stated result. Every date stays, and 1.2 keeps the step numbers in its own text. 125 matches on 118 processes, in 118
values. No note in the core cites a step this batch removes by its number, so no anchor leaves the core; `removed-steps.csv` still records
each removed passage (process, field, rule, step and passage), as batch B14's `removed-labels.csv` does. Each changed
process gets the change note "Revised by batch B15 under DSBP-DEC-0086.". No IRI and no migration-map row changes.

Left: the 16 module-property citations of "1.2's Step 4 modelling decisions", which name a document of 1.2 by its
title; the "(Step 3b)" in the definition of the class for an APQC mapping decision, which is a definition, not a
note; and the 4 references to "playbook step 7" on DSBP-P-000109 and DSBP-P-000118, whose step 1.2's records do not
name plainly.

It writes the working core, the migration map, the approved list and, with `--steps-out`, `removed-steps.csv`, and the
tests fail when a committed file differs by one byte from a fresh run (DSBP-DEC-0050). `read_rules` refuses a list that
breaks these rules, and `apply` refuses a rule whose matches on B14's core are not the ones it states.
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

DECISION = "DSBP-DEC-0086"
RULES = HERE / "rules.csv"
REMOVED = HERE / "removed-steps.csv"
REMOVED_COLUMNS = ["id", "field", "rule", "step", "passage"]
COLUMNS = ["id", "pattern", "replacement", "count", "values", "example_old", "example_new", "reason"]
FIELDS = (SKOS.editorialNote, DCTERMS.provenance)
DATE = re.compile(r"20\d\d-\d\d-\d\d")
# A step of 1.2 named by its number: "Step 3d", "step 7", or a bare "3b" ("scored STRONG at 3b").
STEP = re.compile(r"\b(?:[Ss]tep (\d+[a-z]?)|(3[a-d]))\b")


def step_of(m: re.Match) -> str:
    """The step number a STEP match names."""
    return m.group(1) or m.group(2)


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B14 = _load("b14_build_candidate", "B14-batch-numbers")
MAP_COLUMNS = B14.MAP_COLUMNS


def read_rules(path: Path = RULES) -> list[dict]:
    """The rules, each with its pattern compiled; refused when a rule has no ID or repeats one, has a pattern that does
    not compile or names no step, has counts that are not whole numbers of 1 or more (or more values than matches), has
    no reason, or has an example that it does not turn into its stated result, that keeps a step number, or whose dates
    differ from the old ones."""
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
        hits = list(r["rx"].finditer(r["example_old"]))
        if not hits or not all(STEP.search(m.group(0)) for m in hits):
            raise ValueError(f"{r['id']}: the pattern must match a step name")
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
        if STEP.search(r["example_new"]):
            raise ValueError(f"{r['id']}: the example's result still carries a step number")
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
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B15 under {DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def removed_steps(g: rdflib.Graph, rules: list[dict]) -> list[dict]:
    """Every step name the rules remove from g (B14's core), one row per match, in the order of the processes' neutral
    IDs, then field, then literal, then position: the process, the field, the rule, the step number as 1.2 wrote it
    and the whole passage the rule replaces. The migration map gives each process's 1.2 IRI. Read before `apply`
    changes g."""
    out = []
    for s in sorted(d.processes(g), key=lambda x: d.local_id(str(x))):
        for pred in FIELDS:
            name = "editorialNote" if pred == SKOS.editorialNote else "provenance"
            for o in sorted(g.objects(s, pred), key=str):
                text = str(o)
                for r in rules:
                    for m in r["rx"].finditer(text):
                        out.append({"id": d.local_id(str(s)), "field": name, "rule": r["id"],
                                    "step": step_of(STEP.search(m.group(0))), "passage": m.group(0)})
                    text = r["rx"].sub(r["replacement"], text)
    return out


def write_removed(steps: list[dict], path: Path = REMOVED) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REMOVED_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(steps)


def build_with_steps() -> tuple[rdflib.Graph, list[dict], set[str], list[dict]]:
    g, rows, approved = B14.build()
    rules = read_rules()
    steps = removed_steps(g, rules)
    approved |= apply(g, rows, rules)
    return g, rows, approved, steps


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B14.build()
    approved |= apply(g, rows, read_rules())
    return g, rows, approved


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--steps-out", type=Path, help="where to write the removed step names (removed-steps.csv)")
    a = ap.parse_args()
    g, rows, approved, steps = build_with_steps()
    if a.steps_out:
        write_removed(steps, a.steps_out)
    g.serialize(a.out, format="turtle")
    with a.map_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
