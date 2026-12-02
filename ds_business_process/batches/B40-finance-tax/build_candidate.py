"""Batch B40: the finance and tax additions from the balance sweep (batch C5), applied on top of batch B43 by script,
never by hand (DSBP-DEC-0115). It was built on batch B28 and chained on B43, the last core batch before it in merge
order, when it was integrated on 2026-12-02.

The owner chose "Add the 29 ready ones now" on the additions card of 2026-12-02. Six of the 29 are Finance's: rows 4
to 8 and 10 of the balance sweep's combined table (`wave1/balance/COMBINED.md`, section 2). Row 9, Plan Capital
Spending, is "near" and waits. The stand-in's decision pack 7 sets the label of the new tax process (X-1: "Manage
Enterprise Taxes", since DSBP-P-000329 is "Manage Taxes"), places File Energy Statistics Reports under Finance with a
clause added to Finance's definition (Part 9, E-Q1, a recommendation the build follows on the owner's additions answer),
and rewords three texts that name "EHS & Government Reporting", which no process is called (Part 9). The enabling sweep's
H-6 (option A) links the six transaction-tax processes to the new tax process, and its H-9 rewrites Operational
Accounting's definition (T28 on the trims card).

The batch is three declarative lists, so that the integrator can re-chain it on another batch by changing one line,
the `_load` of the batch below it:

* `expected-changes.csv`, in batch B3's columns plus `scope_note` and `sources`: each `new` row adds a process under
  `new_parent` (a neutral ID, or the key of a row above it). Its neutral ID comes from the range the integrator
  reserved for this batch, DSBP-P-000770 to DSBP-P-000779, in the file's order, so that core batches built in parallel
  never mint the same ID (BUILD-BRIEFS, "ID RANGES", 2026-12-02).
* `wording.csv`: a change to an existing process's definition or scope note. `substitute` replaces text that occurs
  exactly once in exactly one of the field's literals; `replace` sets the field; `append` adds a scope note.
* `links.csv`: a `skos:related` link between a new process and an existing one, written both ways, since SKOS makes
  the relation symmetric.

A row's `sources` are keys of this batch's `sources.csv` (a source new to the core) or of an earlier batch's
`sources.csv` whose web address the core already holds with an access date (its work was read); the core's record of an
existing source is never changed. Every new process gets a change note "Added by batch B40 ..." and every changed one
"Revised by batch B40 ...". The script refuses an unknown parent, a level the parent does not give, a label another
concept has, a label that does not match, text that is not found exactly once, a definition with no source, and a
source key it cannot resolve.

The migration, term, source and fact maps and the removals list are B43's: no baseline process changes its ID or
status, and new processes have no baseline row. It writes the working core, the maps, the approved list and the removals
list, and its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0115"
EXPECTED = HERE / "expected-changes.csv"
WORDING = HERE / "wording.csv"
LINKS = HERE / "links.csv"
SOURCES = HERE / "sources.csv"
ID = re.compile(r"DSBP-P-(\d{6})")
FIELDS = {"definition": SKOS.definition, "scopeNote": SKOS.scopeNote}
MODES = {"substitute", "replace", "append"}
ADDED = f"Added by batch B40 under {DECISION}."
REVISED = f"Revised by batch B40 under {DECISION}."


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# The batch below this one. Re-chaining the batch on another changes this line only.
BELOW = _load("b43_build_candidate", "B43-procurement-lubricants")
B5 = _load("b5_build_candidate", "B5-definitions")
MAP_COLUMNS = BELOW.MAP_COLUMNS


def keys(text: str) -> list[str]:
    return [k.strip() for k in text.split(";") if k.strip()]


def _rows(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def read_expected(path: Path = EXPECTED) -> list[dict]:
    """The additions, refused when a row is not a `new` row with a label, a parent, a level, a definition, a scope note,
    a decision, evidence and a source, or when two rows share a key."""
    rows = _rows(path)
    seen = set()
    for r in rows:
        k = r["key"]
        if r["change"] != "new" or r["baseline_id"]:
            raise ValueError(f"{k}: this batch only adds processes; change {r['change']!r} is not one")
        for col in ("key", "new_label", "new_parent", "expected_level", "decision", "evidence", "draft_definition",
                    "scope_note"):
            if not r[col].strip():
                raise ValueError(f"{k}: column {col} is empty")
        if not keys(r["sources"]):
            raise ValueError(f"{k}: a new process needs at least one source")
        if k in seen:
            raise ValueError(f"{k}: two rows share the key")
        seen.add(k)
    return rows


def read_wording(path: Path = WORDING) -> list[dict]:
    """The wording changes, refused when a row has an unknown field or mode, a substitution with no text to find, or a
    changed definition with no source."""
    rows = _rows(path)
    for r in rows:
        if r["field"] not in FIELDS or r["mode"] not in MODES:
            raise ValueError(f"{r['id']}: unknown field {r['field']!r} or mode {r['mode']!r}")
        if (r["mode"] in ("substitute", "replace")) != bool(r["old"]):
            raise ValueError(f"{r['id']}: a substitution or a replacement names the text it replaces, and only they do")
        if r["mode"] == "append" and r["field"] != "scopeNote":
            raise ValueError(f"{r['id']}: only a scope note is appended")
        if not r["new"].strip() or not r["reason"].strip():
            raise ValueError(f"{r['id']}: a row needs its new text and its reason")
    return rows


def read_links(path: Path = LINKS) -> list[dict]:
    rows = _rows(path)
    seen = set()
    for r in rows:
        if r["predicate"] != "skos:related" or not r["reason"].strip():
            raise ValueError(f"{r['subject']} {r['object']}: only skos:related, with a reason, is linked here")
        pair = frozenset((r["subject"], r["object"]))
        if pair in seen:
            raise ValueError(f"{r['subject']} {r['object']}: the link is listed twice")
        seen.add(pair)
    return rows


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's new sources, refused as B5 refuses its own, and when a key is also an earlier batch's."""
    own = B5.read_sources(path)
    shared = sorted(set(own) & set(earlier_sources()))
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is also an earlier batch's")
    return own


def earlier_sources() -> dict[str, dict]:
    """Every earlier batch's sources, by key."""
    out = {}
    for path in sorted(HERE.parent.glob("B*/sources.csv")):
        if path.parent == HERE:
            continue
        for r in _rows(path):
            if "url" in r and r.get("key"):
                out.setdefault(r["key"], r)
    return out


def cite(g: rdflib.Graph, s: URIRef, key: str, own: dict[str, dict], earlier: dict[str, dict],
         before: set) -> str | None:
    """Cites the source a key names on s. A new source gets its record and is returned for the approved list; it is
    refused when the core below already holds its address. An existing one is cited as the core has it, and only if the
    core holds it with an access date."""
    if key in own:
        if URIRef(own[key]["url"]) in before:
            raise ValueError(f"{key}: {own[key]['url']} is already in the core below this batch; cite its earlier key")
        return B5.cite(g, s, own[key])
    if key in earlier:
        iri = URIRef(earlier[key]["url"])
        if iri not in before:
            raise ValueError(f"{key}: {iri} is not a source of the core below this batch")
        if g.value(iri, d.DSBP.accessDate) is None:
            raise ValueError(f"{key}: {iri} has no access date in the core, so its work was not read (check V6)")
        g.add((s, DCTERMS.source, iri))
        return None
    raise ValueError(f"{d.local_id(str(s))}: {key!r} is neither a key of this batch's sources.csv nor of an earlier "
                     f"batch's")


RANGE = range(770, 780)  # DSBP-P-000770 to DSBP-P-000779, reserved for this batch by the integrator


def minted(g: rdflib.Graph, count: int) -> list[str]:
    """The first `count` IDs of the reserved range; refused when the range is too small or an ID is already used."""
    if count > len(RANGE):
        raise ValueError(f"{count} additions do not fit the reserved range of {len(RANGE)} IDs")
    out = [f"DSBP-P-{n:06d}" for n in RANGE[:count]]
    used = {d.local_id(str(s)) for s in g.subjects()} | {str(o) for o in g.objects(None, SKOS.notation)}
    taken = sorted(set(out) & used)
    if taken:
        raise ValueError(f"{', '.join(taken)}: already used in the core below this batch")
    return out


def concept(g: rdflib.Graph, ref: str, new_nodes: dict[str, URIRef]) -> URIRef:
    if ref in new_nodes:
        return new_nodes[ref]
    if not ID.fullmatch(ref):
        raise ValueError(f"{ref!r} is neither a neutral ID nor the key of a row above")
    s = URIRef(d.NEW_PROC + ref)
    if s not in d.processes(g):
        raise ValueError(f"{ref} is not a process of the core below this batch")
    return s


def add(g: rdflib.Graph, expected: list[dict], own: dict[str, dict], earlier: dict[str, dict],
        before: set) -> tuple[list, set, dict]:
    """Adds the new processes; returns the table (key, neutral ID, label, parent, level), what V3 must approve, and
    the new processes by key."""
    labels = {str(o) for o in g.objects(None, SKOS.prefLabel)}
    fresh = iter(minted(g, len(expected)))
    new_nodes: dict[str, URIRef] = {}
    table, approved = [], set()
    for r in expected:
        parent = concept(g, r["new_parent"], new_nodes)
        level = d.level(g, parent) + 1
        if level != int(r["expected_level"]):
            raise ValueError(f"{r['key']}: under {d.local_id(str(parent))} it is at level {level}, "
                             f"not {r['expected_level']}")
        if r["new_label"] in labels:
            raise ValueError(f"{r['key']}: the label {r['new_label']!r} is already a concept's")
        labels.add(r["new_label"])
        nid = next(fresh)
        s = URIRef(d.NEW_PROC + nid)
        new_nodes[r["key"]] = s
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
        g.add((s, SKOS.definition, Literal(r["draft_definition"], lang="en")))
        g.add((s, SKOS.scopeNote, Literal(r["scope_note"], lang="en")))
        g.add((s, SKOS.broader, parent))
        g.add((s, d.DSBP.taxonomyLevel, Literal(level)))
        g.add((s, SKOS.notation, Literal(nid)))
        for scheme in g.objects(parent, SKOS.inScheme):
            g.add((s, SKOS.inScheme, scheme))
        g.add((s, SKOS.changeNote, Literal(ADDED, lang="en")))
        for key in keys(r["sources"]):
            if (iri := cite(g, s, key, own, earlier, before)) is not None:
                approved.add(iri)
        approved.add(nid)
        table.append({"key": r["key"], "id": nid, "label": r["new_label"], "parent": d.local_id(str(parent)),
                      "level": level})
    return table, approved, new_nodes


def reword(g: rdflib.Graph, wording: list[dict], own: dict[str, dict], earlier: dict[str, dict],
           before: set) -> set:
    """Applies the wording changes; returns what V3 must approve."""
    approved = set()
    for r in wording:
        s = concept(g, r["id"], {})
        if str(g.value(s, SKOS.prefLabel)) != r["label"]:
            raise ValueError(f"{r['id']} is {g.value(s, SKOS.prefLabel)!r} in the core, not {r['label']!r}")
        p = FIELDS[r["field"]]
        if r["mode"] == "substitute":
            hits = [o for o in g.objects(s, p) if str(o).count(r["old"])]
            if len(hits) != 1 or str(hits[0]).count(r["old"]) != 1:
                raise ValueError(f"{r['id']}: the text to replace is not in exactly one place of its {r['field']}")
            g.remove((s, p, hits[0]))
            g.add((s, p, Literal(str(hits[0]).replace(r["old"], r["new"]), lang=hits[0].language)))
        elif r["mode"] == "replace":
            if [str(o) for o in g.objects(s, p)] != [r["old"]]:
                raise ValueError(f"{r['id']}: its {r['field']} is not the one text the row replaces")
            g.remove((s, p, None))
            g.add((s, p, Literal(r["new"], lang="en")))
        else:
            g.add((s, p, Literal(r["new"], lang="en")))
        if r["field"] == "definition" and not list(g.objects(s, DCTERMS.source)) and not keys(r["sources"]):
            raise ValueError(f"{r['id']}: a changed definition needs a public source (check V6)")
        for key in keys(r["sources"]):
            if (iri := cite(g, s, key, own, earlier, before)) is not None:
                approved.add(iri)
        if (s, SKOS.changeNote, Literal(REVISED, lang="en")) not in g:
            g.add((s, SKOS.changeNote, Literal(REVISED, lang="en")))
        approved.add(r["id"])
    return approved


def link(g: rdflib.Graph, links: list[dict], new_nodes: dict[str, URIRef]) -> set:
    """Adds each skos:related link both ways; returns what V3 must approve (both ends)."""
    approved = set()
    for r in links:
        a, b = concept(g, r["subject"], new_nodes), concept(g, r["object"], new_nodes)
        if a == b:
            raise ValueError(f"{r['subject']}: a process is not related to itself")
        if (a, SKOS.related, b) in g or (b, SKOS.related, a) in g:
            raise ValueError(f"{r['subject']} {r['object']}: the core already links them")
        g.add((a, SKOS.related, b))
        g.add((b, SKOS.related, a))
        approved |= {d.local_id(str(a)), d.local_id(str(b))}
    return approved


def apply(g: rdflib.Graph, expected: list[dict], wording: list[dict], links: list[dict],
          own: dict[str, dict]) -> tuple[list, set]:
    earlier = earlier_sources()
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    table, approved, new_nodes = add(g, expected, own, earlier, before)
    approved |= reword(g, wording, own, earlier, before)
    approved |= link(g, links, new_nodes)
    return table, approved


def build() -> tuple:
    """The core below this batch with its additions, wording changes and links; the maps and the removals list are
    unchanged, and the approved list gains this batch's processes and sources."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = BELOW.build()
    table, mine = apply(g, read_expected(), read_wording(), read_links(), read_sources())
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
    # The removals are check V7's. This batch removes none, so the list and its header are B43's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
