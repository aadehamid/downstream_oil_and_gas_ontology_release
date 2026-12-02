"""Batch B44: the wholesale and marketing tidy-up (C8), applied on top of batch B28 by script (DSBP-DEC-0119).

The owner approved two cards on 2026-12-02: the additions card ("Add the 29 ready ones now") and the trims card
("Merges and lifts; moves one by one"). This batch builds the part of both that falls in wholesale and marketing:

* one addition, the ready row 29 of the balance sweep: managing the branded supply agreements under which distributors
  (jobbers) and dealers resell the company's motor fuel, a new process under DSBP-P-000550 Channel & Partner Management;
* merges T14 to T17: the same work split by a dimension (topic, calendar level, card-program step) or a duplicate,
  each merged into one surviving process. No process moves to another area or to the company layer.

The batch is declarative, so the integrator can re-chain it on another batch by changing one line (``PREVIOUS``):

* ``changes.csv`` (batch B3's columns, plus ``into``) lists each merge, relabel, move within Marketing and the addition;
* ``text-changes.csv`` lists each change to a statement of a surviving or new process, as an operation on its text;
* ``fidelity.csv`` lists, for each merged-away process, its distinctive content and where it now lives in the
  survivor. The build refuses a merge whose distinctive words the survivor does not hold (the fidelity rule of the
  sweep build brief, 2026-12-02).

A merged-away process leaves the core with every statement on it or pointing at it, and its migration-map row turns
excluded with a note naming its survivor by neutral ID and label. Its survivor takes its sources, APQC references,
key input flows, preferred and alternative labels (as alternative labels) and prior labels. Nothing else in the core
changes. The script refuses a merge into a process that is itself merged away, a text operation whose old text is not
found exactly once, and a new process ID outside the batch's reserved range (DSBP-P-000810 to 000819).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0119"
BATCH = "B44"
PREVIOUS = "B28-code-list-notations"  # the batch this one builds on; the integrator re-chains here
ID_RANGE = range(810, 820)  # DSBP-P-000810 to 000819, reserved for this batch (BUILD-BRIEFS.md, ID RANGES)
PROC = str(d.DSBP) + "process/"
SCHEME = URIRef("https://w3id.org/mpc/ontology/modules/core")
DSBP = d.DSBP
# What a survivor takes from each process merged into it, besides the text changes.
UNION = (DCTERMS.source, DCTERMS.references, DSBP.keyInputFlow, DSBP.priorPreferredLabel)
NEW_NOTE = f"Added by batch {BATCH} under {DECISION}."
REVISED_NOTE = f"Revised by batch {BATCH} under {DECISION}."


def _load(name: str, folder: str):
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PREV = _load("b44_previous_build_candidate", PREVIOUS)
MAP_COLUMNS = PREV.MAP_COLUMNS


def iri(pid: str) -> URIRef:
    return URIRef(PROC + pid)


def read_csv(name: str) -> list[dict]:
    with (HERE / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def unescape(text: str) -> str:
    """A text cell writes a line break as \\n."""
    return text.replace("\\n", "\n")


def changes() -> list[dict]:
    return read_csv("changes.csv")


def merges(rows: list[dict] | None = None) -> dict[str, str]:
    """{merged-away process: survivor}, by neutral ID. Refuses a survivor that is itself merged away."""
    out = {r["baseline_id"]: r["into"] for r in (rows or changes()) if r["change"] == "merge"}
    for gone, into in out.items():
        if gone == into:
            raise ValueError(f"{gone} merges into itself")
        if into in out:
            raise ValueError(f"{gone} merges into {into}, which is itself merged away")
    return out


def additions(rows: list[dict] | None = None) -> list[dict]:
    out = [r for r in (rows or changes()) if r["change"] == "add"]
    for r in out:
        m = re.fullmatch(r"DSBP-P-(\d{6})", r["baseline_id"])
        if not m or int(m.group(1)) not in ID_RANGE:
            raise ValueError(f"{r['baseline_id']}: a new process takes an ID in DSBP-P-000810 to 000819 only")
    return out


def _term(row: dict):
    value = unescape(row["new"])
    if row["kind"] == "iri":
        return URIRef(value)
    if row["kind"] == "integer":
        return Literal(int(value), datatype=XSD.integer)
    if row["kind"] == "plain":
        return Literal(value)
    return Literal(value, lang="en")


PREDICATES = {"prefLabel": SKOS.prefLabel, "altLabel": SKOS.altLabel, "definition": SKOS.definition,
              "scopeNote": SKOS.scopeNote, "example": SKOS.example, "source": DCTERMS.source,
              "references": DCTERMS.references, "primaryOutputFlow": DSBP.primaryOutputFlow,
              "primaryPurpose": DSBP.primaryPurpose, "keyInputFlow": DSBP.keyInputFlow,
              "priorPreferredLabel": DSBP.priorPreferredLabel, "businessDomain": DSBP.businessDomain,
              "conceptKind": DSBP.conceptKind, "responsibleDomain": DSBP.responsibleDomain,
              "operatingMode": DSBP.operatingMode, "planningLevel": DSBP.planningLevel,
              "editorialNote": SKOS.editorialNote}


def apply_text(g: rdflib.Graph, rows: list[dict]) -> None:
    """Each row changes one statement of one process: ``set`` replaces every value of the predicate, ``add`` adds one,
    ``remove`` takes away the one value equal to the old text, ``replace`` changes the old text, found exactly once in
    the one value (of several, the one that holds it), to the new, and ``append`` adds text to the end of the one value."""
    for r in rows:
        s, p = iri(r["process"]), PREDICATES[r["predicate"]]
        values = list(g.objects(s, p))
        if r["op"] == "set":
            g.remove((s, p, None))
            g.add((s, p, _term(r)))
        elif r["op"] == "add":
            g.add((s, p, _term(r)))
        elif r["op"] == "remove":
            gone = [o for o in values if str(o) == unescape(r["old"])]
            if len(gone) != 1:
                raise ValueError(f"{r['process']} {r['predicate']}: {r['old'][:60]!r} is found {len(gone)} times; "
                                 f"it must be found once")
            g.remove((s, p, gone[0]))
        elif r["op"] in ("replace", "append"):
            if r["op"] == "replace" and len(values) > 1:
                # A replacement on a predicate with several values edits the one value that holds the old text.
                values = [v for v in values if unescape(r["old"]) in str(v)] or values
            if len(values) != 1:
                raise ValueError(f"{r['process']} {r['predicate']}: {len(values)} values; a text edit needs one")
            text, old = str(values[0]), unescape(r["old"])
            if r["op"] == "replace":
                if text.count(old) != 1:
                    raise ValueError(f"{r['process']} {r['predicate']}: {old[:60]!r} is found {text.count(old)} "
                                     f"times; it must be found once")
                text = text.replace(old, unescape(r["new"]))
            else:
                text += unescape(r["new"])
            g.remove((s, p, values[0]))
            g.add((s, p, Literal(text, lang=values[0].language)))
        else:
            raise ValueError(f"unknown operation {r['op']!r}")


def fidelity_failures(g: rdflib.Graph, rows: list[dict], gone_to: dict[str, str]) -> list[str]:
    """The fidelity rule: each distinctive item of a merged-away process is in its survivor, in the field the table
    names, with the words the table gives (case and line breaks ignored); and every merged-away process has a row."""
    fails = []
    fields = {"prefLabel": SKOS.prefLabel, "altLabel": SKOS.altLabel, "definition": SKOS.definition,
              "scopeNote": SKOS.scopeNote, "example": SKOS.example, "keyInputFlow": DSBP.keyInputFlow,
              "priorPreferredLabel": DSBP.priorPreferredLabel, "primaryOutputFlow": DSBP.primaryOutputFlow}
    norm = lambda x: " ".join(str(x).lower().split())  # noqa: E731
    for r in rows:
        if gone_to.get(r["removed"]) != r["survivor"]:
            fails.append(f"fidelity: {r['removed']} is not merged into {r['survivor']}")
            continue
        held = " || ".join(norm(o) for o in g.objects(iri(r["survivor"]), fields[r["field"]]))
        if norm(r["words"]) not in held:
            fails.append(f"fidelity: {r['survivor']} {r['field']} lacks {r['words']!r} ({r['item']}, from {r['removed']})")
    for gone in sorted(set(gone_to) - {r["removed"] for r in rows}):
        fails.append(f"fidelity: {gone} has no row")
    return fails


def build() -> tuple:
    """B28's core with the batch's merges, text changes and addition, and the maps, approved list and removals list
    that go with them."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = PREV.build()
    table = changes()
    gone_to = merges(table)
    survivors = sorted(set(gone_to.values()))
    labels = {pid: str(g.value(iri(pid), SKOS.prefLabel)) for pid in set(gone_to) | set(survivors)}
    for pid in set(gone_to) | set(survivors):
        if (iri(pid), RDF.type, SKOS.Concept) not in g:
            raise ValueError(f"{pid} is not a process of the core")
    # The survivor takes the merged-away process's sources, references, inputs and labels.
    for gone, into in sorted(gone_to.items()):
        s, t = iri(gone), iri(into)
        for p in UNION:
            for o in g.objects(s, p):
                g.add((t, p, o))
        for o in list(g.objects(s, SKOS.prefLabel)) + list(g.objects(s, SKOS.altLabel)):
            g.add((t, SKOS.altLabel, o))
    # Relabels keep the old label as a prior preferred label (batch B3's rule); moves stay inside Marketing.
    for r in table:
        if r["change"] in ("relabel", "relabel-move"):
            s = iri(r["baseline_id"])
            old = g.value(s, SKOS.prefLabel)
            g.add((s, DSBP.priorPreferredLabel, old))
            g.remove((s, SKOS.prefLabel, None))
            g.add((s, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
            g.remove((s, SKOS.altLabel, Literal(r["new_label"], lang="en")))
        if r["change"] in ("move", "relabel-move"):
            s, parent = iri(r["baseline_id"]), iri(r["new_parent"])
            g.remove((s, SKOS.broader, None))
            g.add((s, SKOS.broader, parent))
            level = d.level(g, parent) + 1
            if level != int(r["expected_level"]):
                raise ValueError(f"{r['baseline_id']}: level {level}, expected {r['expected_level']}")
            g.remove((s, DSBP.taxonomyLevel, None))
            g.add((s, DSBP.taxonomyLevel, Literal(level, datatype=XSD.integer)))
    # The merged-away processes leave, with every statement on them or pointing at them.
    for gone in gone_to:
        s = iri(gone)
        g.remove((s, None, None))
        g.remove((None, None, s))
    # The addition.
    for r in additions(table):
        s = iri(r["baseline_id"])
        if (s, None, None) in g:
            raise ValueError(f"{r['baseline_id']} is already in the core")
        parent = iri(r["new_parent"])
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, SKOS.inScheme, SCHEME))
        g.add((s, SKOS.notation, Literal(r["baseline_id"])))
        g.add((s, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
        g.add((s, SKOS.definition, Literal(r["draft_definition"], lang="en")))
        g.add((s, SKOS.broader, parent))
        g.add((s, DSBP.taxonomyLevel, Literal(d.level(g, parent) + 1, datatype=XSD.integer)))
        g.add((s, SKOS.changeNote, Literal(NEW_NOTE, lang="en")))
    text_rows = read_csv("text-changes.csv")
    apply_text(g, text_rows)
    # A process whose text names a merged-away or renamed process by its old label is revised too: a cross-reference.
    listed = set(survivors) | {r["baseline_id"] for r in table}
    cross_refs = sorted({r["process"] for r in text_rows} - listed)
    for pid in survivors + cross_refs:
        g.add((iri(pid), SKOS.changeNote, Literal(REVISED_NOTE, lang="en")))
    for pid in survivors + [r["baseline_id"] for r in table if r["change"] in ("relabel", "move", "relabel-move")]:
        # A survivor's alternative labels never repeat its own preferred label.
        for lab in g.objects(iri(pid), SKOS.prefLabel):
            g.remove((iri(pid), SKOS.altLabel, lab))
    fails = fidelity_failures(g, read_csv("fidelity.csv"), gone_to)
    if fails:
        raise ValueError("; ".join(fails))
    # The migration map: a merged-away process is excluded, naming its survivor; a survivor is modified.
    by_new = {r["new_iri"]: r for r in rows if r.get("new_iri")}
    for gone, into in sorted(gone_to.items()):
        r = by_new[str(iri(gone))]
        new_label = str(g.value(iri(into), SKOS.prefLabel))
        r["status"], r["new_iri"] = "excluded", ""
        r["note"] = (f"{r['note']}; merged by batch {BATCH} into {into} ({new_label}), {DECISION}: the same work as its "
                     f"survivor, split by a dimension or duplicated; its distinctive content is in the survivor "
                     f"(batch {BATCH}'s fidelity.csv)")
    for into in survivors:
        r = by_new[str(iri(into))]
        taken = ", ".join(f"{gone} ({labels[gone]})" for gone, t in sorted(gone_to.items()) if t == into)
        r["status"] = "modified"
        r["note"] = f"{r['note']}; widened by batch {BATCH}, {DECISION}, to take in {taken}"
    for r in table:
        if r["change"] in ("relabel", "move", "relabel-move") and r["baseline_id"] not in survivors:
            row = by_new[str(iri(r["baseline_id"]))]
            row["status"] = "modified" if row["status"] == "modified" else "relabeled"
            row["note"] = f"{row['note']}; {r['change']} by batch {BATCH}, {DECISION}"
    approved = set(approved)
    old_id = {r["new_iri"]: r["baseline_iri"] for r in rows if r.get("new_iri")}
    for r in rows:
        if r["status"] == "excluded" and "merged by batch " + BATCH in r["note"]:
            approved.add(d.local_id(r["baseline_iri"]))
    for pid in survivors + cross_refs + [r["baseline_id"] for r in table if r["change"] != "merge"]:
        approved.add(pid)
        if str(iri(pid)) in old_id:
            approved.add(d.local_id(old_id[str(iri(pid))]))
    return g, rows, approved, term_rows, source_rows, fact_rows, removals, gone_to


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
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
