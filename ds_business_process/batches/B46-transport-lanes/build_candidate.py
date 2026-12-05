"""Batch B46: the transport-mode module, a new module beside the office-lane module (DSBP-DEC-0126).

The owner approved it on 2026-12-02 ("All as recommended", to the coordinator's first call after the outside review:
keep the office lanes, and also build a transport-mode module for pipeline, marine, rail and truck). The module has no
1.2 predecessor. It holds:

* a code list, `dsbp:TransportModes`, of five values: the four methods of transportation by which the U.S. Energy
  Information Administration counts refinery receipts of crude oil (pipeline, marine for tanker and barge, rail and
  truck), and the terminal transfer between them that 49 CFR 195.1(b)(9)(ii) and 26 CFR 48.4081-1 describe;
* the class `dsbp:TransportMode` of those values, and the property `dsbp:transportMode` that places a process of the
  core in a mode;
* one placement for each process whose label and work are specific to a mode, as `placements.csv` lists them. The ledger
  also records the candidates whose scope is broader than the mode.

Each value's definition is built from the passages in `evidence.csv`, term by term as `term-check.csv` records, and
cites tier 1 sources only: the federal regulations of PHMSA, the Coast Guard, EPA and the IRS, read through eCFR, and
the EIA's own tables and glossary. Nothing in the core changes. Like the office lanes, a mode is not inherited: only
the node whose label names the mode has one.

The CLI reproduces the historical B46 package under an explicit output directory. B39 builds the working package
after applying DSBP-DEC-0152.
"""
from __future__ import annotations

import csv
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import rdflib
import rdflib.collection
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0126"
PLACEMENT_DECISION = "DSBP-DEC-0134"
MODULE = "transport-mode"
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
VALUE_NS = f"{d.DSBP}{MODULE}/"
# Sources another batch already lists: the module repeats that batch's record word for word, so the source register
# holds one row for each address.
REUSED_SOURCES = {"ecfr-26-48-4081-1": "B32-party-module", "ecfr-49-195-2": "B31-organization-module"}
OUT = {"module": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}.ttl",
       "shapes": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}-shapes.ttl",
       "manifest": DSBP_ROOT / "ontology" / MODULE / "manifest.json"}

TITLE = "Downstream Oil and Gas Business Process Ontology: Transport Mode"
DESCRIPTION = ("The methods of transportation by which crude oil and petroleum products move, pipeline, marine, rail "
               "and truck, and the transfer between them at a terminal, as a code list, and the processes of the core "
               "placed in them. A placement requires mode-specific work, and a process's children do not inherit it. "
               "A new module, with no predecessor in KPI Store 1.2; it stands beside the office-lane module, which "
               "places processes by office, not by mode.")
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."
CLASS_DEFINITION = ("A method of transportation by which crude oil or petroleum products move, or the transfer between "
                    "methods at a terminal.")
SCHEME_DEFINITION = ("The methods of transportation of crude oil and petroleum products, pipeline, marine, rail and "
                     "truck, and the transfer between them at a terminal.")
SCHEME_NOTE = ("The values are not declared disjoint, and a process may have more than one. The four methods are those "
               "by which the U.S. Energy Information Administration counts refinery receipts of crude oil, with its "
               "tanker and barge kept together as marine. A label can identify a candidate. Placement requires work "
               "specific to the method or terminal transfer. A process without a placement may still be specific "
               "to a mode.")
PROPERTY_DEFINITION = ("The method of transportation, or the transfer between methods at a terminal, that a process is "
                       "specific to. The label identifies a candidate. A process qualifies when its work is specific to that transport "
                       "method or terminal transfer, including work that supports that service. Children do not inherit the placement.")
PROPERTY_SOURCES = ("eia-receipts-by-method", "ecfr-49-195-1")
CLASS_SOURCES = ("eia-receipts-by-method", "eia-receipts-definitions", "ecfr-49-195-1")


def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def sources() -> dict[str, dict]:
    """Every source the module may cite, by key: this batch's list and the reused rows of other batches' lists."""
    out = {r["key"]: r for r in read_csv(HERE / "sources.csv")}
    for key, batch in REUSED_SOURCES.items():
        row = next(r for r in read_csv(HERE.parent / batch / "sources.csv") if r["key"] == key)
        out[key] = row
    return out


def modes() -> list[dict]:
    return read_csv(HERE / "modes.csv")


def placements() -> list[dict]:
    return [r for r in read_csv(HERE / "placements.csv") if r["status"] == "placed"]


def counts() -> dict:
    rows = read_csv(HERE / "placements.csv")
    return {"modes": len(modes()), "placements": sum(r["status"] == "placed" for r in rows),
            "excluded": sum(r["status"] == "excluded" for r in rows), "sources": len(sources()),
            "passages": len(read_csv(HERE / "evidence.csv")), "terms": len(read_csv(HERE / "term-check.csv"))}


def value(slug: str) -> URIRef:
    return URIRef(VALUE_NS + slug)


def add_source(g: rdflib.Graph, row: dict) -> URIRef:
    """The source's record, as check V6 reads it. A reused source repeats its own batch's record word for word."""
    src = URIRef(row["url"])
    g.add((src, RDF.type, DCTERMS.BibliographicResource))
    g.add((src, DCTERMS.title, Literal(row["title"], lang="en")))
    g.add((src, DCTERMS.publisher, Literal(row["publisher"], lang="en")))
    g.add((src, DCTERMS.hasVersion, Literal(row["version"], lang="en")))
    if row["issued"]:
        g.add((src, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
    g.add((src, d.DSBP.accessDate, Literal(row["access_date"], datatype=XSD.date)))
    return src


def build_module(core: rdflib.Graph) -> rdflib.Graph:
    srcs = sources()
    procs = d.processes(core)
    used = {x for t in core for x in t if isinstance(x, URIRef)}
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("dcterms", DCTERMS)
    g.bind("skos", SKOS)
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))

    def cite(s, keys):
        for k in keys:
            g.add((s, DCTERMS.source, add_source(g, srcs[k])))

    prop, cls, scheme = d.DSBP.transportMode, d.DSBP.TransportMode, d.DSBP.TransportModes
    for term in (prop, cls, scheme):
        if term in used:
            raise ValueError(f"{term} is already used by the core")
    g.add((prop, RDF.type, OWL.ObjectProperty))
    g.add((prop, RDFS.label, Literal("transport mode", lang="en")))
    g.add((prop, RDFS.domain, SKOS.Concept))
    g.add((prop, RDFS.range, SKOS.Concept))
    g.add((prop, SKOS.definition, Literal(PROPERTY_DEFINITION, lang="en")))
    cite(prop, PROPERTY_SOURCES)
    g.add((cls, RDF.type, OWL.Class))
    g.add((cls, RDFS.label, Literal("transport mode", lang="en")))
    g.add((cls, SKOS.definition, Literal(CLASS_DEFINITION, lang="en")))
    cite(cls, CLASS_SOURCES)
    g.add((scheme, RDF.type, SKOS.ConceptScheme))
    g.add((scheme, RDFS.label, Literal("transport modes", lang="en")))
    g.add((scheme, SKOS.definition, Literal(SCHEME_DEFINITION, lang="en")))
    g.add((scheme, SKOS.note, Literal(SCHEME_NOTE, lang="en")))
    cite(scheme, CLASS_SOURCES)
    for m in modes():
        v = value(m["slug"])
        if v in used:
            raise ValueError(f"{v} is already used by the core")
        g.add((v, RDF.type, SKOS.Concept))
        g.add((v, RDF.type, cls))
        g.add((v, SKOS.prefLabel, Literal(m["label"], lang="en")))
        for alt in filter(None, m["alt_labels"].split("|")):
            g.add((v, SKOS.altLabel, Literal(alt, lang="en")))
        g.add((v, SKOS.notation, Literal(m["notation"], datatype=XSD.string)))
        g.add((v, SKOS.definition, Literal(m["definition"], lang="en")))
        if m["scope_note"]:
            g.add((v, SKOS.scopeNote, Literal(m["scope_note"], lang="en")))
        g.add((v, SKOS.inScheme, scheme))
        g.add((v, SKOS.topConceptOf, scheme))
        g.add((scheme, SKOS.hasTopConcept, v))
        cite(v, m["sources"].split(";"))
    slugs = {m["slug"] for m in modes()}
    for r in placements():
        p = URIRef(d.NEW_PROC + r["process"])
        if p not in procs:
            raise ValueError(f"{r['process']} is not a process of the working core")
        if r["mode"] not in slugs:
            raise ValueError(f"{r['process']}: {r['mode']} is not a mode")
        g.add((p, prop, value(r["mode"])))
    return g


def build_shapes() -> rdflib.Graph:
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("shp", SHAPES_NS)
    g.bind("sh", SH)
    g.bind("skos", SKOS)

    def prop_shape(node, path, **kw):
        # A named property shape, so the file is written the same way every time (DSBP-DEC-0050).
        b = SHAPES_NS[f"{node.split('/')[-1]}-{path.split('#')[-1].split('/')[-1]}"]
        g.add((node, SH.property, b))
        g.add((b, SH.path, path))
        for k, v in kw.items():
            g.add((b, SH[k], v))

    mode_shape = SHAPES_NS.Mode
    g.add((mode_shape, RDF.type, SH.NodeShape))
    g.add((mode_shape, SH.targetObjectsOf, d.DSBP.transportMode))
    g.add((mode_shape, SH["class"], d.DSBP.TransportMode))
    values = rdflib.collection.Collection(g, SHAPES_NS["Mode-values"], [value(m["slug"]) for m in modes()])
    g.add((mode_shape, SH["in"], values.uri))
    g.add((mode_shape, SH.message, Literal("The transport mode of a process is one of the values of the transport "
                                           "modes code list.")))
    concept = SHAPES_NS.ModeConcept
    g.add((concept, RDF.type, SH.NodeShape))
    g.add((concept, SH.targetClass, d.DSBP.TransportMode))
    prop_shape(concept, SKOS.inScheme, hasValue=d.DSBP.TransportModes, minCount=Literal(1), maxCount=Literal(1),
               message=Literal("A transport mode is in the transport modes code list, and only there."))
    for p, dt in ((SKOS.prefLabel, RDF.langString), (SKOS.notation, XSD.string), (SKOS.definition, RDF.langString)):
        prop_shape(concept, p, datatype=dt, minCount=Literal(1), maxCount=Literal(1))
    placed = SHAPES_NS.PlacedProcess
    g.add((placed, RDF.type, SH.NodeShape))
    g.add((placed, SH.targetSubjectsOf, d.DSBP.transportMode))
    prop_shape(placed, SKOS.prefLabel, minCount=Literal(1),
               message=Literal("A process placed in a transport mode is a labelled process of the core."))
    prop_shape(placed, SKOS.broader, minCount=Literal(1),
               message=Literal("A process placed in a transport mode sits in the core's hierarchy."))
    return g


def manifest(module_text: bytes, shapes_text: bytes, triples: int) -> str:
    c = counts()
    data = {
        "module": MODULE,
        "version": "1.0.0",
        "release_candidate": True,
        "released": False,
        "ontology_iri": str(ONTOLOGY),
        "ontology_iri_status": "provisional: the release batch settles it with the core's own IRI, and changes the "
                               "module and the shapes prefix together",
        "requires": {"core": {"path": "ds_business_process/ontology/core/core.ttl",
                              "version": "the working core; no release yet, so no version or checksum to pin"}},
        "baseline": None,
        "baseline_note": "a new module with no predecessor in KPI Store 1.2, so it has no migration map",
        "decisions": [DECISION, PLACEMENT_DECISION],
        "questions": {},
        "evidence": f"{c['sources']} tier 1 sources (federal regulations read through eCFR, and the EIA's tables and "
                    f"glossary), {c['passages']} quoted passages in batch B46's evidence.csv",
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2) + "\n"


def historical_core() -> rdflib.Graph:
    path = HERE.parent / "B56-core-review-corrections/build_candidate.py"
    spec = importlib.util.spec_from_file_location("b56_transport_reference_core", path)
    batch = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(batch)
    return batch.build()[0]


def build() -> dict:
    module = build_module(historical_core())
    shapes = build_shapes()
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    return {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
            "manifest": manifest(module_text, shapes_text, len(module))}


def write(outputs: dict, paths: dict) -> None:
    for key, text in outputs.items():
        paths[key].parent.mkdir(parents=True, exist_ok=True)
        paths[key].write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out-dir", type=Path, required=True, help="directory for the historical B46 snapshot")
    a = ap.parse_args()
    paths = {k: a.out_dir / p.relative_to(DSBP_ROOT) for k, p in OUT.items()}
    write(build(), paths)
