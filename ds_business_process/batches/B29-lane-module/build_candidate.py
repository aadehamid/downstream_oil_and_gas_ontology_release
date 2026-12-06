"""Batch B29: the lane module, the first module after the core, brought across through the ontology skill's
`references/new-module.md` (DSBP-DEC-0102).

The owner chose "Same shape, new home" on the decision card of 2026-12-01: keep the office-lane property and its 4
lanes, re-point the 7 processes they place, and deprecate nothing. So the script starts from 1.2's lane release 1.1.0
(`business_architecture/ontology/releases/lane/1.1.0/`, frozen and guarded by check V1) and:

* moves the module's 7 terms (the property `officeLane`, the class `OfficeLane`, the code list `OfficeLanes` and its 4
  lanes) to https://w3id.org/ds-bp/ontology/ with their local paths, dropping the module segment, as batch B20 moved the
  core's terms (DSBP-DEC-0091): `.../modules/lane/lane/front-office` becomes `dsbp:lane/front-office`;
* re-points the 7 placements to the new IRIs the core's process map gives the 7 processes;
* replaces 1.2's internal list of the lanes, which each lane cited, with the public white paper of the Committee of
  Chief Risk Officers on governance and controls (2002), whose passages are in `quotes.csv`, and notes on the class,
  the code list and the operations lane what the paper does and does not support: a supporting source only;
* writes the module's header under the new namespace, with a neutral title, and rewrites the three citations that named
  1.2's working files in words;
* moves the 3 shapes to the new IRIs, unchanged otherwise;
* moves the competency question 9 queries to the new prefix, and records the answers the baseline gives them, through
  the maps, as the answers check V9 expects.

Nothing is deprecated and no definition, label, notation or lane changes. The script refuses a placement on a process
the core's map does not keep, a lane IRI already used by the core, and a term whose new IRI the core already uses.

It writes the module, its shapes and manifest under `../../ontology/lane/`, the module's map, approved list and its
rows of the files map (`lane-files.csv`, for the builder of the full files map to take) under `../../migration/`, and the queries
and answers under `../../regression/`; its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0102"
MODULE = "lane"
OLD_NS = d.module_namespace(MODULE)
BASELINE = d.MODULE_BASELINES[MODULE]
BASELINE_SHAPES = BASELINE.parent / "shapes.ttl"
BASELINE_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
QUERIES = ("q09a-lane-processes", "q09b-thin-lanes")
OLD_ONTOLOGY = URIRef(str(OLD_NS).rstrip("/"))
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
OLD_SHAPES_NS = f"{OLD_NS}shapes/"
OLD_SOURCE = URIRef(d.OLD_SOURCE + "office-lanes")
CCRO = URIRef("https://www.sec.gov/Archives/edgar/data/67646/000119312503054119/dex991.htm")
ACCESS = "2026-12-01"
MAP_COLUMNS = ["baseline_iri", "new_iri", "status", "note"]
FILE_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis"]
COUNT_COLUMNS = ["company_terms", "env_names", "old_ns_iris", "credential_like"]  # the full-file builder's

OUT = {"module": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}.ttl",
       "shapes": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}-shapes.ttl",
       "manifest": DSBP_ROOT / "ontology" / MODULE / "manifest.json",
       "map": DSBP_ROOT / "migration" / f"{MODULE}-term-map.csv",
       "approved": DSBP_ROOT / "migration" / f"{MODULE}-approved.txt",
       "files": DSBP_ROOT / "migration" / f"{MODULE}-files.csv",
       **{f"query:{q}": DSBP_ROOT / "regression" / "queries" / f"{q}.rq" for q in QUERIES},
       **{f"answer:{q}": DSBP_ROOT / "regression" / "answers" / f"{q}.csv" for q in QUERIES}}

TITLE = "Downstream Oil and Gas Business Process Ontology: Lane"
DESCRIPTION = ("The four office lanes of a trading organization as a code list, and the processes of the core placed in "
               "them. A process has a lane only where it is placed; its children do not inherit it. Generalized from "
               "the lane module of KPI Store 1.2, which this module's notes call \"1.2\"; the migration map pairs each "
               "of its terms and placements with its new IRI.")
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."
# The citations that named 1.2's working files, each rewritten in words with its date kept (generalization.md, rule 6).
CITATIONS = {
    "business_architecture/business_process/downstream_process_map.json, officeLane; competency question 9; the "
    "decision of 2026-10-19": "1.2's process map, its office-lane field; competency question 9; the decision of "
                              "2026-10-19",
    "business_architecture/business_process/office_lanes.json; the decision of 2026-10-19":
        "1.2's list of the office lanes; the decision of 2026-10-19",
}
# What the cited paper does and does not support (review round 1, B2). The lanes stand on the owner's choice.
NOTE_SET = ("The cited white paper of the Committee of Chief Risk Officers (2002) names three offices, front, middle and "
            "back, and no operations office. It lists logistics, the scheduling of physical movements, under the front "
            "office, and actualization under the back office. It is a supporting source only, below the evidence rule, "
            "and it does not support a set of four lanes. The four lanes are kept as 1.2 has them by the owner's choice "
            "recorded in DSBP-DEC-0102; a source that meets the evidence rule is owed.")
NOTE_OPERATIONS = ("The cited white paper of the Committee of Chief Risk Officers (2002) has no operations office. It "
                   "describes logistics as a process and lists it, with scheduling and nominations, under the front "
                   "office, and it gives actualization to the back office, so by the paper DSBP-P-000295, which records "
                   "actual quantities on trades, would sit in the back office. The lane and its placements are kept as "
                   "1.2 has them by the owner's choice recorded in DSBP-DEC-0102; a source that meets the evidence rule "
                   "is owed.")
KINDS = {OWL.ObjectProperty: "property", OWL.Class: "class", SKOS.ConceptScheme: "code list",
         SKOS.Concept: "code-list value"}


def load_baseline() -> rdflib.Graph:
    return d.load(BASELINE)


def core_rows() -> list[dict]:
    return d.read_map(DSBP_ROOT / "migration" / "core-process-map.csv")


def new_iri(term) -> URIRef:
    """A term of the old module namespace at its new IRI, with its local path (DSBP-DEC-0091's rule)."""
    return d._same_predicate(term)


def placements(baseline: rdflib.Graph, rows: list[dict]) -> list[dict]:
    """One row per process the baseline places: its old and new IRI and its lane. Refuses a process the core's map
    does not keep."""
    by_old = {r["baseline_iri"]: r for r in rows}
    out = []
    for s, lane in sorted(baseline.subject_objects(OLD_NS.officeLane)):
        r = by_old.get(str(s))
        if r is None or r["status"] not in d.KEEPS_IRI:
            raise ValueError(f"{s}: placed in a lane, but the core's map does not keep it")
        out.append({"old": str(s), "new": r["new_iri"], "lane": str(lane)})
    return out


def build_module(baseline: rdflib.Graph, rows: list[dict], core: rdflib.Graph) -> rdflib.Graph:
    table = {p["old"]: URIRef(p["new"]) for p in placements(baseline, rows)}
    used = {x for t in core for x in t if isinstance(x, URIRef)}
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("dcterms", DCTERMS)
    g.bind("skos", SKOS)
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        if new_iri(term) in used:
            raise ValueError(f"{term}: its new IRI {new_iri(term)} is already used by the core")

    def move(x):
        if isinstance(x, URIRef):
            if x == OLD_SOURCE:
                return CCRO
            if str(x) in table:
                return table[str(x)]
            return new_iri(x)
        if isinstance(x, Literal) and str(x) in CITATIONS:
            return Literal(CITATIONS[str(x)], lang=x.language)
        return x

    for s, p, o in baseline:
        if s in (OLD_ONTOLOGY, OLD_SOURCE):
            continue  # the header is written below; the internal list leaves (excluded in the map)
        g.add((move(s), move(p), move(o)))
    for term in (OLD_NS.OfficeLane, OLD_NS.OfficeLanes):
        g.add((new_iri(term), DCTERMS.source, CCRO))
        g.add((new_iri(term), SKOS.note, Literal(NOTE_SET, lang="en")))
    g.add((new_iri(OLD_NS["lane/operations"]), SKOS.note, Literal(NOTE_OPERATIONS, lang="en")))
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))
    g.add((CCRO, RDF.type, DCTERMS.BibliographicResource))
    g.add((CCRO, DCTERMS.title, Literal("Governance and Controls, Volume 2 of 6: white paper of the Organizational "
                                        "Independence and Governance Working Group", lang="en")))
    g.add((CCRO, DCTERMS.publisher, Literal("Committee of Chief Risk Officers (CCRO)", lang="en")))
    g.add((CCRO, DCTERMS.issued, Literal("2002-11-19", datatype=XSD.date)))
    g.add((CCRO, d.DSBP.accessDate, Literal(ACCESS, datatype=XSD.date)))
    return g


def build_shapes() -> rdflib.Graph:
    """1.2's three lane shapes, each at its new IRI, reading the moved terms; nothing else changes."""
    old = d.load(BASELINE_SHAPES)
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("shp", SHAPES_NS)
    g.bind("sh", rdflib.Namespace("http://www.w3.org/ns/shacl#"))

    def move(x):
        if isinstance(x, URIRef) and str(x).startswith(OLD_SHAPES_NS):
            return SHAPES_NS[str(x)[len(OLD_SHAPES_NS):]]
        return new_iri(x) if isinstance(x, URIRef) else x

    for s, p, o in old:
        g.add((move(s), move(p), move(o)))
    return g


def term_rows(baseline: rdflib.Graph, rows: list[dict]) -> list[dict]:
    out = []
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        kind = next(KINDS[t] for t in (OWL.ObjectProperty, OWL.Class, SKOS.ConceptScheme, SKOS.Concept)
                    if (term, RDF.type, t) in baseline)
        note = f"{kind}; moved to the new namespace with its local path, the module segment dropped ({DECISION})"
        if kind == "code-list value":
            note += "; cites the CCRO white paper in place of 1.2's internal list of the lanes"
        elif kind in ("class", "code list"):
            note += "; its citation names 1.2's list in words, and it also cites the CCRO white paper"
        else:
            note += "; its citation names 1.2's process map in words"
        out.append({"baseline_iri": str(term), "new_iri": str(new_iri(term)), "status": "retained", "note": note})
    out.append({"baseline_iri": str(OLD_SOURCE), "new_iri": "", "status": "excluded",
                "note": f"1.2's internal list of the office lanes, not a public source; its lanes and definitions are in "
                        f"the module, and each lane cites the CCRO white paper instead ({DECISION})"})
    for p in placements(baseline, rows):
        out.append({"baseline_iri": p["old"], "new_iri": p["new"], "status": "retained",
                    "note": f"placement in the lane {d.local_id(p['lane'])}; the process's new IRI is the one the "
                            f"core's process map gives it ({DECISION})"})
    return out


def approved(baseline: rdflib.Graph) -> list[str]:
    """What check V3 may see change: the old and new header, the removed internal list, the added public source, and
    the terms whose citations changed (the class, the code list, the property and the 4 lanes)."""
    items = [str(OLD_ONTOLOGY), str(ONTOLOGY), str(OLD_SOURCE), str(CCRO)]
    items += [str(new_iri(t)) for t in d.module_terms(baseline, OLD_NS)]
    return sorted(items)


def file_rows() -> list[dict]:
    """The lane rows of the files map, in the columns of the full files map's draft (wave 1): each of 1.2's 23 files
    about the lane module, with what batch B29 built for it. The builder of the full files map
    takes these rows' targets; the count columns are its own and stay empty here. A file whose content the module now
    holds is superseded, with kind "excluded" as the draft has it and the module file as its successor in target_path;
    the protected predecessor retains the release history under owner card HC-3."""
    ba = "business_architecture"
    lane = "ds_business_process/ontology/lane"
    batch = "ds_business_process/batches/B29-lane-module"
    built = f"{DECISION} (built by batch B29)"
    later = f"{DECISION}; not built by batch B29: written with the module's first release (Step 10)"
    guide = f"{DECISION}; module guide rendered by scripts/build_docs_html.py"
    history = "Owner release-history card HC-3 (2026-12-02)"
    rows = [
        (f"{ba}/business_process/office_lanes.json", "migrate-as-is", "as-is",
         "ds_business_process/process-authority/office_lanes.json",
         "1.2's list of the lanes, part of the process authority; the module holds its 4 lanes and their definitions "
         "and cites a public source instead",
         f"{DECISION}; not built by batch B29: it migrates as it is, as the draft has it, since three migrating files "
         "read it (business_process/test_business_process.py, HOW-TO-UPDATE.md and kpi-intake/pick-lists.json)"),
        (f"{ba}/ontology/lane/README.html", "migrate-generalized", "rebuilt", f"{lane}/README.html",
         "the module's guide, regenerated from the Markdown", guide),
        (f"{ba}/ontology/lane/README.md", "migrate-generalized", "generalized", f"{lane}/README.md",
         "the module's guide", guide),
        (f"{ba}/ontology/lane/build_lanes.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module from 1.2's release", built),
        (f"{ba}/ontology/lane/lanes.ttl", "superseded", "excluded", f"{lane}/lane.ttl",
         "its placements are in the module", built),
        (f"{ba}/ontology/lane/shapes.ttl", "superseded", "excluded", f"{lane}/lane-shapes.ttl",
         "the same 3 shapes, in the module's shapes file", built),
        (f"{ba}/ontology/lane/test_lanes.py", "superseded", "excluded", f"{batch}/test_b29_lane_module.py",
         "the batch test checks the placements, inheritance and shapes", built),
        (f"{ba}/ontology/lane/vocabulary.ttl", "superseded", "excluded", f"{lane}/lane.ttl",
         "its terms are in the module", built),
        (f"{ba}/ontology/regression/queries/q09a-lane-processes.rq", "migrate-generalized", "generalized",
         "ds_business_process/regression/queries/q09a-lane-processes.rq", "the new prefix", built),
        (f"{ba}/ontology/regression/queries/q09b-thin-lanes.rq", "migrate-generalized", "generalized",
         "ds_business_process/regression/queries/q09b-thin-lanes.rq", "the new prefix", built),
        (f"{ba}/ontology/releases/lane/CHANGELOG.md", "superseded", "excluded", "",
         "1.2's cumulative change log of the module; release history", history),
    ]
    for name, disposition, kind, target, reason, basis in (
            ("CHANGELOG.md", "migrate-generalized", "rebuilt", f"{lane}/CHANGELOG.md",
             "the package's change log, written by the module's first release", later),
            ("catalog.ttl", "migrate-generalized", "rebuilt", f"{lane}/catalog.ttl",
             "the package's catalog record, written by the module's first release", later),
            ("lane.jsonld", "migrate-generalized", "rebuilt", f"{lane}/lane.jsonld",
             "the package's JSON-LD, written by the module's first release", later),
            ("lane.ttl", "migrate-generalized", "rebuilt", f"{lane}/lane.ttl", "the baseline of the module", built),
            ("manifest.json", "migrate-generalized", "rebuilt", f"{lane}/manifest.json", "the candidate's manifest",
             built),
            ("shapes.ttl", "migrate-generalized", "rebuilt", f"{lane}/lane-shapes.ttl", "the same 3 shapes", built)):
        rows.append((f"{ba}/ontology/releases/lane/1.1.0/{name}", disposition, kind, target, reason, basis))
    for name in ("CHANGELOG.md", "catalog.ttl", "lane.jsonld", "lane.ttl", "manifest.json", "shapes.ttl"):
        rows.append((f"{ba}/ontology/releases/previous/lane/1.0.0/{name}", "superseded", "excluded", "",
                     "1.2's earlier lane release, which release 1.1.0 superseded; release history", history))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


def migrated_query(name: str) -> str:
    text = (BASELINE_QUERIES / f"{name}.rq").read_text(encoding="utf-8")
    old = f"PREFIX lane: <{OLD_NS}>"
    if text.count(old) != 1:
        raise ValueError(f"{name}: expected one `{old}` line")
    text = text.replace(old, f"PREFIX dsbp: <{d.DSBP}>")
    return re.sub(r"(?<![?\w])lane:", "dsbp:", text)


def baseline_answers(baseline: rdflib.Graph, rows: list[dict], name: str) -> str:
    """The baseline query run on 1.2's lane release and core 2.4.0, each value moved through the maps: the answer the
    migrated query must give (check V9). Rows are sorted, so the file does not depend on the engine's order."""
    graph = baseline + d.load(d.BASELINE_CORE)
    mapping = d.old_to_new(rows)
    names, got = d.answer_rows(graph, (BASELINE_QUERIES / f"{name}.rq").read_text(encoding="utf-8"))
    moved = [tuple(str(new_iri(URIRef(mapping.get(v, v)))) if v.startswith("https://") else v for v in r) for r in got]
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(names)
    w.writerows(sorted(moved))
    return buf.getvalue()


def manifest(module_text: bytes, shapes_text: bytes, triples: int) -> str:
    data = {
        "module": MODULE,
        "version": "1.0.0",
        "release_candidate": True,
        "released": False,
        "ontology_iri": str(ONTOLOGY),
        "ontology_iri_status": "provisional: the release batch settles it with the core's own IRI, and changes the "
                               "module, the shapes prefix and the approved list together",
        "requires": {"core": {"path": "ds_business_process/ontology/core/core.ttl",
                              "version": "the working core; no release yet, so no version or checksum to pin"}},
        "baseline": {"module": MODULE, "version": "1.1.0",
                     "path": "business_architecture/ontology/releases/lane/1.1.0/lane.ttl"},
        "decisions": [DECISION],
        "questions": {"9": list(QUERIES)},
        "evidence": "each lane rests on one supporting source, the CCRO white paper of 2002 (tier 4), below the "
                    "evidence rule; the lanes are kept by the owner's choice; a source that meets the rule is owed",
        "quotations": "the passages each lane cites are in batch B29's quotes.csv, which stays out of the package: "
                      "they are the CCRO's text, quoted for citation under its licence, not CC BY 4.0",
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def build() -> dict:
    """Every output, as the text written to its path."""
    baseline, rows, core = load_baseline(), core_rows(), d.load(d.WORKING_CORE)
    module = build_module(baseline, rows, core)
    shapes = build_shapes()
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    out = {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
           "manifest": manifest(module_text, shapes_text, len(module))}
    for key, data, cols in (("map", term_rows(baseline, rows), MAP_COLUMNS), ("files", file_rows(), FILE_COLUMNS + COUNT_COLUMNS)):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        out[key] = buf.getvalue()
    out["approved"] = "".join(f"{x}\n" for x in approved(baseline))
    for q in QUERIES:
        out[f"query:{q}"] = migrated_query(q)
        out[f"answer:{q}"] = baseline_answers(baseline, rows, q)
    return out


def write(outputs: dict, paths: dict) -> None:
    for key, text in outputs.items():
        paths[key].parent.mkdir(parents=True, exist_ok=True)
        paths[key].write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path,
                    help="write every output under this folder, by its path under ds_business_process/, instead of "
                         "in place (the test's fresh run)")
    a = ap.parse_args()
    paths = OUT if a.out_dir is None else {k: a.out_dir / p.relative_to(DSBP_ROOT) for k, p in OUT.items()}
    write(build(), paths)
