"""Batch B45 (C9): Marketing's template steps lifted into their parents' scope notes, and two merges, applied on top of
batch B28 by script (DSBP-DEC-0120).

The owner chose "Merges and lifts; moves one by one" on the trims card of 2026-12-02 (02:20 UTC). This batch builds
trims T18 to T21 of the balance sweep (`wave1/balance/COMBINED.md`, section 3) without any move, under the fidelity
rule the integrator added the same day: each removed process's downstream-specific content must land in the process
that stays, or the change does not happen.

The changes are declared, not coded, so the integrator can re-chain the batch by changing one line (`PREVIOUS`):

* `lifts.csv` names each removed process, `lift` or `merge`, and its survivor. A lifted step becomes text in its
  parent's scope note; a merged process's work goes into its survivor's definition, scope note and flows.
* `survivors.csv` gives the new scope note of Market Analysis & Insight and the widened definitions of the two merges'
  survivors.
* `held.csv` lists what the trims proposed and this batch does not build: two merges the fidelity rule stops and the
  moves the owner decides one by one. The script refuses a held process in `lifts.csv`.

For each survivor the script adds one scope note, "Steps and merged work ...", holding for each removed process its
label, its definition, the sentences of its scope note other than the "Excludes ..." one, its
in-scope line and its inputs and output, all word for word (a merged process carries its whole scope note and its
purpose). It copies every `dcterms:source` and `dcterms:references` (the APQC element 1.2 mapped the step to) of a removed
process to its survivor, so no source or APQC element loses its last citation, and a merged process's input and
output flows. It adds a change note to each survivor, and removes the removed processes with every triple naming them.
Each removed process's migration-map row turns `excluded`, with no new IRI, and its note names the survivor's IRI;
each removed process's old code joins the approved list, with each survivor's ID.

It refuses a removed process that is not in the core, a survivor that is not, a survivor that is itself removed, a
lifted step whose survivor is not its parent or, under a merge, its grandparent through the merged process, a removed
process with a child that is not removed too, and a removed process that any triple outside the removed set names
other than as a child.

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map, the
removals list and the fidelity table (`fidelity.csv`), and its test fails when a written file differs by one byte from
a fresh run (DSBP-DEC-0050).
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

DECISION = "DSBP-DEC-0120"
PREVIOUS = "B28-code-list-notations"  # the batch this one builds on; the integrator re-chains here
CHANGE_NOTE = f"Revised by batch B45 under {DECISION}."
STEPS_HEAD = ("Steps and merged work this process covers, each a process of its own in 1.2 (the migration map records "
              "each), in their own words:")
INPUT, OUTPUT, PURPOSE = d.DSBP.keyInputFlow, d.DSBP.primaryOutputFlow, d.DSBP.primaryPurpose
REGULATORY = re.compile(r"\b(?:\d+ CFR Part \d+|Part \d+|EPA|EIA|privacy|consent|competition-law|competitively "
                        r"sensitive|personal data|lawful basis)\b")


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PREV = _load("b45_previous_build_candidate", PREVIOUS)
MAP_COLUMNS = PREV.MAP_COLUMNS
FIDELITY_COLUMNS = ["process", "label", "trim", "change", "survivor", "survivor_label", "distinctive_items", "lands_in"]


def read_csv(name: str) -> list[dict]:
    with (HERE / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def text(g: rdflib.Graph, x: URIRef, p) -> str:
    v = g.value(x, p)
    return str(v) if v is not None else ""


def scope_parts(scope: str) -> tuple[list[str], str]:
    """A 1.2 scope note's prose sentences other than its "Excludes ..." one, and its in-scope line."""
    prose, _, rest = scope.partition("\nIn scope:")
    inscope = rest.split("\nOut of scope:")[0].strip()
    sentences = re.split(r"(?<=[.;])\s+(?=[A-Z'])", prose.strip())
    keep = [s for s in sentences if s and not s.startswith("Excludes ")]
    return keep, inscope


def carried(g: rdflib.Graph, x: URIRef, change: str) -> str:
    """The words a removed process leaves in its survivor's scope note."""
    label, definition = text(g, x, SKOS.prefLabel), text(g, x, SKOS.definition)
    scope = text(g, x, SKOS.scopeNote)
    parts = [f"{label}: {definition}"]
    if change == "merge":
        parts.append(" ".join(scope.split("\n")))
        if text(g, x, PURPOSE):
            parts.append(f"Purpose: {text(g, x, PURPOSE)}")
    else:
        prose, inscope = scope_parts(scope)
        parts += prose
        if inscope:
            parts.append(f"In scope: {inscope}.")
    inputs = sorted(str(v) for v in g.objects(x, INPUT))
    if inputs:
        parts.append("Inputs: " + "; ".join(inputs) + ".")
    if text(g, x, OUTPUT):
        parts.append(f"Output: {text(g, x, OUTPUT)}.")
    return " ".join(parts)


def distinctive(g: rdflib.Graph, x: URIRef) -> list[str]:
    """The items the fidelity table names for a removed process: the list its definition gives between dashes (or the
    definition's opening clause), its output, and every regulatory or data-control term in its text."""
    definition = text(g, x, SKOS.definition)
    m = re.search(r"—\s*(.+?)\s*—", definition)
    if m:
        items = [i.strip() for i in re.split(r",\s*(?:and\s+)?", m.group(1)) if len(i.strip()) > 3]
    else:
        items = [re.split(r"[,;—]", definition)[0].strip()]
    if text(g, x, OUTPUT):
        items.append(text(g, x, OUTPUT))
    whole = " ".join([definition, text(g, x, SKOS.scopeNote)])
    items += sorted(set(REGULATORY.findall(whole)))
    seen, out = set(), []
    for i in items:
        if i.lower() not in seen:
            seen.add(i.lower())
            out.append(i)
    return out


def plan(g: rdflib.Graph) -> list[dict]:
    """lifts.csv, checked against the core."""
    rows = read_csv("lifts.csv")
    held = {r["process"] for r in read_csv("held.csv")}
    procs = d.processes(g)
    removed = {URIRef(r["process"]) for r in rows}
    merged = {URIRef(r["process"]): URIRef(r["survivor"]) for r in rows if r["change"] == "merge"}
    if len(removed) != len(rows):
        raise ValueError("lifts.csv names a process twice")
    for r in rows:
        x, s = URIRef(r["process"]), URIRef(r["survivor"])
        if r["process"] in held:
            raise ValueError(f"{d.local_id(r['process'])} is held (held.csv) and cannot be built")
        if r["change"] not in {"lift", "merge"}:
            raise ValueError(f"{d.local_id(r['process'])}: unknown change {r['change']!r}")
        if x not in procs:
            raise ValueError(f"{d.local_id(r['process'])} is not a process in the core")
        if s not in procs or s in removed:
            raise ValueError(f"{d.local_id(r['process'])}: survivor {d.local_id(r['survivor'])} is not a kept process")
        parent = g.value(x, SKOS.broader)
        if r["change"] == "lift" and parent != s and merged.get(parent) != s:
            raise ValueError(f"{d.local_id(r['process'])}: a lifted step's survivor must be its parent, or the "
                             f"survivor of the parent's merge")
        for child in g.subjects(SKOS.broader, x):
            if child not in removed:
                raise ValueError(f"{d.local_id(r['process'])} has a child {d.local_id(str(child))} that stays")
        for sub, pred in g.subject_predicates(x):
            if sub not in removed and pred != SKOS.broader:
                raise ValueError(f"{d.local_id(str(sub))} names {d.local_id(r['process'])} by {pred}")
    return rows


def apply(g: rdflib.Graph, rows: list[dict]) -> tuple[rdflib.Graph, list[dict]]:
    """The core with each survivor carrying its removed processes and each removed process gone, and the fidelity
    table."""
    table = []
    by_survivor: dict[URIRef, list[str]] = {}
    for r in rows:
        x, s = URIRef(r["process"]), URIRef(r["survivor"])
        by_survivor.setdefault(s, []).append(carried(g, x, r["change"]))
        for prop in (DCTERMS.source, DCTERMS.references):
            for src in g.objects(x, prop):
                g.add((s, prop, src))
        if r["change"] == "merge":
            for p in (INPUT, OUTPUT):
                for v in g.objects(x, p):
                    g.add((s, p, v))
        table.append({"process": r["process"], "label": text(g, x, SKOS.prefLabel), "trim": r["trim"],
                      "change": r["change"], "survivor": r["survivor"], "survivor_label": text(g, s, SKOS.prefLabel),
                      "distinctive_items": "; ".join(distinctive(g, x)),
                      "lands_in": "skos:scopeNote, \"Steps and merged work ...\", the paragraph beginning \""
                                  + text(g, x, SKOS.prefLabel) + ":\""
                                  + (", and skos:definition" if r["change"] == "merge" else "")})
    for s, parts in by_survivor.items():
        g.add((s, SKOS.scopeNote, Literal(STEPS_HEAD + "\n" + "\n".join(parts), lang="en")))
    for r in read_csv("survivors.csv"):
        s = URIRef(r["process"])
        if r["field"] == "definition":
            g.remove((s, SKOS.definition, None))
            g.add((s, SKOS.definition, Literal(r["value"], lang="en")))
        elif r["field"] == "scopeNote":
            g.add((s, SKOS.scopeNote, Literal(r["value"], lang="en")))
        else:
            raise ValueError(f"survivors.csv: unknown field {r['field']!r}")
        by_survivor.setdefault(s, [])
    for s in by_survivor:
        g.add((s, SKOS.changeNote, Literal(CHANGE_NOTE, lang="en")))
    for r in rows:
        x = URIRef(r["process"])
        g.remove((x, None, None))
        g.remove((None, None, x))
    return g, table


def survivor_text(g: rdflib.Graph, s: URIRef) -> str:
    """Every literal the survivor carries, one space between words, so a line break does not hide a phrase."""
    return " ".join(" ".join(str(o).split()) for o in g.objects(s, None) if isinstance(o, Literal))


def fidelity_losses(before: rdflib.Graph, after: rdflib.Graph, rows: list[dict], table: list[dict]) -> list[str]:
    """The fidelity rule's check: for each removed process, every word-for-word piece it leaves behind (its label and
    definition, its kept scope-note sentences, in-scope line, inputs and output; a merged process's whole scope note
    and purpose), every item the fidelity table names for it, every source and APQC element it cites, and a merged
    process's flows as values, are on its survivor in the built core; and the removed process is gone."""
    fails = []
    items = {t["process"]: [i for i in t["distinctive_items"].split("; ") if i] for t in table}
    for r in rows:
        x, s, name = URIRef(r["process"]), URIRef(r["survivor"]), d.local_id(r["process"])
        have = survivor_text(after, s)
        flat = lambda v: " ".join(str(v).split())  # noqa: E731
        pieces = [f"{text(before, x, SKOS.prefLabel)}: {text(before, x, SKOS.definition)}"]
        scope = text(before, x, SKOS.scopeNote)
        if r["change"] == "merge":
            pieces += [scope, text(before, x, PURPOSE)]
        else:
            prose, inscope = scope_parts(scope)
            pieces += prose + [inscope]
        pieces += [str(v) for p in (INPUT, OUTPUT) for v in before.objects(x, p)]
        for piece in filter(None, map(flat, pieces)):
            if piece not in have:
                fails.append(f"{name}: its words are not on {d.local_id(r['survivor'])}: {piece[:80]!r}")
        if not items.get(r["process"]):
            fails.append(f"{name}: the fidelity table names no item for it")
        for item in items.get(r["process"], []):
            if flat(item).lower() not in have.lower():
                fails.append(f"{name}: the item {item!r} is not on {d.local_id(r['survivor'])}")
        for prop in (DCTERMS.source, DCTERMS.references):
            for src in before.objects(x, prop):
                if (s, prop, src) not in after:
                    fails.append(f"{name}: {src} is not cited by {d.local_id(r['survivor'])}")
        if r["change"] == "merge":
            for p in (INPUT, OUTPUT):
                for v in before.objects(x, p):
                    if (s, p, v) not in after:
                        fails.append(f"{name}: the flow {str(v)!r} is not on {d.local_id(r['survivor'])}")
        if (x, None, None) in after or (None, None, x) in after:
            fails.append(f"{name} is still in the core")
    return fails


def remap(map_rows: list[dict], rows: list[dict]) -> tuple[list[dict], set[str]]:
    """The migration map with each removed process excluded, its note naming its survivor, and the IDs this batch
    approves for check V3: each removed process's old code and each survivor's ID."""
    change = {r["process"]: r for r in rows}
    survivors = {r["survivor"] for r in rows} | {r["process"] for r in read_csv("survivors.csv")}
    out, approved = [], {d.local_id(s) for s in survivors}
    for m in map_rows:
        r = change.get(m["new_iri"])
        if r is None:
            out.append(m)
            continue
        verb = "lifted into the scope note of" if r["change"] == "lift" else "merged into"
        out.append({"baseline_iri": m["baseline_iri"], "new_iri": "", "status": "excluded",
                    "note": f"{m['note']}; {verb} {r['survivor']}, which carries its definition and work "
                            f"(trim {r['trim']}, {DECISION})"})
        approved.add(d.local_id(m["baseline_iri"]))
    if len(out) != len(map_rows) or sum(1 for m in map_rows if m["new_iri"] in change) != len(rows):
        raise ValueError("a removed process has no single row in the migration map")
    return out, approved


def build() -> tuple:
    """B28's core with this batch's lifts and merges applied, and the maps and lists to match."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = PREV.build()
    lifts = plan(g)
    before = rdflib.Graph()
    before += g
    g, table = apply(g, lifts)
    losses = fidelity_losses(before, g, lifts, table)
    if losses:
        raise ValueError("the fidelity rule fails:\n" + "\n".join(losses))
    rows, more = remap(rows, lifts)
    return g, rows, approved | more, term_rows, source_rows, fact_rows, removals, table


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
    ap.add_argument("--fidelity-out", type=Path, required=True, help="where to write the fidelity table (CSV)")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, table = build()
    g.serialize(a.out, format="turtle")
    for path, data, cols in ((a.map_out, rows, MAP_COLUMNS), (a.term_map_out, term_rows, MAP_COLUMNS),
                             (a.source_map_out, source_rows, MAP_COLUMNS), (a.fact_map_out, fact_rows, MAP_COLUMNS),
                             (a.fidelity_out, table, FIDELITY_COLUMNS)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=cols, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    # This batch removes no direct triple between processes, so the removals list and its header are B28's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
