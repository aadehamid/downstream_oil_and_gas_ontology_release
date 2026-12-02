"""Batch B37: 7 new operations, legal and maintenance processes, applied on top of batch B36 by script (DSBP-DEC-0112).

The owner approved the research thread's new core processes on a decision card of 2026-12-02 and chose to add them in
two batches; batch B36 added the first, C1, the 17 EHS processes. This one, C2, adds the 6 others and "Manage
equipment reliability and maintenance", which the owner approved on the same card's follow-up: 2 processes at level 2
under Refining, 2 at level 3 and 1 at level 4 under Pipeline Transportation Services, 1 at level 2 under Legal &
External Affairs and 1 at level 3 under Refinery Asset Reliability and Turnaround Coordination. The files:

* `expected-changes.csv`: one row per new process in batch B3's columns, with the working key (`C2-UNITS`), the label,
  the parent (a neutral ID or another row's key), the level, the evidence IDs and the definition;
* `evidence.csv`: one row per evidence ID, with the passage quoted from the opened page and its source's key (ISO
  14224 is cited by link and title only, with no passage); a row's key is a new process's working key, or an existing
  process whose definition this batch widens;
* `sources.csv`: the sources new to the core, in the batches' columns;
* `scope-notes.csv`: the scope note of each new process, and for an existing process a sentence it gains (`append`),
  a scope note this batch rewrites (`replace`, with the old note in `replaces`) or one it takes out (`remove`);
* `definitions.csv`: the two existing definitions the stand-in widened (decision pack 5, C2-S-6 and C2-S-8), with the
  old definition, the new one and the evidence rows behind the new words;
* `amendments.csv`: a dated sentence added to an existing text of 1.2 (a scope note, an editorial note or
  `dsbp:primaryPurpose`), with the old text and the new one, which keeps the old text whole and adds to its end.

The script gives the new processes the next free neutral IDs, in the file's order, after the highest ID the core and
the migration map hold, and refuses any ID outside the reserved range DSBP-P-000733 to DSBP-P-000739. Each new process
is a skos:Concept in its parent's scheme, with its label, definition, scope note, notation (its neutral ID),
dsbp:taxonomyLevel, one skos:broader link to its parent, a change note naming this batch's decision, and a
dcterms:source for each source its rows of `evidence.csv` name. A widened definition cites the sources of the rows
`definitions.csv` names. A source new to the core gets its record as batch B5's script writes one; a source already in
the core is cited as it is.

It refuses what B36's script refuses, and also: an ID outside the reserved range; a definition or scope-note row for
an existing process whose label, or whose old text, is not the core's; a widened definition with no evidence; and an
amendment that does not keep the old text whole at its start.

The migration, term, source and fact maps and the removals list are B36's, which are B28's: a new process has no
baseline concept, so no map row. The approved list gains the 7 new IDs, the existing processes this batch changes and
the new source records. Its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0112"
EXPECTED = HERE / "expected-changes.csv"
EVIDENCE = HERE / "evidence.csv"
SOURCES = HERE / "sources.csv"
SCOPE_NOTES = HERE / "scope-notes.csv"
DEFINITIONS = HERE / "definitions.csv"
AMENDMENTS = HERE / "amendments.csv"
# The neutral IDs reserved for this batch.
RESERVED = range(733, 740)
# The sources the research cites that the core already holds, by the research's key (and the California Energy
# Commission's guidelines, by the register's key): their records stay as they are.
EXISTING = {
    "eia-refining-process": "https://www.eia.gov/energyexplained/oil-and-petroleum-products/"
                            "refining-crude-oil-the-refining-process.php",
    "ecfr-40-98-250": "https://www.ecfr.gov/current/title-40/section-98.250",
    "ecfr-40-60-100a": "https://www.ecfr.gov/current/title-40/section-60.100a",
    "pbf-10k-fy2025": "https://www.sec.gov/Archives/edgar/data/1534504/000153450426000010/pbf-20251231.htm",
    "dk-10k-fy2025": "https://www.sec.gov/Archives/edgar/data/1694426/000162828026012664/dk-20251231.htm",
    "psx-10k-fy2025": "https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm",
    "src-osha-psm-001": "https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/"
                        "section-1910.119",
    "cec-sbx1-2-guidelines": "https://www.energy.ca.gov/sites/default/files/2024-05/"
                             "SBX1-2_Refinery_Maintenance_Guidelines_ada.pdf",
}
# ISO's catalogue pages are cited by link and title only, with no quoted text: the owner's choice "Link only, no
# quotes" on the decision card of 2026-12-02. Such a row backs no term alone.
LINK_ONLY = {"iso-14224-2016"}
ADDED_NOTE = f"Added by batch B37 under {DECISION}."
SCOPE_NOTE = f"Scope note extended by batch B37 under {DECISION}."
REVISED_NOTE = f"Scope note revised by batch B37 under {DECISION}."
DEFINITION_NOTE = f"Definition and scope note revised by batch B37 under {DECISION}."
MODES = {"new", "append", "replace", "remove"}
# The texts of an existing process an amendment may add a dated sentence to.
AMENDABLE = {"skos:scopeNote": SKOS.scopeNote, "skos:editorialNote": SKOS.editorialNote,
             "dsbp:primaryPurpose": d.DSBP.primaryPurpose}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B36 = _load("b36_build_candidate", "B36-ehs-processes")
B5 = B36.B5
MAP_COLUMNS = B36.MAP_COLUMNS
evidence_ids = B36.evidence_ids
_rows = B36._rows


def read_expected(path: Path = EXPECTED) -> list[dict]:
    """The new processes, refused as B36 refuses its own."""
    return B36.read_expected(path)


def read_evidence(path: Path = EVIDENCE) -> dict[str, dict]:
    rows = _rows(path)
    ids = [r["evidence_id"] for r in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("two evidence rows share an ID")
    for r in rows:
        if not r["source_key"].strip():
            raise ValueError(f"{r['evidence_id']}: an evidence row needs its source")
        if bool(r["passage"].strip()) == (r["source_key"] in LINK_ONLY):
            raise ValueError(f"{r['evidence_id']}: an evidence row needs its passage, except for a source cited by "
                             f"link and title only, which may have none")
    return {r["evidence_id"]: r for r in rows}


def read_sources(path: Path = SOURCES) -> dict[str, dict]:
    """This batch's new sources, refused as B5 refuses its own, and when a key is also another batch's key or one of
    the core's sources this batch cites as they are."""
    sources = B5.read_sources(path)
    others = set(EXISTING)
    for other in sorted(HERE.parent.glob("*/sources.csv")):
        if other.parent != path.parent:
            others |= {r["key"] for r in _rows(other)}
    shared = sorted(set(sources) & others)
    if shared:
        raise ValueError(f"{', '.join(shared)}: a key of this batch's sources.csv is already another list's key")
    return sources


def read_scope_notes(path: Path = SCOPE_NOTES) -> list[dict]:
    rows = _rows(path)
    for r in rows:
        if r["mode"] not in MODES:
            raise ValueError(f"{r['target']}: unknown mode {r['mode']!r}")
        if bool(r["scope_note"].strip()) == (r["mode"] == "remove"):
            raise ValueError(f"{r['target']}: a {r['mode']} row {'has' if r['mode'] == 'remove' else 'needs'} a "
                             f"scope note")
        if bool(r["replaces"].strip()) != (r["mode"] in {"replace", "remove"}):
            raise ValueError(f"{r['target']}: only a replace or remove row names the note it replaces")
    seen = [(r["target"], r["mode"], r["replaces"]) for r in rows]
    if len(seen) != len(set(seen)):
        raise ValueError("two scope-note rows share a target, a mode and a replaced note")
    return rows


def read_definitions(path: Path = DEFINITIONS) -> list[dict]:
    rows = _rows(path)
    targets = [r["target"] for r in rows]
    if len(targets) != len(set(targets)):
        raise ValueError("two definition rows share a target")
    for r in rows:
        if not r["new_definition"].strip() or not evidence_ids(r):
            raise ValueError(f"{r['target']}: a widened definition needs its text and its evidence")
    return rows


def read_amendments(path: Path = AMENDMENTS) -> list[dict]:
    rows = _rows(path)
    for r in rows:
        if r["property"] not in AMENDABLE:
            raise ValueError(f"{r['target']}: {r['property']!r} is not a text an amendment may change")
        if not r["old"].strip() or not r["new"].startswith(r["old"]) or not r["new"][len(r["old"]):].strip():
            raise ValueError(f"{r['target']}: an amendment keeps the old text whole and adds to its end")
    return rows


def assign(g: rdflib.Graph, rows: list[dict], expected: list[dict]) -> dict[str, str]:
    """Working key -> neutral ID, in the file's order, inside the reserved range."""
    n = B36.next_number(g, rows)
    numbers = [n + i for i in range(len(expected))]
    if any(x not in RESERVED for x in numbers):
        raise ValueError(f"DSBP-P-{numbers[0]:06d} to DSBP-P-{numbers[-1]:06d} is not inside the reserved range "
                         f"DSBP-P-{RESERVED[0]:06d} to DSBP-P-{RESERVED[-1]:06d}")
    return {r["key"]: f"DSBP-P-{x:06d}" for r, x in zip(expected, numbers)}


def _cite(g: rdflib.Graph, node: URIRef, eid: str, evidence: dict[str, dict], sources: dict[str, dict],
          before: set) -> str:
    """Cites the source of one evidence row on node; returns the source's IRI."""
    key = evidence[eid]["source_key"]
    if key in sources:
        if URIRef(sources[key]["url"]) in before:
            raise ValueError(f"{key}: {sources[key]['url']} is already in B36's core; cite it as it is")
        return B5.cite(g, node, sources[key])
    if key in EXISTING:
        iri = EXISTING[key]
        if URIRef(iri) not in before or g.value(URIRef(iri), d.DSBP.accessDate) is None:
            raise ValueError(f"{key}: {iri} is not a source of B36's core with an access date")
        g.add((node, DCTERMS.source, URIRef(iri)))
        return iri
    raise ValueError(f"{eid}: its source {key!r} is neither a key of sources.csv nor one the core holds")


def _existing(g: rdflib.Graph, procs: set, target: str, label: str) -> URIRef:
    s = URIRef(d.NEW_PROC + target)
    if s not in procs or str(g.value(s, SKOS.prefLabel)) != label:
        raise ValueError(f"{target}: not a process of B36's core labelled {label!r}")
    return s


def apply(g: rdflib.Graph, rows: list[dict], expected: list[dict], evidence: dict[str, dict],
          sources: dict[str, dict], notes: list[dict], definitions: list[dict],
          amendments: list[dict] | None = None) -> tuple[set[str], list[dict]]:
    """Applies the batch to g in place. Returns what check V3 must approve and one row per new process (its key, ID,
    label, parent ID, level and the source IRIs it cites)."""
    ids = assign(g, rows, expected)
    procs = d.processes(g)
    labels = {str(g.value(s, SKOS.prefLabel)).casefold() for s in procs}
    before = set(g.subjects(RDF.type, DCTERMS.BibliographicResource))
    approved: set[str] = set()
    table = []
    for r in expected:
        node = URIRef(d.NEW_PROC + ids[r["key"]])
        parent = URIRef(d.NEW_PROC + (ids.get(r["new_parent"]) or r["new_parent"]))
        if r["new_parent"] in ids:
            plevel = next(int(x["expected_level"]) for x in expected if x["key"] == r["new_parent"])
            scheme = g.value(URIRef(d.NEW_PROC + ids[r["new_parent"]]), SKOS.inScheme)
        elif parent in procs:
            plevel, scheme = d.level(g, parent), g.value(parent, SKOS.inScheme)
        else:
            raise ValueError(f"{r['key']}: its parent {r['new_parent']} is neither a process of B36's core nor a key "
                             f"of this file")
        if int(r["expected_level"]) != plevel + 1:
            raise ValueError(f"{r['key']}: level {r['expected_level']} under a level-{plevel} parent")
        if r["new_label"].casefold() in labels:
            raise ValueError(f"{r['key']}: the label {r['new_label']!r} is already a process's label")
        labels.add(r["new_label"].casefold())
        g.add((node, RDF.type, SKOS.Concept))
        g.add((node, SKOS.prefLabel, Literal(r["new_label"], lang="en")))
        g.add((node, SKOS.definition, Literal(r["draft_definition"], lang="en")))
        g.add((node, SKOS.notation, Literal(ids[r["key"]])))
        g.add((node, d.DSBP.taxonomyLevel, Literal(int(r["expected_level"]))))
        g.add((node, SKOS.broader, parent))
        g.add((node, SKOS.inScheme, scheme))
        g.add((node, SKOS.changeNote, Literal(ADDED_NOTE, lang="en")))
        for eid in evidence_ids(r):
            if eid not in evidence or evidence[eid]["process_key"] != r["key"]:
                raise ValueError(f"{r['key']}: {eid} is not an evidence row of {r['key']} in evidence.csv")
        cited = []
        for row in (e for e in evidence.values() if e["process_key"] == r["key"]):
            iri = _cite(g, node, row["evidence_id"], evidence, sources, before)
            if row["source_key"] in sources:
                approved.add(iri)
            if iri not in cited:
                cited.append(iri)
        approved.add(ids[r["key"]])
        table.append({"key": r["key"], "id": ids[r["key"]], "label": r["new_label"],
                      "parent": d.local_id(str(parent)), "level": int(r["expected_level"]), "sources": cited})
    widened = {x["target"] for x in definitions}
    stray = sorted(e["evidence_id"] for e in evidence.values() if e["process_key"] not in set(ids) | widened)
    if stray:
        raise ValueError(f"{', '.join(stray)}: an evidence row for a key that is not a row of the file")
    unused = sorted(set(sources) - {e["source_key"] for e in evidence.values()})
    if unused:
        raise ValueError(f"{', '.join(unused)}: a source of sources.csv that no evidence row names")
    for x in definitions:
        s = _existing(g, procs, x["target"], x["label"])
        if str(g.value(s, SKOS.definition)) != x["old_definition"]:
            raise ValueError(f"{x['target']}: its definition in B36's core is not the old definition the file gives")
        g.remove((s, SKOS.definition, None))
        g.add((s, SKOS.definition, Literal(x["new_definition"], lang="en")))
        for eid in evidence_ids(x):
            if eid not in evidence:
                raise ValueError(f"{x['target']}: {eid} is not a row of evidence.csv")
            iri = _cite(g, s, eid, evidence, sources, before)
            if evidence[eid]["source_key"] in sources:
                approved.add(iri)
        own = sorted(e["evidence_id"] for e in evidence.values() if e["process_key"] == x["target"])
        if set(own) - set(evidence_ids(x)):
            raise ValueError(f"{x['target']}: an evidence row of {x['target']} that its definition row does not name")
        approved.add(x["target"])
    by_key = {r["key"]: r for r in expected}
    modes: dict[URIRef, set] = {URIRef(d.NEW_PROC + x["target"]): {"definition"} for x in definitions}
    for n in notes:
        if n["mode"] == "new":
            if n["target"] not in by_key or by_key[n["target"]]["new_label"] != n["label"]:
                raise ValueError(f"{n['target']}: a new scope note for a key or label that is not a row of the file")
            g.add((URIRef(d.NEW_PROC + ids[n["target"]]), SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
            continue
        s = _existing(g, procs, n["target"], n["label"])
        if n["mode"] in {"replace", "remove"}:
            old = Literal(n["replaces"], lang="en")
            if (s, SKOS.scopeNote, old) not in g:
                raise ValueError(f"{n['target']}: no scope note of B36's core reads as the note this row replaces")
            g.remove((s, SKOS.scopeNote, old))
        if n["mode"] != "remove":
            g.add((s, SKOS.scopeNote, Literal(n["scope_note"], lang="en")))
        modes.setdefault(s, set()).add(n["mode"])
        approved.add(n["target"])
    for a in read_amendments() if amendments is None else amendments:
        s = _existing(g, procs, a["target"], a["label"])
        prop, old = AMENDABLE[a["property"]], Literal(a["old"], lang="en")
        if (s, prop, old) not in g:
            raise ValueError(f"{a['target']}: no {a['property']} of B36's core reads as the old text this row gives")
        g.remove((s, prop, old))
        g.add((s, prop, Literal(a["new"], lang="en")))
        modes.setdefault(s, set()).add("amend")
        approved.add(a["target"])
    # One change note per existing process this batch changes: the widest change it makes.
    for s, made in modes.items():
        note = (DEFINITION_NOTE if "definition" in made else SCOPE_NOTE if made == {"append"} else REVISED_NOTE)
        g.add((s, SKOS.changeNote, Literal(note, lang="en")))
    missing = sorted(set(by_key) - {n["target"] for n in notes if n["mode"] == "new"})
    if missing:
        raise ValueError(f"{', '.join(missing)}: a new process with no scope note")
    return approved, table


def build() -> tuple:
    """B36's core with the 7 C2 processes added, 2 existing definitions widened and the scope notes the boundaries
    need; B36's maps and removals list, and its approved list with what this batch adds."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = B36.build()
    added, table = apply(g, rows, read_expected(), read_evidence(), read_sources(), read_scope_notes(),
                         read_definitions())
    return g, rows, approved | added, term_rows, source_rows, fact_rows, removals, table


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
    # The removals are check V7's: direct triples between processes. This batch removes none, so the list and its
    # header are B28's.
    a.removals_out.write_text("# Direct triples batch B22 removes and batches B24 and B25 do not restore, as `subject "
                              "predicate object` in the baseline's local IDs, for check V7 (DSBP-DEC-0093, DSBP-DEC-0095, "
                              "DSBP-DEC-0096)\n" + "".join(f"{x}\n" for x in removals), encoding="utf-8", newline="\n")
