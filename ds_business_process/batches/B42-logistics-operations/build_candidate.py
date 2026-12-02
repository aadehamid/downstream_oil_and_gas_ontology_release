"""Batch B42: the logistics operations additions of the balance sweep, with trims T12, T13 and T27, applied on top of
the previous core batch by script (DSBP-DEC-0117).

The owner approved the sweep's ready additions on the card of 2026-12-02 02:19 UTC ("Add the 29 ready ones now"),
its merges and lifts on the card of 02:20 UTC ("Merges and lifts; moves one by one"), and one move on card HC-8 of
02:21 UTC ("Move it under truck transport"). This batch applies, delegated under DSBP-DEC-0040:

* `expected-changes.csv` (batch B3's columns): 7 new processes (rail transport with its fleet and its loading, truck
  transport, marine dock transfers, storage tanks and the loading rack), the move of Manage Fleet (Own/Third Party)
  under Truck Transportation Services, the merge of the three inventory-policy processes into one (T12) and the
  rename of Manage Inventory Re-brands to Re-designate Inventory (T13).
* `new-texts.csv`: each new process's scope note and the sources it cites.
* `edits.csv`: the text changes on existing processes that the merge, the rename, the move and the stand-in's
  decisions Q-OM-1 and Q-OM-2 (decision pack 7) need, one literal or one value per row.
* `sources.csv`: the 14 new source records (13 eCFR sections and API's mechanical-integrity booklet). A source key
  this file does not hold names a record an earlier batch put in the core; it is cited as it stands.

New process IDs come only from the range the integrator reserved for this batch, DSBP-P-000795 to DSBP-P-000809, in
the file's order. A merge is refused when the process merged away has children or is the object of any statement;
its map row turns excluded, with a note naming the process it was merged into. `fidelity.csv` lists each removed or
moved process's downstream-specific content and the words that carry it in the process that stays; the batch test
checks every row (the owner's fidelity rule of 2026-12-02 02:21 UTC).

The chain is declarative: the batch's changes are its CSV files, and PREVIOUS names the batch whose build() this one
extends, so building on another batch is a one-line change. It writes the working core, the migration map, the
approved list, the term map, the source map, the fact map and the removals list, and its test fails when a written
file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0117"
BATCH = "B42"
PREVIOUS = "B28-code-list-notations"  # the batch this one builds on; the integrator re-chains in merge order
ID_RANGE = range(795, 810)  # DSBP-P-000795 to DSBP-P-000809, reserved for this batch (integrator, 2026-12-02 02:27 UTC)
# The changes to existing processes the owner's cards approve; any other is refused. The move is card HC-8's; the
# merges and renames are trims T12 and T13, approved on the card of 2026-12-02 02:20 UTC.
APPROVED = {"move": {"DSBP-P-000397"}, "merge": {"DSBP-P-000115", "DSBP-P-000116"},
            "rename": {"DSBP-P-000110", "DSBP-P-000121"}}
ADDED = f"Added by batch {BATCH} under {DECISION}."
REVISED = f"Revised by batch {BATCH} under {DECISION}."
IRI_VALUED = {"dcterms:source", "dcterms:references"}
PREDICATES = {"skos:definition": SKOS.definition, "skos:scopeNote": SKOS.scopeNote,
              "skos:editorialNote": SKOS.editorialNote, "skos:altLabel": SKOS.altLabel,
              "skos:example": SKOS.example, "dsbp:keyInputFlow": d.DSBP.keyInputFlow,
              "dsbp:primaryOutputFlow": d.DSBP.primaryOutputFlow, "dsbp:primaryPurpose": d.DSBP.primaryPurpose,
              "dcterms:source": DCTERMS.source, "dcterms:references": DCTERMS.references}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PREV = _load("b42_previous_build_candidate", PREVIOUS)
B5 = _load("b42_b5_build_candidate", "B5-definitions")
B7 = _load("b42_b7_build_candidate", "B7-sources")
MAP_COLUMNS = PREV.MAP_COLUMNS


def read(name: str, folder: Path = HERE) -> list[dict]:
    with (folder / name).open(encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def keys(text: str) -> list[str]:
    return [k.strip() for k in text.split(";") if k.strip()]


def earlier_sources() -> dict[str, str]:
    """Every other batch's source keys and their web addresses. A key two batches give different addresses is left
    out, so citing it fails."""
    out: dict[str, str] = {}
    clash: set[str] = set()
    for f in sorted(HERE.parent.glob("B*/sources.csv")):
        if f.parent == HERE:
            continue
        for r in read("sources.csv", f.parent):
            if r["key"] in out and out[r["key"]] != r["url"]:
                clash.add(r["key"])
            out.setdefault(r["key"], r["url"])
    return {k: v for k, v in out.items() if k not in clash}


class Batch:
    """The batch's inputs, read and checked against each other."""

    def __init__(self, folder: Path = HERE):
        self.expected = read("expected-changes.csv", folder)
        self.texts = {r["key"]: r for r in read("new-texts.csv", folder)}
        self.edits = read("edits.csv", folder)
        self.sources = B5.read_sources(folder / "sources.csv")
        self.earlier = earlier_sources()
        shared = sorted(set(self.sources) & set(self.earlier))
        if shared:
            raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is also an earlier batch's key")
        news = [r for r in self.expected if r["change"] == "new"]
        if len(news) > len(ID_RANGE):
            raise ValueError(f"{len(news)} new processes, but the reserved range holds {len(ID_RANGE)}")
        if sorted(self.texts) != sorted(r["key"] for r in news):
            raise ValueError("new-texts.csv must hold exactly one row for each new process")
        known = {"new", "move", "rename", "merge"}
        for r in self.expected:
            if r["change"] not in known:
                raise ValueError(f"{r['key'] or r['baseline_id']}: change {r['change']!r} is not one of {sorted(known)}")
            if r["change"] != "new" and r["baseline_id"] not in APPROVED[r["change"]]:
                raise ValueError(f"{r['baseline_id']}: a {r['change']} no card approves")
            if r["decision"] != DECISION:
                raise ValueError(f"{r['key'] or r['baseline_id']}: decision {r['decision']!r} is not {DECISION}")
        self.ids = {r["key"]: f"DSBP-P-{n:06d}" for r, n in zip(news, ID_RANGE)}


def node(ident: str) -> URIRef:
    return URIRef(d.NEW_PROC + ident)


def cite(g: rdflib.Graph, s: URIRef, key_or_url: str, b: Batch) -> str:
    """Cites a source on s: a new record by its key, or an earlier batch's record by its key or address, as it
    stands. Returns the record's IRI."""
    by_url = {r["url"]: r for r in b.sources.values()}
    if key_or_url in b.sources:
        return B5.cite(g, s, b.sources[key_or_url])
    if key_or_url in by_url:
        return B5.cite(g, s, by_url[key_or_url])
    url = b.earlier.get(key_or_url, key_or_url)
    if not url.startswith("http"):
        raise ValueError(f"{key_or_url!r} is neither a key of a batch's sources.csv nor a web address")
    return B7.cite_existing(g, s, url)


def check_label(g: rdflib.Graph, ident: str, label: str) -> URIRef:
    s = node(ident)
    if s not in d.processes(g):
        raise ValueError(f"{ident} is not a process of the core")
    if str(g.value(s, SKOS.prefLabel)) != label:
        raise ValueError(f"{ident} is {g.value(s, SKOS.prefLabel)!r} in the core, not {label!r}")
    return s


def resolve(ref: str, b: Batch) -> URIRef:
    return node(b.ids.get(ref, ref))


def merge(g: rdflib.Graph, rows: list[dict], r: dict, b: Batch) -> str:
    """Takes the merged process out of the core; returns its old local ID for the approved list."""
    s, survivor = node(r["baseline_id"]), resolve(r["new_parent"], b)
    for x in (s, survivor):
        if x not in d.processes(g):
            raise ValueError(f"{d.local_id(str(x))} is not a process of the core")
    if list(g.subjects(SKOS.broader, s)):
        raise ValueError(f"{r['baseline_id']} has children, so it cannot be merged away")
    incoming = [(x, p) for x, p in g.subject_predicates(s) if x != s]
    if incoming:
        raise ValueError(f"{r['baseline_id']} is the object of {len(incoming)} statements, so it cannot be merged away")
    label = g.value(survivor, SKOS.prefLabel)
    g.remove((s, None, None))
    row = next(x for x in rows if x["new_iri"] == str(s))
    row.update(new_iri="", status="excluded",
               note=f"{DECISION}: merged into {d.local_id(str(survivor))} ({label}), whose scope note names this "
                    f"process's material class as one value of its material-class dimension")
    return d.local_id(row["baseline_iri"])


def add_new(g: rdflib.Graph, r: dict, b: Batch) -> URIRef:
    s = node(b.ids[r["key"]])
    if (s, None, None) in g or (None, None, s) in g:
        raise ValueError(f"{d.local_id(str(s))} is already in the core")
    t = b.texts[r["key"]]
    g.add((s, RDF.type, SKOS.Concept))
    g.add((s, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
    g.add((s, SKOS.definition, Literal(r["draft_definition"], lang="en")))
    g.add((s, SKOS.scopeNote, Literal(t["scope_note"], lang="en")))
    g.add((s, SKOS.notation, Literal(d.local_id(str(s)))))
    g.add((s, SKOS.changeNote, Literal(ADDED, lang="en")))
    g.add((s, d.DSBP.taxonomyLevel, Literal(int(r["expected_level"]))))  # recomputed from the parents below
    return s


def apply_edit(g: rdflib.Graph, e: dict, b: Batch) -> set[str]:
    """One row of edits.csv. old "*" replaces the predicate's one value; an empty old adds new; an empty new removes
    the value equal to old; otherwise old is a passage of exactly one value, replaced there. Returns the source
    records it cites."""
    s = check_label(g, e["id"], e["label"])
    p = PREDICATES[e["predicate"]]
    if e["predicate"] in IRI_VALUED:
        if e["old"] or not e["new"]:
            raise ValueError(f"{e['id']} {e['predicate']}: an IRI value can only be added")
        if p == DCTERMS.source:
            return {cite(g, s, e["new"], b)}
        iri = URIRef(e["new"])
        if (iri, None, None) not in g:
            raise ValueError(f"{e['new']} is not a record of the core")
        g.add((s, p, iri))
        return set()
    values = [o for o in g.objects(s, p)]
    if e["old"] == "*":
        if len(values) != 1:
            raise ValueError(f"{e['id']} {e['predicate']}: {len(values)} values, so '*' names none")
        g.remove((s, p, values[0]))
        g.add((s, p, Literal(e["new"], lang=values[0].language)))
    elif e["old"] == "":
        if Literal(e["new"], lang="en") in values:
            raise ValueError(f"{e['id']} {e['predicate']}: already holds {e['new']!r}")
        g.add((s, p, Literal(e["new"], lang="en")))
    elif e["new"] == "":
        hits = [o for o in values if str(o) == e["old"]]
        if len(hits) != 1:
            raise ValueError(f"{e['id']} {e['predicate']}: {len(hits)} values equal {e['old']!r}")
        g.remove((s, p, hits[0]))
    else:
        hits = [o for o in values if e["old"] in str(o)]
        if len(hits) != 1:
            raise ValueError(f"{e['id']} {e['predicate']}: {len(hits)} values hold {e['old']!r}")
        if str(hits[0]).count(e["old"]) != 1:
            raise ValueError(f"{e['id']} {e['predicate']}: {e['old']!r} occurs {str(hits[0]).count(e['old'])} times "
                             f"in its value; a passage must name one place")
        g.remove((s, p, hits[0]))
        g.add((s, p, Literal(str(hits[0]).replace(e["old"], e["new"]), lang=hits[0].language)))
    return set()


def relevel(g: rdflib.Graph) -> None:
    """Levels follow the parents: recomputed from the roots down, as batch B3 does."""
    procs = d.processes(g)
    todo = [(s, 0) for s in procs if g.value(s, SKOS.broader) is None]
    while todo:
        s, lv = todo.pop()
        g.set((s, d.DSBP.taxonomyLevel, Literal(lv)))
        todo += [(c, lv + 1) for c in g.subjects(SKOS.broader, s) if c in procs]


def descendants(g: rdflib.Graph, s: URIRef) -> set[URIRef]:
    out, todo = set(), [s]
    while todo:
        for c in g.subjects(SKOS.broader, todo.pop()):
            out.add(c)
            todo.append(c)
    return out


def apply(g: rdflib.Graph, rows: list[dict], b: Batch) -> tuple[set[str], list[dict]]:
    """Applies the batch to g and rows in place. Returns the approved IDs and source records (check V3) and the
    table of what changed, one row per process."""
    approved: set[str] = set()
    table: list[dict] = []
    changed: set[URIRef] = set()
    levels_before = {s: d.level(g, s) for s in d.processes(g)}
    # New processes first, so that the move, the edits and the parents can name them.
    for r in b.expected:
        if r["change"] == "new":
            s = add_new(g, r, b)
            approved.add(d.local_id(str(s)))
            table.append({"id": d.local_id(str(s)), "change": "new", "label": r["new_label"]})
    for r in b.expected:
        if r["change"] == "new":
            s = node(b.ids[r["key"]])
            parent = resolve(r["new_parent"], b)
            if parent not in d.processes(g):
                raise ValueError(f"{r['key']}: parent {r['new_parent']} is not a process of the core")
            g.add((s, SKOS.broader, parent))
            for scheme in g.objects(parent, SKOS.inScheme):
                g.add((s, SKOS.inScheme, scheme))
            for key in keys(b.texts[r["key"]]["sources"]):
                approved.add(cite(g, s, key, b))
    by_new = {r["new_iri"]: r for r in rows if r["new_iri"]}
    for r in b.expected:
        if r["change"] == "move":
            s = node(r["baseline_id"])
            if s not in d.processes(g):
                raise ValueError(f"{r['baseline_id']} is not a process of the core")
            parent = g.value(s, SKOS.broader)
            g.set((s, SKOS.broader, resolve(r["new_parent"], b)))
            changed.add(s)
            # The map row says where it moved from and to, as batch B9's moves do (DSBP-DEC-0077).
            row = by_new[str(s)]
            row["note"] += (f"; moved from {d.local_id(str(parent))} to {d.local_id(str(resolve(r['new_parent'], b)))} "
                            f"({DECISION})")
            table.append({"id": r["baseline_id"], "change": "move", "label": str(g.value(s, SKOS.prefLabel))})
        elif r["change"] == "rename":
            s = node(r["baseline_id"])
            if s not in d.processes(g):
                raise ValueError(f"{r['baseline_id']} is not a process of the core")
            g.add((s, d.DSBP.priorPreferredLabel, g.value(s, SKOS.prefLabel)))
            g.set((s, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
            changed.add(s)
            row = by_new[str(s)]
            if row["status"] == "retained":
                row["status"] = "relabeled"
            table.append({"id": r["baseline_id"], "change": "rename", "label": r["new_label"]})
    for e in b.edits:
        approved |= apply_edit(g, e, b)
        changed.add(node(e["id"]))
    for r in b.expected:
        if r["change"] == "merge":
            label = str(g.value(node(r["baseline_id"]), SKOS.prefLabel))
            approved.add(merge(g, rows, r, b))
            table.append({"id": r["baseline_id"], "change": "merge", "label": label})
    relevel(g)
    for r in b.expected:
        if r["change"] == "merge":
            continue
        s = node(b.ids[r["key"]]) if r["change"] == "new" else node(r["baseline_id"])
        if d.level(g, s) != int(r["expected_level"]):
            raise ValueError(f"{d.local_id(str(s))} is at level {d.level(g, s)}, not {r['expected_level']}")
    # A moved process and any process whose level changed with it is modified in the map, as batch B3 marks moves.
    for s in d.processes(g):
        if s in levels_before and levels_before[s] != d.level(g, s):
            changed.add(s)
    for r in b.expected:
        if r["change"] == "move":
            for s in {node(r["baseline_id"])} | descendants(g, node(r["baseline_id"])):
                row = by_new[str(s)]
                if row["status"] in ("retained", "relabeled"):
                    row["status"] = "modified"
    for s in sorted(changed, key=str):
        if (s, SKOS.changeNote, Literal(REVISED, lang="en")) not in g:
            g.add((s, SKOS.changeNote, Literal(REVISED, lang="en")))
        approved.add(d.local_id(str(s)))
    return approved, table


def build(folder: Path = HERE) -> tuple:
    """The previous batch's core with this batch applied, its maps with the merged processes excluded and the moved
    and renamed ones marked, and its approved list extended with what this batch changes."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = PREV.build()
    b = Batch(folder)
    mine, table = apply(g, rows, b)
    return g, rows, approved | mine, term_rows, source_rows, fact_rows, removals, table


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
    # This batch removes no direct triple between processes, so the removals list and its header are the previous
    # batch's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
