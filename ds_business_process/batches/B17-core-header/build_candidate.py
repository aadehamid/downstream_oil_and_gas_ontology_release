"""Batch B17: the core's description introduces its predecessor, applied on top of batch B16 by script
(DSBP-DEC-0088).

The core's description said it held "Governed definitions of MPC's business processes": it named the company that
KPI Store 1.2 modelled, and check V5 failed on it. B11 to B16 named 1.2's working traces in words ("1.2's naming pass",
"1.2's intake review") and B6's 12 source comments call the predecessor "1.2", but the core introduced 1.2 nowhere.
`texts.csv` lists 1 whole-text replacement: the core's dcterms:description now says what the core is, company-agnostic
definitions of downstream oil and gas business processes, from the goal's aim (DSBP-DEC-0014), and introduces the
predecessor once: generalized from the core module of KPI Store 1.2, which the notes call "1.2", with the migration map
pairing each process's 1.2 IRI with its neutral ID.

Left, with V5's failure on each:
- the core's dcterms:title, "MPC Core Process Ontology": it waited for the owner's
  answer on the decision card of 2026-12-01 (open question DSBP-Q-B17-1); batch B19 applies the
  title the owner chose there (DSBP-DEC-0090), which closes the question;
- the definition of the reference-model assumption, one of the evidence bases, which says "No verified MPC procedure
  supports it": check V6 requires a complete public source for any changed definition, and this value of the
  project's own code list has none, so rewording it waits for a rule on code-list values.
The core's dcterms:rights, its dates and its version are also left: the licence (DSBP-DEC-0009) and the release are a
later step. No IRI, process, concept or migration-map row changes, and no change note is added, since the ontology
header carries none.

It wrote the working core, the migration map and the approved list, and the tests failed when a committed file
differed by one byte from a fresh run (DSBP-DEC-0050), until batch B19's script and test took them over
(DSBP-DEC-0090). `read_texts` refuses a list that breaks these rules, and `apply` refuses
a row whose old text is not the subject's one value of that field on B16's core.
"""
from __future__ import annotations

import csv
import importlib.util
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0088"
TEXTS = HERE / "texts.csv"
COLUMNS = ["subject", "field", "old", "new", "reason"]
FIELDS = {"description": DCTERMS.description}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B16 = _load("b16_build_candidate", "B16-review-shorthands")
MAP_COLUMNS = B16.MAP_COLUMNS


def read_texts(path: Path = TEXTS) -> list[dict]:
    """The replacements; refused when the columns differ, a subject and field repeat, the field is unknown, the new
    text is empty or the old one, a row has no reason, or the new text keeps a company term of the register."""
    with path.open(newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        if reader.fieldnames != COLUMNS:
            raise ValueError(f"{path.name}: the columns are {reader.fieldnames}, not {COLUMNS}")
        rows = list(reader)
    terms = d.read_terms()
    seen = set()
    for r in rows:
        key = (r["subject"], r["field"])
        if key in seen:
            raise ValueError(f"{r['subject']} {r['field']}: one row for each subject and field")
        seen.add(key)
        if r["field"] not in FIELDS:
            raise ValueError(f"{r['subject']}: the field {r['field']!r} is not one of {sorted(FIELDS)}")
        if not r["new"].strip() or r["new"] == r["old"]:
            raise ValueError(f"{r['subject']} {r['field']}: the new text must be given and differ from the old")
        if not r["reason"].strip():
            raise ValueError(f"{r['subject']} {r['field']}: a row needs its reason")
        kept = [t for t, rx, _ in terms if rx.search(r["new"])]
        if kept:
            raise ValueError(f"{r['subject']} {r['field']}: the new text keeps {kept}")
    return rows


def apply(g: rdflib.Graph, texts: list[dict]) -> set[str]:
    """Replaces each row's old text with its new one, in place, keeping the language tag and datatype. Refuses a row
    whose old text is not the subject's one value of that field. Returns what check V3 must approve: each changed
    subject, by its local ID."""
    approved = set()
    for r in texts:
        s, pred = URIRef(r["subject"]), FIELDS[r["field"]]
        values = list(g.objects(s, pred))
        if len(values) != 1 or str(values[0]) != r["old"]:
            raise ValueError(f"{r['subject']} {r['field']}: the core holds {[str(v) for v in values]}, not the old "
                             f"text")
        o = values[0]
        g.remove((s, pred, o))
        g.add((s, pred, Literal(r["new"], lang=o.language, datatype=o.datatype)))
        approved.add(d.local_id(r["subject"]))
    return approved


def build() -> tuple[rdflib.Graph, list[dict], set[str]]:
    g, rows, approved = B16.build()
    approved |= apply(g, read_texts())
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
