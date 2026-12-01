"""Batch B23: the company passages in seven scope notes leave them, 3 kept as quoted examples and 4 dropped, applied on
top of batch B22 by script (DSBP-DEC-0094).

After batch B22, check V5 (company neutrality) fails on 13 places: the ontology's own IRI and its 2 version IRIs,
which the release settles; the definition of the reference-model assumption; and 9 failures on 7 scope notes, which
name one company (MPC, its affiliate MPLX or its former retail brand Speedway) and cite its own filings. GOAL.md's done
line 4 lets a company name stand in `skos:example`, and VISION.md lines 12 and 13 with DSBP-DEC-0043 (H-1) say in what
form: a company appears as a named, quoted example of what it published, never with anything internal to it. So each
passage leaves its scope note, which keeps what holds for any company, and it stays only as a quotation: where the
repository's record of the filing (`business_architecture/reference/mpc/`) holds the filing's own words, the process's
example quotes them, attributed in the sentence to the company, the filing and its section. Where it does not, or the
passage would stand as a counter-example, or its source has no record in the release, the passage is dropped and
recorded in `removed-passages.csv` with its citation and the reason.

`texts.csv` has one row for each scope note: the passage taken out (`old`, exactly once in the note), what stands in
its place (`new`), the example, the quote's source (`quote_source`: a file of the reference folder and the row that
holds the quote) and the reason; an empty example drops the passage. A new passage is the old one with words removed
and none added, except the words pinned in ADDED. Two scope notes gain words: DSBP-P-000365's "The rules set the
minimum" becomes "The rules set the minimum evidence", since the sentence before it, which said what the minimum was
of, leaves; and DSBP-P-000657's "such as the per-barrel fees MPC's Refining & Marketing segment paid MPLX ($3.69 per
barrel in 2025, ...)" becomes "such as a per-barrel fee a refining segment pays its logistics affiliate".

Each changed process gets the change note "Revised by batch B23 under DSBP-DEC-0094.". No IRI and no migration-map row
changes. The definition of the reference-model assumption stays as it is: check V6 requires a complete public source for
a changed definition, and this value of the project's own evidence-basis list has none (batch B17's README); since
batch B22 nothing in the core uses the value, and the list waits for its own disposition in the relationship batch
(DSBP-DEC-0093).

It writes the working core, the migration map, the approved list, the term map, the source map, the fact map, the
removals list and `removed-passages.csv`, and its test fails when a written file differs by one byte from a fresh run
(DSBP-DEC-0050). `read_texts` refuses a list that breaks these rules, and `apply` refuses a row that does not match
B22's core.
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0094"
TEXTS = HERE / "texts.csv"
COLUMNS = ["subject", "old", "new", "example", "quote_source", "reason"]
REMOVED = HERE / "removed-passages.csv"
REMOVED_COLUMNS = ["subject", "passage", "citation", "reason"]
REFERENCE = HERE.parents[2] / "business_architecture" / "reference" / "mpc"
# The only words a new passage may add, each exactly once
ADDED = {"DSBP-P-000365": "evidence",
         "DSBP-P-000657": "a per-barrel fee a refining segment pays its logistics affiliate"}
CITATION = re.compile(r"\((?:[^()]*?, )?((?:MPC|MPLX) [^()]*?)\)")
EXAMPLE = re.compile(r'(?P<company>MPC|MPLX LP)\'s (?P<filing>FY2025 Form 10-K) \((?P<section>[^()"]+)\) says: '
                     r'"(?P<quote>[^"]+)"\.?')
TOKEN = re.compile(r"\w+|[^\w\s]")
PROCESS = "https://w3id.org/ds-bp/ontology/process/DSBP-P-"
DATE = re.compile(r"20\d\d-\d\d-\d\d")
NOTE = f"Revised by batch B23 under {DECISION}."


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B22 = _load("b22_build_candidate", "B22-fact-dispositions")
MAP_COLUMNS = B22.MAP_COLUMNS


def read_texts(path: Path = TEXTS) -> list[dict]:
    """The rows; refused when the columns differ, a subject is not a neutral process ID or repeats, a row has no old
    passage, no different new one or no reason, the new passage keeps a company term of the register, adds words
    beyond ADDED or drops a date the old one gave, the old passage holds no company term or no citation, or the example
    is not a quotation of its source attributed to the company, the filing and each part of the old citation."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    terms = d.read_terms()
    seen = set()
    for r in rows:
        s = r["subject"]
        if not s.startswith(PROCESS) or s in seen:
            raise ValueError(f"{s}: one row for each process, named by its neutral IRI")
        seen.add(s)
        if not r["old"].strip() or r["new"] == r["old"] or not r["reason"].strip():
            raise ValueError(f"{s}: a row needs an old passage, a different new one and a reason")
        if not [t for t, rx, _ in terms if rx.search(r["old"])]:
            raise ValueError(f"{s}: the old passage names no company term, so nothing needs to move")
        if not CITATION.search(r["old"]):
            raise ValueError(f"{s}: the old passage cites no filing of the company")
        kept = [t for t, rx, _ in terms if rx.search(r["new"])]
        if kept:
            raise ValueError(f"{s}: the new passage keeps {kept}")
        if set(DATE.findall(r["old"])) - set(DATE.findall(r["new"])):
            raise ValueError(f"{s}: the new passage drops a date the old one gave")
        only_removed(d.local_id(s), r["old"], r["new"])
        if r["example"] or r["quote_source"]:
            check_quote(r)
    return rows


def only_removed(ident: str, old: str, new: str) -> None:
    """Refuses a new passage that is not the old one with words removed, beyond the words ADDED pins for the process."""
    added = ADDED.get(ident)
    if added:
        if new.count(added) != 1 or added in old:
            raise ValueError(f"{ident}: the new passage must add {added!r} exactly once")
        new = new.replace(added, "", 1)
    left = iter(TOKEN.findall(old))
    if not all(tok in left for tok in TOKEN.findall(new)):
        raise ValueError(f"{ident}: the new passage adds words the old one did not have")


def quote_row(source: str) -> str:
    """The row of the reference folder's file that `quote_source` names, as `<file> <row ID>`."""
    name, _, ident = source.partition(" ")
    path = REFERENCE / name
    if not ident or "/" in name or not path.is_file():
        raise ValueError(f"{source}: no such file in the reference folder")
    rows = [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith(f"| {ident} |")]
    if len(rows) != 1:
        raise ValueError(f"{source}: no single row {ident} in {name}")
    return rows[0]


def check_quote(r: dict) -> None:
    """Refuses an example that is not `<company>'s FY2025 Form 10-K (<section>) says: "<quote>"`, with the quote in
    its source row word for word, the company the old citation's, and each part of the old citation in the attribution.
    """
    ident = d.local_id(r["subject"])
    m = EXAMPLE.fullmatch(r["example"])
    if not m or not r["quote_source"]:
        raise ValueError(f"{ident}: the example must quote its source, attributed in the sentence")
    if m["quote"] not in quote_row(r["quote_source"]):
        raise ValueError(f"{ident}: the quote is not in {r['quote_source']} word for word")
    company, *parts = [x.strip() for x in CITATION.search(r["old"]).group(1).split(",")]
    company, filing = company.split(" ", 1)
    if not m["company"].startswith(company) or filing != m["filing"] or not all(x in m["section"] for x in parts):
        raise ValueError(f"{ident}: the attribution does not name the company, filing and section the passage cited")
    systems = [t for t, rx, kind in d.read_terms() if kind == "system" and rx.search(r["example"])]
    if systems:
        raise ValueError(f"{ident}: the example names a company-built system, {systems} (DSBP-DEC-0006)")


def removed(texts: list[dict]) -> list[dict]:
    """The passages dropped from the core, each with the citation it gave and the reason."""
    return [{"subject": d.local_id(r["subject"]), "passage": r["old"],
             "citation": "; ".join(CITATION.findall(r["old"])), "reason": r["reason"]}
            for r in texts if not r["example"]]


def apply(g: rdflib.Graph, texts: list[dict]) -> set[str]:
    """Replaces each row's passage in the scope note that holds it, keeping its language tag, and adds the example, if
    the row keeps one, and the change note, in place. Refuses a row unless exactly one of the process's scope notes
    holds the passage, and exactly once, or when the process already has an example. Returns what check V3 must
    approve: each changed process, by its local ID."""
    approved = set()
    for r in texts:
        s = URIRef(r["subject"])
        notes = [o for o in g.objects(s, SKOS.scopeNote) if r["old"] in str(o)]
        if len(notes) != 1 or str(notes[0]).count(r["old"]) != 1:
            raise ValueError(f"{d.local_id(r['subject'])}: no single scope note holds the old passage exactly once")
        if any(g.objects(s, SKOS.example)):
            raise ValueError(f"{d.local_id(r['subject'])}: the process already has an example")
        o = notes[0]
        g.remove((s, SKOS.scopeNote, o))
        g.add((s, SKOS.scopeNote, Literal(str(o).replace(r["old"], r["new"]), lang=o.language, datatype=o.datatype)))
        if r["example"]:
            g.add((s, SKOS.example, Literal(r["example"], lang=o.language)))
        g.add((s, SKOS.changeNote, Literal(NOTE, lang="en")))
        approved.add(d.local_id(r["subject"]))
    return approved


def build() -> tuple:
    """B22's core with the seven scope notes' company passages taken out, 3 kept as quoted examples, and the files that
    record it."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = B22.build()
    approved |= apply(g, read_texts())
    return g, rows, approved, term_rows, source_rows, fact_rows, removals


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
    ap.add_argument("--removed-out", type=Path, required=True, help="where to write the passages dropped (CSV)")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    a.removals_out.write_text("# Direct triples batch B22 removes, as `subject predicate object` in the baseline's "
                              "local IDs, for check V7 (DSBP-DEC-0093)\n" + "".join(f"{x}\n" for x in removals),
                              encoding="utf-8", newline="\n")
    with a.removed_out.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=REMOVED_COLUMNS, lineterminator="\n")
        w.writeheader()
        w.writerows(removed(read_texts()))
