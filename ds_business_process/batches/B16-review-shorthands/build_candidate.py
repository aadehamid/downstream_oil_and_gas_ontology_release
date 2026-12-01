"""Batch B16: part 4 of the rewrite of 1.2's editorial notes, the short forms of 1.2's review batches, applied on top
of batch B15 by script (DSBP-DEC-0087).

1.2's notes cite its review batches in two forms: in full ("the batch 31 distinction") and in a short form, the
letter b and the batch's number ("b26 precedent", "b23/24 rows", "b10/15/16/20 line"). The short form is a mark of
1.2's working method that a reader of the core cannot decode. 1.2's handoff record for its definition review uses it for
the review batches, of which 1.2's worklog records 42, 01 to 42. This batch writes each short form out in the full form the core's other citations use: "b26"
becomes "batch 26", and a list such as "b23/24" or "b10/b23" becomes "batches 23/24" or "batches 10/23". `rules.csv`
lists 5 rules, each a regular expression applied to every scope note, editorial note, provenance and key input flow of
a process, longest list first:
- R1, 1 match: a list of six batches;
- R2, 6 matches: a list of four;
- R3, 3 matches: a list of three;
- R4, 29 matches: a list of two;
- R5, 181 matches: one batch.
In a key input flow, where a bare "(batch 37)" could be read as a batch of product, each rule writes the batch as
1.2's review batch ("Daily reconciled positions (1.2's review batch 37)"): 11 matches, in 11 values on 10 processes.
Each rule states how many matches it makes and in how many values, and gives a real passage of B15's core that it must
turn into its stated result. 220 citations, 278 batch numbers, change 147 values on 113 processes. Every number and
date stays, and no claim changes: the citations still name the same batches, and each still resolves through batch
B14's `removed-labels.csv`, which keeps the label each of these batches gave the notes it opened. `removed-shorthands.csv`
records each replaced passage (process, field, rule, batches and passage). Each changed process gets the change note
"Revised by batch B16 under DSBP-DEC-0087.". No IRI and no migration-map row changes.

Naming each cited batch's rule in words, so that no batch number is left, needs a reading of each rule and is left
for a later part.

It writes the working core, the migration map, the approved list and, with `--shorthands-out`,
`removed-shorthands.csv`, and the tests fail when a committed file differs by one byte from a fresh run
(DSBP-DEC-0050). `read_rules` refuses a list that breaks these rules, and `apply` refuses a rule whose matches on B15's
core are not the ones it states.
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

DECISION = "DSBP-DEC-0087"
RULES = HERE / "rules.csv"
REMOVED = HERE / "removed-shorthands.csv"
REMOVED_COLUMNS = ["id", "field", "rule", "batches", "passage"]
COLUMNS = ["id", "pattern", "replacement", "flow_replacement", "count", "values", "example_old", "example_new",
           "reason"]
FIELDS = {SKOS.scopeNote: "scopeNote", SKOS.editorialNote: "editorialNote", DCTERMS.provenance: "provenance",
          d.CORE.keyInputFlow: "keyInputFlow"}
DATE = re.compile(r"20\d\d-\d\d-\d\d")
# A review batch of 1.2 in the short form: "b26", or a list such as "b23/24" or "b10/b23".
SHORT = re.compile(r"\bb\d+(?:/b?\d+)*\b")
# The same in either letter case, which no result may keep.
ANY_SHORT = re.compile(r"\b[Bb]\d+(?:/[Bb]?\d+)*\b")
NUMBER = re.compile(r"\d+")
# In a key input flow a bare "(batch 37)" could be read as a batch of product, so there a rule writes the batch as
# 1.2's review batch; this is a citation left bare in a key input flow.
FLOW = "keyInputFlow"
FLOW_PREFIX = "1.2's review "
BARE_IN_FLOW = re.compile(r"(?<!1\.2's review )\bbatch(?:es)? \d")


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B15 = _load("b15_build_candidate", "B15-step-names")
MAP_COLUMNS = B15.MAP_COLUMNS


def read_rules(path: Path = RULES) -> list[dict]:
    """The rules, each with its pattern compiled; refused when a rule has no ID or repeats one, has a pattern that does
    not compile or matches no short form, has counts that are not whole numbers of 1 or more (or more values than
    matches), has no reason, or has an example that it does not turn into its stated result, that keeps a short form,
    or whose batch numbers or dates differ from the old ones."""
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
        if not hits or not all(SHORT.fullmatch(m.group(0)) for m in hits):
            raise ValueError(f"{r['id']}: the pattern must match a short form of a batch")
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
        if ANY_SHORT.search(r["example_new"]):
            raise ValueError(f"{r['id']}: the example's result still carries a short form")
        if NUMBER.findall(r["example_old"]) != NUMBER.findall(r["example_new"]):
            raise ValueError(f"{r['id']}: the result must keep the old numbers and dates, in order, and add none")
        if r["flow_replacement"] != FLOW_PREFIX + r["replacement"]:
            raise ValueError(f"{r['id']}: in a key input flow the replacement must be {FLOW_PREFIX!r} and the "
                             f"replacement, not {r['flow_replacement']!r}")
    return rows


def replacement(r: dict, field: str) -> str:
    """The rule's replacement in this field: in a key input flow, the batch written as 1.2's review batch."""
    return r["flow_replacement"] if field == FLOW else r["replacement"]


def rewrite(text: str, rules: list[dict], field: str = "") -> str:
    """The text with every rule applied, in order, as in the given field."""
    for r in rules:
        text = r["rx"].sub(replacement(r, field), text)
    return text


def apply(g: rdflib.Graph, rows: list[dict], rules: list[dict]) -> set[str]:
    """Applies the rules to every scope note, editorial note, provenance and key input flow of a process in g, in
    place. Refuses a rule whose matches or values on the core differ from what it states, and a change that drops,
    changes or adds a number or date. Returns what check V3 must approve: each process changed, by its 1.2 local ID.
    The map rows do not change."""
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
                    text = r["rx"].sub(replacement(r, FIELDS[pred]), text)
                if text != str(o):
                    if NUMBER.findall(text.replace(FLOW_PREFIX, "")) != NUMBER.findall(str(o)):
                        raise ValueError(f"{d.local_id(str(s))}: a rule changed the numbers or dates")
                    if FIELDS[pred] == FLOW and BARE_IN_FLOW.search(text):
                        raise ValueError(f"{d.local_id(str(s))}: a key input flow keeps a bare batch citation")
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
        g.add((s, SKOS.changeNote, Literal(f"Revised by batch B16 under {DECISION}.", lang="en")))
    return {d.local_id(by_new[str(s)]["baseline_iri"]) for s in changed}


def removed_shorthands(g: rdflib.Graph, rules: list[dict]) -> list[dict]:
    """Every short form the rules replace in g (B15's core), one row per match, in the order of the processes' neutral
    IDs, then field, then literal, then position: the process, the field, the rule, the batch numbers as 1.2 wrote them
    (joined by "/") and the passage the rule replaces. The migration map gives each process's 1.2 IRI. Read before
    `apply` changes g."""
    out = []
    for s in sorted(d.processes(g), key=lambda x: d.local_id(str(x))):
        for pred, name in FIELDS.items():
            for o in sorted(g.objects(s, pred), key=str):
                text = str(o)
                for r in rules:
                    for m in r["rx"].finditer(text):
                        out.append({"id": d.local_id(str(s)), "field": name, "rule": r["id"],
                                    "batches": "/".join(NUMBER.findall(m.group(0))), "passage": m.group(0)})
                    text = r["rx"].sub(replacement(r, name), text)
    return out


def write_removed(shorthands: list[dict], path: Path = REMOVED) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REMOVED_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(shorthands)


def build_with_shorthands() -> tuple[rdflib.Graph, list[dict], set[str], list[dict]]:
    g, rows, approved = B15.build()
    rules = read_rules()
    shorthands = removed_shorthands(g, rules)
    approved |= apply(g, rows, rules)
    return g, rows, approved, shorthands


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B15.build()
    approved |= apply(g, rows, read_rules())
    return g, rows, approved


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--shorthands-out", type=Path, help="where to write the replaced short forms (removed-shorthands.csv)")
    a = ap.parse_args()
    g, rows, approved, shorthands = build_with_shorthands()
    if a.shorthands_out:
        write_removed(shorthands, a.shorthands_out)
    g.serialize(a.out, format="turtle")
    with a.map_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
