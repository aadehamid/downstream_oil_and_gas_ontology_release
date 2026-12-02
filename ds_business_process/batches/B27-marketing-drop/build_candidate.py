"""Batch B27: the untested Marketing facts dropped on the owner's sample rule, applied on top of batch B26 by script
(DSBP-DEC-0098).

Batch B24's PLAN.md proposed to test a sample of 20 of the Marketing group's held facts and to propose dropping the
group if fewer than 5 find evidence. The owner chose, on the decision card of 2026-12-01, "Yes: sample 20, drop if
under 5". The sample (`sample.csv`) read 20 facts: 14 that an earlier pass examined and 6 drawn at random from the
facts nobody had tested. 1 passes, so this batch drops the untested facts, delegated under DSBP-DEC-0040:

* The group is B22's held facts whose fact-map row still holds them and whose subject and object both sit under
  Marketing, each end placed under its ancestor two levels below the root (`skos:broader`), as B24's PLAN.md groups
  them.
* The pool is the group less the facts the earlier pass examined. The restored facts are retained in the fact map, so
  they are not in the group.
* Every fact of the pool is dropped, the drawn ones among them. Its fact-map row stays excluded with no new IRI, and its
  note turns from "held: ..." to "dropped: ..." with the reason, as batch B22 records the facts it dropped. `dropped.csv`
  lists each.

The batch refuses a sample of another size, with a row twice, an unknown kind or verdict, or no reason; a sampled fact
outside the group; 5 or more passes; drawn rows that a fresh run of the draw does not give; a drawn fact that passes;
and a fact the fact map does not hold. The core does not change: the facts left it with batch B22.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map, the
removals list and `dropped.csv`, and its test fails when a written file differs by one byte from a fresh run
(DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import random
import sys
from pathlib import Path

import rdflib
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0098"
SAMPLE = HERE / "sample.csv"
GROUP = "Marketing"
SIZE = 20  # the sample the owner's rule reads
LINE = 5  # the rule drops the group when fewer than this many sampled facts pass
SEED = 20261201  # the draw: random.Random(SEED).sample(pool sorted by record, number drawn)
KINDS = ("earlier pass", "drawn")
VERDICTS = ("passes", "not restorable")
DROPPED_COLUMNS = ["record", "subject", "subject_label", "predicate", "object", "object_label", "drawn", "reason"]


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B26 = _load("b26_build_candidate", "B26-relationship-vocabulary")
B25, B24 = B26.B25, B26.B24
B22 = B24.B22
MAP_COLUMNS = B26.MAP_COLUMNS


def read_sample(path: Path = SAMPLE) -> list[dict]:
    """The sampled facts, refused when there are not 20, a record is listed twice, a kind or verdict is unknown, or a
    row gives no reason."""
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    if len(rows) != SIZE:
        raise ValueError(f"the sample has {len(rows)} facts; the rule reads {SIZE}")
    seen = set()
    for r in rows:
        if r["record"] in seen:
            raise ValueError(f"{r['record']}: listed twice")
        seen.add(r["record"])
        if r["how_chosen"] not in KINDS or r["verdict"] not in VERDICTS:
            raise ValueError(f"{r['record']}: unknown kind or verdict {r['how_chosen']!r}, {r['verdict']!r}")
        if not r["reason"].strip():
            raise ValueError(f"{r['record']}: no reason for the verdict")
    return rows


def area(g: rdflib.Graph, p) -> rdflib.term.Node:
    """The process's ancestor two levels below the root, or the process itself when it sits that high or higher."""
    chain = [p, *sorted(B22.ancestors(g, p), key=lambda a: -len(B22.ancestors(g, a)))]
    chain.reverse()  # the root first
    return chain[2] if len(chain) > 2 else chain[-1]


def group(g: rdflib.Graph, fact_rows: list[dict]) -> list[dict]:
    """B22's held facts that the fact map still holds and whose subject and object both sit under Marketing, by record.
    Refuses a core in which no process or more than one carries the group's label."""
    procs = d.processes(g)
    hits = [p for p in procs if str(g.value(p, SKOS.prefLabel)) == GROUP]
    if len(hits) != 1:
        raise ValueError(f"{len(hits)} processes are labelled {GROUP!r}; the group needs exactly one")
    by_id = {d.local_id(str(p)): p for p in procs}
    holds = {r["baseline_iri"] for r in fact_rows if r["status"] == "excluded" and r["note"].startswith("held: ")}
    held = B24.held_facts()
    return sorted((r for k, r in held.items() if k in holds and area(g, by_id[r["subject"]]) == hits[0]
                   and area(g, by_id[r["object"]]) == hits[0]), key=lambda r: r["record"])


def pool(g: rdflib.Graph, fact_rows: list[dict], sample: list[dict]) -> list[dict]:
    """The group less the facts the earlier pass examined, sorted by record: the facts nobody had tested."""
    examined = {r["record"] for r in sample if r["how_chosen"] == "earlier pass"}
    return [r for r in group(g, fact_rows) if r["record"] not in examined]


def reason(drawn: bool) -> str:
    """The reason a dropped fact carries, in `dropped.csv` and in its fact-map note."""
    sample = read_sample()
    passes = sum(r["verdict"] == "passes" for r in sample)
    text = (f"Marketing group dropped on the owner's sample rule, {DECISION}: {passes} of a sample of {len(sample)} "
            f"Marketing facts found public evidence, fewer than {LINE}")
    if drawn:
        return text + "; this fact was drawn for the sample and found none"
    return text + "; this fact was not tested on its own"


def select(g: rdflib.Graph, fact_rows: list[dict], sample: list[dict]) -> list[dict]:
    """The rows of `dropped.csv`: every fact of the pool. Refuses a sampled fact outside the group, 5 or more passes,
    drawn rows that a fresh run of the draw does not give, and a drawn fact that passes."""
    in_group = {r["record"] for r in group(g, fact_rows)}
    restored = {r["baseline_iri"] for r in B24.read_restored() + B25.read_restored()}
    for r in sample:
        if r["record"] not in in_group and not (r["how_chosen"] == "earlier pass" and r["record"] in restored):
            raise ValueError(f"{r['record']}: not a held fact of the {GROUP} group")
    passes = sum(r["verdict"] == "passes" for r in sample)
    if passes >= LINE:
        raise ValueError(f"{passes} sampled facts pass; the rule drops the group only when fewer than {LINE} pass")
    drawn = [r for r in sample if r["how_chosen"] == "drawn"]
    if any(r["verdict"] == "passes" for r in drawn):
        raise ValueError("a drawn fact that passes is restored, not dropped")
    candidates = pool(g, fact_rows, sample)
    again = [r["record"] for r in random.Random(SEED).sample(candidates, len(drawn))]
    if again != [r["record"] for r in drawn]:
        raise ValueError("the sample's drawn rows do not repeat the draw from the pool")
    names = {r["record"] for r in drawn}
    return [{"record": r["record"], "subject": r["subject"], "subject_label": r["subject_label"],
             "predicate": r["predicate"], "object": r["object"], "object_label": r["object_label"],
             "drawn": "yes" if r["record"] in names else "no", "reason": reason(r["record"] in names)}
            for r in candidates]


def drop(fact_rows: list[dict], table: list[dict]) -> list[dict]:
    """The fact map with each dropped fact's note turned from held to dropped. Refuses a fact the map does not hold."""
    fact_rows = [dict(r) for r in fact_rows]
    by_iri = {r["baseline_iri"]: r for r in fact_rows}
    for t in table:
        row = by_iri.get(t["record"])
        if row is None or row["status"] != "excluded" or row["new_iri"] or not row["note"].startswith("held: "):
            raise ValueError(f"{t['record']}: the fact map does not hold it as held by B22")
        row["note"] = f"dropped: {t['reason']}"
    return fact_rows


def build() -> tuple:
    """B26's core, unchanged, with the untested Marketing facts dropped in the fact map, and the files that record
    it."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals = B26.build()
    table = select(g, fact_rows, read_sample())
    return g, rows, approved, term_rows, source_rows, drop(fact_rows, table), removals, table


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--term-map-out", type=Path, required=True, help="where to write the module terms' map (CSV)")
    ap.add_argument("--source-map-out", type=Path, required=True, help="where to write the source records' map (CSV)")
    ap.add_argument("--fact-map-out", type=Path, required=True, help="where to write the facts' map (CSV)")
    ap.add_argument("--removals-out", type=Path, required=True, help="where to write the removals for check V7")
    ap.add_argument("--dropped-out", type=Path, required=True, help="where to write the dropped facts (CSV)")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, table = build()
    g.serialize(a.out, format="turtle")
    for path, data, columns in ((a.map_out, rows, MAP_COLUMNS), (a.term_map_out, term_rows, MAP_COLUMNS),
                                (a.source_map_out, source_rows, MAP_COLUMNS), (a.fact_map_out, fact_rows, MAP_COLUMNS),
                                (a.dropped_out, table, DROPPED_COLUMNS)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    # The removals are check V7's: direct triples between processes. The dropped facts' triples stay out of the core,
    # so the list and its header are B26's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
