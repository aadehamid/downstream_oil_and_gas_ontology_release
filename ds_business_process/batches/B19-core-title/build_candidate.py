"""Batch B19: the core's title, applied on top of batch B17 by script (DSBP-DEC-0090).

The core's title, "MPC Core Process Ontology", named the company that KPI Store 1.2 modelled, and check V5 failed on
it. Batch B17 left it for the owner (open question DSBP-Q-B17-1). The owner chose the new title on the decision card
of 2026-12-01 (option "Downstream Business Process Core"): "Downstream Oil and Gas Business Process Ontology: Core",
with the IRIs and the namespace left as they are. `texts.csv` lists that 1 whole-text replacement of the core's
dcterms:title.

Batch B18 changes no text of the core and has no script, so this batch builds on B17's.

Left: the definition of the reference-model assumption (B17's README says why), the core's dcterms:rights, its dates
and its version, and every IRI, the version IRI, the namespace and the prefix. No process, concept or migration-map row
changes, and no change note is added, since the ontology header carries none.

It wrote the working core, the migration map and the approved list, and the tests failed when a committed file
differed by one byte from a fresh run (DSBP-DEC-0050), until batch B20's script and test took them over
(DSBP-DEC-0091). `read_texts` refuses a list that breaks B17's rules for its list, and
`apply` refuses a row whose old text is not the subject's one value of that field on B17's core.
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

DECISION = "DSBP-DEC-0090"
TEXTS = HERE / "texts.csv"
COLUMNS = ["subject", "field", "old", "new", "reason"]
FIELDS = {"title": DCTERMS.title}


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


B17 = _load("b17_build_candidate", "B17-core-header")
MAP_COLUMNS = B17.MAP_COLUMNS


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
    g, rows, approved = B17.build()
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
