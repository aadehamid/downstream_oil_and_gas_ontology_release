"""Batch B32: the party module brought across through the ontology skill's `references/new-module.md`
(DSBP-DEC-0107).

The script starts from 1.2's party release 2.1.0 (`business_architecture/ontology/releases/party/2.1.0/`, frozen and
guarded by check V1) and the wave-1 research's disposition of each of its 680 items (`research-dispositions.csv`, copied
from the research hand-back unchanged), and applies this batch's own decisions on top:

* `decisions.csv`: the final status, label, definition, scope note, parent and public sources of each item this batch
  decides differently from the research or changes; every other item takes the research's status, and an item the
  research held is excluded with a note that starts "held:" (the core's convention);
* `new-terms.csv`: the module's new terms, each with a public definition;
* `sources.csv`: the public sources the module cites, with `quotes.csv` holding the passage of each that supports a
  term, read on the access date.

It moves every kept term to https://w3id.org/ds-bp/ontology/ with its local path, the module segment dropped, as
batch B29 moved the lane module (DSBP-DEC-0102); re-points the 19 lifecycle-stage links to the processes' new IRIs in
the core's process map; drops every statement that names an excluded item; rewrites the citations that named 1.2's
working files or one company's filing; and writes the module's header under the new namespace with a neutral title.
The shapes are 1.2's, less those on excluded items, moved the same way.

It refuses a disposition row that is not a baseline item, a modified or relabeled research row this batch has not
decided, a lifecycle link on a process the core's map does not keep, a new IRI the core or the lane module already
uses, and a source key with no record.

It writes the module, its shapes and manifest under `../../ontology/party/`, the module's map, approved list and its
rows of the files map under `../../migration/`, the queries and answers of the questions it answers under
`../../regression/`, and its two must-be-empty queries under `negative-queries/`; its test fails when a written file
differs by one byte from a fresh run (DSBP-DEC-0050).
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
from rdflib import BNode, Literal, URIRef
from rdflib.collection import Collection
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0107"
REVIEW_DECISION = "DSBP-DEC-0136"
MODULE = "party"
OLD_NS = d.module_namespace(MODULE)
BASELINE = d.MODULE_BASELINES[MODULE]
BASELINE_SHAPES = BASELINE.parent / "shapes.ttl"
BASELINE_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
OLD_ONTOLOGY = URIRef(str(OLD_NS).rstrip("/"))
OLD_VERSION = URIRef(f"{OLD_NS}2.1.0")
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
OLD_SHAPES_NS = f"{OLD_NS}shapes/"
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
LANE = DSBP_ROOT / "ontology" / "lane" / "lane.ttl"
CORE_CITATIONS = {
    "B5-definitions": "vlo-10k",
    "B7-sources": "pmpa-2801",
}
MAP_COLUMNS = ["baseline_iri", "new_iri", "status", "note"]
FILE_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis"]
COUNT_COLUMNS = ["company_terms", "env_names", "old_ns_iris", "credential_like"]  # the full-file builder's

# The questions this module answers (V9) and the two that must return nothing, which V9 cannot hold.
QUESTIONS = {"19": ["q19-party-vs-account"], "20": ["q20-roles-one-party"],
             "21": ["q21a-roles-are-dated", "q21b-ship-to-is-a-site"], "22": ["q22-loading-authorized-party"],
             "23": ["q23-where-credit-sits"], "25": ["q25-measure-binding"]}
QUERIES = tuple(q for names in QUESTIONS.values() for q in names)
QUESTIONS.update({"24": ["q24a-one-party-many-roles"], "26": ["q26-one-role-per-order"]})
NEGATIVE = ("q21c-no-ship-to-role", "q24b-no-customer-class")

OUT = {"module": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}.ttl",
       "shapes": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}-shapes.ttl",
       "manifest": DSBP_ROOT / "ontology" / MODULE / "manifest.json",
       "map": DSBP_ROOT / "migration" / f"{MODULE}-term-map.csv",
       "approved": DSBP_ROOT / "migration" / f"{MODULE}-approved.txt",
       "files": DSBP_ROOT / "migration" / f"{MODULE}-files.csv",
       **{f"query:{q}": DSBP_ROOT / "regression" / "queries" / f"{q}.rq" for q in QUERIES},
       **{f"answer:{q}": DSBP_ROOT / "regression" / "answers" / f"{q}.csv" for q in QUERIES},
       **{f"negative:{q}": HERE / "negative-queries" / f"{q}.rq" for q in NEGATIVE}}

TITLE = "Downstream Oil and Gas Business Process Ontology: Party"
DESCRIPTION = ("The parties of downstream oil and gas business: persons and organizations, the dated roles they hold, "
               "such as buyer, seller, carrier, consignee, position holder, distributor and retailer, and their "
               "accounts, agreements, sites, brands, products and customer classes, with the customer lifecycle "
               "linked to the core's processes. Definitions only, never records. Generalized from the party module "
               "of KPI Store 1.2, which this module's notes call \"1.2\"; the migration map pairs each of its terms "
               "with its new IRI or the reason it left.")
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."
# Literals that named 1.2's working files or one company's filing: each rewritten in words with its date kept
# (generalization.md, rule 6), or dropped (None) where the module now cites a public source instead.
CITATIONS = {
    "ontology-playbook.md, Step 5; the decision of 2026-10-21": "1.2's ontology playbook, Step 5; the decision of 2026-10-21",
    "A role is a node, not a subclass of party: one party can hold many roles at once, each for its own period "
    "(ontology-playbook.md, Step 5).": "A role is a node, not a subclass of party: one party can hold many roles at "
                                     "once, each for its own period (1.2's ontology playbook, Step 5).",
    "MPC FY2025 Form 10-K, Item 1; business_architecture/reference/mpc/mpc-fy2025-10k-fact-sheet.md, section 4; the "
    "decision of 2026-10-23; the decision of 2026-10-23": "the decision of 2026-10-23",
    "MPC FY2025 Form 10-K, Item 1": None,
    "Named in MPC's FY2025 Form 10-K; the definition is written for this ontology (the decision of 2026-10-23).": None,
    "Source: PIDX Downstream Product Codes, document 04-101-15-45-2010, file PIDX_ProductCodes_10_20_2026.xlsx from "
    "https://pidx.org/standards/ (retrieved 2026-10-23). Its Families sheet is dated 2015-09-29, and PIDX's notice of "
    "2024-07-31 changed family S, so the letters are to be confirmed with PIDX (ontology/business-closeout.md, point "
    "5). © PIDX, Inc. 2023. Use of this copyrighted material is subject to the PIDX End User License Agreement "
    "available at www.pidx.org/license.":
        "Source: PIDX Downstream Product Codes, document 04-101-15-45-2010, from https://pidx.org/standards/ "
        "(retrieved 2026-10-23). Its Families sheet is dated 2015-09-29, and PIDX's notice of 2024-07-31 changed "
        "family S, so the letters are to be confirmed with PIDX. © PIDX, Inc. 2023. Use of this copyrighted material "
        "is subject to the PIDX End User License Agreement available at www.pidx.org/license.",
}
KINDS = {OWL.ObjectProperty: "property", OWL.DatatypeProperty: "property", OWL.Class: "class",
         SKOS.ConceptScheme: "code list", SKOS.Concept: "code-list value"}


# Inputs --------------------------------------------------------------------------------------------------------------

def read_csv(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_baseline() -> rdflib.Graph:
    return d.load(BASELINE)


def core_rows() -> list[dict]:
    return d.read_map(DSBP_ROOT / "migration" / "core-process-map.csv")


def dispositions() -> list[dict]:
    return read_csv(HERE / "research-dispositions.csv")


def decisions() -> dict[str, dict]:
    return {r["term"]: r for r in read_csv(HERE / "decisions.csv")}


def new_terms() -> list[dict]:
    return read_csv(HERE / "new-terms.csv")


def sources() -> dict[str, dict]:
    rows = {r["key"]: r for r in read_csv(HERE / "sources.csv")}
    for batch, key in CORE_CITATIONS.items():
        citations = read_csv(DSBP_ROOT / "batches" / batch / "sources.csv")
        rows[key] = next(row for row in citations if row["key"] == key)
    return rows


def old(term: str) -> URIRef:
    return URIRef(f"{OLD_NS}{term}")


def new(term: str) -> URIRef:
    return URIRef(f"{d.DSBP}{term}")


def local(iri: str) -> str:
    return iri[len(str(OLD_NS)):]


# The statuses ---------------------------------------------------------------------------------------------------------

# The research's notes point at its own working files and question numbers, which a reader of the map cannot open.
NOTE_REWRITES = (
    ("; held (H-8).", "."),
    ("(Global Partners, as recorded in project evidence)", "(Global Partners, in a filing the research recorded)"),
    ("One company only (project evidence);", "One company only, in a filing the research recorded;"),
    ("(project research, supply-trading.md, DSBP-P-000377 passages)", "(in the filing passages the research recorded for process DSBP-P-000377)"),
)


def plain_note(note: str) -> str:
    for a, b in NOTE_REWRITES:
        note = note.replace(a, b)
    return note


def term_rows(baseline: rdflib.Graph) -> list[dict]:
    """One map row per baseline term and source record, in the research's order of IRIs: the research's status, or this
    batch's decision where it has one. A held item is excluded with a note that starts "held:". The ontology header is
    not a term: it is on the approved list, as in batch B29."""
    terms = {str(t) for t in d.module_terms(baseline, OLD_NS)} | {str(s) for s in d.source_records(baseline)}
    decided = decisions()
    out, seen = [], set()
    for r in dispositions():
        iri = r["baseline_iri"]
        if iri == str(OLD_ONTOLOGY):
            continue
        if iri not in terms:
            raise ValueError(f"{iri}: a disposition row that is not a baseline term or source record")
        seen.add(iri)
        key = local(iri) if iri.startswith(str(OLD_NS)) else None
        dec = decided.get(key) if key else None
        if dec is not None:
            status, note = dec["status"], dec["note"]
        elif r["status"] == "held":
            status, note = "excluded", f"held: {r['reason']}"
        elif r["status"] in ("modified", "relabeled"):
            raise ValueError(f"{iri}: the research has it {r['status']}, and this batch has not decided it")
        else:
            status, note = r["status"], r["reason"]
        new_iri = d.moved_iri(iri) if status in d.KEEPS_IRI else ""
        out.append({"baseline_iri": iri, "new_iri": new_iri, "status": status, "note": plain_note(note)})
    missing = sorted(terms - seen)
    if missing:
        raise ValueError(f"baseline items with no disposition: {missing}")
    unknown = sorted(set(decided) - {local(r['baseline_iri']) for r in out if r["baseline_iri"].startswith(str(OLD_NS))})
    if unknown:
        raise ValueError(f"decisions on items that are not baseline terms: {unknown}")
    return sorted(out, key=lambda r: r["baseline_iri"])


def excluded(rows: list[dict]) -> set[URIRef]:
    return {URIRef(r["baseline_iri"]) for r in rows if r["status"] == "excluded"}


# The module -----------------------------------------------------------------------------------------------------------

def source_record(g: rdflib.Graph, row: dict) -> URIRef:
    src = URIRef(row["url"])
    g.add((src, RDF.type, DCTERMS.BibliographicResource))
    g.add((src, DCTERMS.title, Literal(row["title"], lang="en")))
    g.add((src, DCTERMS.publisher, Literal(row["publisher"], lang="en")))
    if row["version"]:
        g.add((src, DCTERMS.hasVersion, Literal(row["version"], lang="en")))
    if row["issued"]:
        g.add((src, DCTERMS.issued, Literal(row["issued"], datatype=XSD.date)))
    g.add((src, d.DSBP.accessDate, Literal(row["access_date"], datatype=XSD.date)))
    return src


def scheme_of(term: str) -> str:
    return term.rsplit("/", 1)[0]


def build_module(baseline: rdflib.Graph, rows: list[dict], core: rdflib.Graph) -> rdflib.Graph:
    gone = excluded(rows)
    procs = {r["baseline_iri"]: r for r in core_rows()}
    srcs = sources()
    used = {x for t in core for x in t if isinstance(x, URIRef)} | {x for t in d.load(LANE) for x in t
                                                                    if isinstance(x, URIRef)}
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("dcterms", DCTERMS)
    g.bind("skos", SKOS)

    def move(x):
        if isinstance(x, URIRef):
            if str(x).startswith(d.OLD_PROC):
                r = procs.get(str(x))
                if r is None or r["status"] not in d.KEEPS_IRI:
                    raise ValueError(f"{x}: a lifecycle stage is linked to it, but the core's map does not keep it")
                return URIRef(r["new_iri"])
            return d._same_predicate(x)
        if isinstance(x, Literal) and str(x) in CITATIONS:
            text = CITATIONS[str(x)]
            return None if text is None else Literal(text, lang=x.language)
        return x

    for s, p, o in baseline:
        if s in (OLD_ONTOLOGY, OLD_VERSION) or s in gone or p in gone or o in gone:
            continue  # the header is written below; an excluded item leaves with every statement naming it
        if s in d.source_records(baseline):
            continue
        triple = (move(s), move(p), move(o))
        if None not in triple:
            g.add(triple)
    for term, dec in sorted(decisions().items()):
        if dec["status"] == "excluded":
            continue
        apply_decision(g, baseline, term, dec, srcs)
    for t in new_terms():
        iri = new(t["term"])
        if iri in used or (iri, None, None) in g:
            raise ValueError(f"{t['term']}: its IRI is already used by the core, the lane module or this module")
        add_new_term(g, t, srcs)
    oeo = rdflib.Namespace("https://openenergyplatform.org/ontology/oeo/")
    lpg = oeo.OEO_00320011
    mapping_links = (
        ("Party", SKOS.closeMatch, URIRef("http://xmlns.com/foaf/0.1/Agent")),
        ("Person", SKOS.closeMatch, URIRef("http://xmlns.com/foaf/0.1/Person")),
        ("Organization", SKOS.closeMatch, URIRef("http://www.w3.org/ns/org#Organization")),
        ("product/butane", SKOS.broadMatch, lpg),
        ("product/propane", SKOS.broadMatch, lpg),
        ("product/blend-grade-gasoline", SKOS.broadMatch, oeo.OEO_00000286),
        ("product/gasoline", SKOS.closeMatch, oeo.OEO_00000286),
        ("product/heavy-fuel-oil", SKOS.broadMatch, oeo.OEO_00010316),
        ("product/jet-fuel", SKOS.closeMatch, oeo.OEO_00000245),
        ("product/kerosene", SKOS.broadMatch, oeo.OEO_00000246),
        ("product/no-2-fuel-oil", SKOS.closeMatch, oeo.OEO_00000211),
        ("product/reformulated-gasoline", SKOS.broadMatch, oeo.OEO_00000286),
        ("product/toluene", SKOS.broadMatch, oeo.OEO_00140159),
        ("product/ulsd", SKOS.broadMatch, oeo.OEO_00000181),
        ("product/xylene", SKOS.broadMatch, oeo.OEO_00140159),
    )
    for term, relation, target in mapping_links:
        subject = new(term)
        if (subject, relation, target) not in g:
            raise ValueError(f"{term}: expected the inherited mapping to {target}.")
        g.remove((subject, relation, target))
        g.add((subject, RDFS.seeAlso, target))
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))
    for key in CORE_CITATIONS.values():
        d.reuse_public_bibliography(g, core, URIRef(srcs[key]["url"]))
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        if term not in gone and d._same_predicate(term) in used:
            raise ValueError(f"{term}: its new IRI is already used by the core or the lane module")
    return g


def apply_decision(g: rdflib.Graph, baseline: rdflib.Graph, term: str, dec: dict, srcs: dict) -> None:
    s = new(term)
    concept = (old(term), SKOS.prefLabel, None) in baseline
    if dec["label"]:
        g.remove((s, SKOS.prefLabel if concept else RDFS.label, None))
        g.add((s, SKOS.prefLabel if concept else RDFS.label, Literal(dec["label"], lang="en")))
    if dec["alt_label"]:
        g.add((s, SKOS.altLabel, Literal(dec["alt_label"], lang="en")))
    if dec["definition"]:
        g.remove((s, SKOS.definition, None))
        g.add((s, SKOS.definition, Literal(dec["definition"], lang="en")))
    if dec["scope_note"]:
        g.remove((s, SKOS.scopeNote, None))
        if dec["scope_note"] != "-":
            g.add((s, SKOS.scopeNote, Literal(dec["scope_note"], lang="en")))
    if dec["broader"]:
        g.remove((s, SKOS.broader, None))
        if dec["broader"] == "-":
            g.add((s, SKOS.topConceptOf, new(scheme_of(term))))
            g.add((new(scheme_of(term)), SKOS.hasTopConcept, s))
        else:
            g.add((s, SKOS.broader, new(dec["broader"])))
    for key in filter(None, dec["sources"].split(";")):
        g.add((s, DCTERMS.source, source_record(g, srcs[key])))


def add_new_term(g: rdflib.Graph, t: dict, srcs: dict) -> None:
    s = new(t["term"])
    if t["kind"] == "property":
        g.add((s, RDF.type, OWL.ObjectProperty))
        g.add((s, RDFS.label, Literal(t["label"], lang="en")))
        g.add((s, RDFS.domain, new(t["domain"])))
        g.add((s, RDFS.range, new(t["range"])))
    else:
        scheme = new(scheme_of(t["term"]))
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, SKOS.prefLabel, Literal(t["label"], lang="en")))
        g.add((s, SKOS.inScheme, scheme))
        g.add((s, SKOS.notation, Literal(t["term"].rsplit("/", 1)[1])))
        if t["broader"]:
            g.add((s, SKOS.broader, new(t["broader"])))
        else:
            g.add((s, SKOS.topConceptOf, scheme))
            g.add((scheme, SKOS.hasTopConcept, s))
    g.add((s, SKOS.definition, Literal(t["definition"], lang="en")))
    if t["scope_note"]:
        g.add((s, SKOS.scopeNote, Literal(t["scope_note"], lang="en")))
    for key in filter(None, t["sources"].split(";")):
        g.add((s, DCTERMS.source, source_record(g, srcs[key])))


# The shapes -----------------------------------------------------------------------------------------------------------

def build_shapes(rows: list[dict], module: rdflib.Graph) -> rdflib.Graph:
    """1.2's shapes, less every shape and property shape that names an excluded item, each at its new IRI, reading the
    moved terms and the processes' new IRIs. The SPARQL strings read the new namespace."""
    old_shapes = d.load(BASELINE_SHAPES)
    # governedBy is renamed, not dropped: its shape moves to worksUnderAgreement (decision pack 2, TECH-Q-5).
    gone = (excluded(rows) - {old("governedBy")}) | {old("managedUnder"), old("line-of-business")}
    procs = {r["baseline_iri"]: r["new_iri"] for r in core_rows()}

    def names_gone(node, seen=()) -> bool:
        for p, o in old_shapes.predicate_objects(node):
            if p in gone or o in gone:
                return True
            if isinstance(o, rdflib.BNode) and o not in seen and names_gone(o, seen + (node,)):
                return True
        return False

    shapes = sorted(set(old_shapes.subjects(RDF.type, SH.NodeShape)), key=str)
    kept = [s for s in shapes if not names_gone_shape(old_shapes, s, gone)]

    def move(x):
        if isinstance(x, URIRef):
            if str(x).startswith(OLD_SHAPES_NS):
                return SHAPES_NS[str(x)[len(OLD_SHAPES_NS):]]
            if x == old("governedBy"):
                return new("worksUnderAgreement")
            if str(x) in procs:
                return URIRef(procs[str(x)])
            return d._same_predicate(x)
        if isinstance(x, Literal):
            text = str(x)
            for a, b in procs.items():
                text = text.replace(a, b)
            text = text.replace("party:stageProcess|party:stageSystem|party:correspondsTo", "dsbp:stageProcess")
            text = text.replace("^https://w3id.org/mpc/ontology/process/", f"^{d.NEW_PROC}DSBP-P-")
            text = text.replace(str(OLD_NS), str(d.DSBP))
            text = text.replace("A customer class assignment names one of the four groups, not a class.",
                                "A customer class assignment names a class, never one of the two sales-type groupings.")
            if text == "party" and x.datatype is None:
                text = "dsbp"
            return Literal(text, lang=x.language, datatype=x.datatype)
        return x

    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("shp", SHAPES_NS)
    g.bind("sh", SH)

    def copy(node, seen=()):
        for p, o in old_shapes.predicate_objects(node):
            if p == SH.property and isinstance(o, rdflib.BNode) and names_gone(o):
                continue
            g.add((move(node), move(p), move(o)))
            if isinstance(o, rdflib.BNode) and o not in seen:
                copy(o, seen + (node,))

    for s in kept:
        copy(s)
    plain_targets(g)  # 1.2's prefix declaration served only the SPARQL targets, so it is not copied
    for property_shape in g.subjects(SH.path, SKOS.inScheme):
        scheme = g.value(property_shape, SH.hasValue, any=False)
        if scheme is None or (scheme, RDF.type, SKOS.ConceptScheme) not in module:
            continue
        members = {term for term in module.subjects(SKOS.inScheme, scheme)
                   if (term, RDF.type, SKOS.Concept) in module}
        for shape in g.subjects(SH.property, property_shape):
            allowed = sorted(term for term in members if shape != SHAPES_NS.InCustomerClass
                             or (term, SKOS.broader, None) in module)
            if not allowed:
                raise ValueError(f"Governed Party code list has no allowed concepts: {scheme}")
            head = BNode()
            Collection(g, head, allowed)
            g.add((shape, SH["in"], head))

            # Apply value constraints whenever a property names the value, even if
            # the record's author omitted the property's domain type.
            users = set(g.subjects(SH.node, shape))
            for type_iri in g.objects(shape, SH.targetClass):
                users.update(g.subjects(SH["class"], type_iri))
            for user in users:
                path = g.value(user, SH.path, any=False)
                if isinstance(path, URIRef):
                    g.add((shape, SH.targetObjectsOf, path))
    return g


def plain_targets(g: rdflib.Graph) -> None:
    """1.2 aims each decided-stage shape with a SPARQL target, which is advanced SHACL: the shared check runs core
    SHACL only, so those shapes never fired. Each one names a single stage, so it becomes a plain sh:targetNode."""
    for shape, target in list(g.subject_objects(SH.target)):
        if (target, RDF.type, SH.SPARQLTarget) not in g:
            continue
        found = re.search(r"FILTER \(\?this = <([^>]+)>\)", str(g.value(target, SH.select)))
        if not found:
            raise SystemExit(f"{shape}: a SPARQL target this build cannot make plain")
        for t in list(g.triples((target, None, None))):
            g.remove(t)
        g.remove((shape, SH.target, target))
        g.add((shape, SH.targetNode, URIRef(found.group(1))))


def names_gone_shape(shapes: rdflib.Graph, shape: URIRef, gone: set) -> bool:
    """A node shape leaves when it targets an excluded class or property, or when it constrains only excluded items."""
    for p in (SH.targetClass, SH.targetSubjectsOf):
        if any(o in gone for o in shapes.objects(shape, p)):
            return True
    name = str(shape).rsplit("/", 1)[1]
    return name.startswith("Decided-system-stage-") or name in {"StageCorrespondence", "InLineOfBusiness",
                                                                "InAttributeCategory", "InSharedAttribute",
                                                                "InSourcingKind", "InSystemTier"}


# The map, approved list and files map ---------------------------------------------------------------------------------

def approved(baseline: rdflib.Graph, module: rdflib.Graph, rows: list[dict]) -> list[str]:
    """What check V3 sees change, as it reads the two graphs: each named subject whose statements differ once its IRIs
    are moved. A term or source record the map excludes, and the module removes, is approved by its map row and is
    not listed: under the new namespace it would read as a reference term (decision pack 8, Part 8, under
    DSBP-DEC-0104). Nor is 1.2's ontology header, whose removal check V3 also approves by the map, so the list names
    no 1.2 IRI (the stack check, minor 2). The batch test checks that each item has a reason."""
    before, after = d._others(baseline, {}, frozenset()), d._others(module, {}, frozenset())
    gone = {d.moved_iri(x) for x in d.map_approved_removals(rows, d.module_namespace(MODULE))}
    items = set()
    for s in set(before) | set(after):
        if before.get(s, set()) != after.get(s, set()) and not (str(s) in gone and not after.get(s)):
            items.add(str(s))
    return sorted(items)


def file_rows() -> list[dict]:
    """The party rows of the files map, in the columns of the full files map's draft (wave 1): each of 1.2's files about
    the party module and its competency questions, with what batch B32 built for it. A file whose content the module
    now holds is superseded, with the module file as its successor; a file of one company's systems is excluded; the
    release history is excluded by the owner's card of 2026-12-02 ("Exclude, note the predecessor")."""
    ba = "business_architecture/ontology"
    party = "ds_business_process/ontology/party"
    batch = "ds_business_process/batches/B32-party-module"
    built = f"{DECISION} (built by batch B32)"
    fixture = f"{DECISION}; checked by Party SHACL and question 24a"
    later = f"{DECISION}; not built by batch B32: written with the module's first release (Step 10)"
    guide = f"{DECISION}; module guide rendered by scripts/build_docs_html.py"
    history = "owner card of 2026-12-02, \"Exclude, note the predecessor\" (HC-3)"
    company = f"{DECISION}; one company's customer systems, which leave the reference ontology (DSBP-DEC-0006)"
    rows = [
        (f"{ba}/party/README.html", "migrate-generalized", "rebuilt", f"{party}/README.html",
         "the module's guide, regenerated from the Markdown", guide),
        (f"{ba}/party/README.md", "migrate-generalized", "generalized", f"{party}/README.md", "the module's guide", guide),
        (f"{ba}/party/build_party.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module from 1.2's release", built),
        (f"{ba}/party/test_party.py", "superseded", "excluded", f"{batch}/test_b32_party_module.py",
         "the batch test checks the module's terms, map, shapes and questions", built),
        (f"{ba}/party/test_party_lifecycle.py", "superseded", "excluded", f"{batch}/test_b32_party_module.py",
         "the batch test checks the lifecycle stages' links", built),
        (f"{ba}/party/shapes.ttl", "superseded", "excluded", f"{party}/party-shapes.ttl",
         "the shapes the module keeps, in the module's shapes file", built),
        (f"{ba}/party/examples.ttl", "migrate-generalized", "generalized", f"{party}/examples.ttl",
         "five synthetic multi-role organizations, checked with competency question 24a", fixture),
    ]
    for name, reason in (("vocabulary.ttl", "its classes and properties are in the module"),
                         ("code-lists.ttl", "its code lists are in the module"),
                         ("code-lists.csv", "its code-list values are in the module"),
                         ("code-list-mappings.csv", "its mappings are in the module"),
                         ("lifecycle.ttl", "its lifecycle stages are in the module"),
                         ("lifecycle.csv", "its lifecycle stages and links are in the module"),
                         ("pidx-families.csv", "its PIDX product families are in the module"),
                         ("product-mappings.csv", "its products' mappings are in the module")):
        rows.append((f"{ba}/party/{name}", "superseded", "excluded", f"{party}/party.ttl", reason, built))
    for name, reason in (("attributes.csv", "the attributes of one company's customer systems"),
                         ("customer-sources.csv", "where customers start in one company's systems"),
                         ("data-flows.csv", "the data flows between one company's customer systems"),
                         ("definitions.csv", "the definitions of one company's customer systems"),
                         ("systems.csv", "one company's customer systems"),
                         ("systems.ttl", "one company's customer systems, as Turtle"),
                         ("test_party_systems.py", "tests only one company's customer systems"),
                         ("change-notes.csv", "corrections to one company's customer systems and flows")):
        rows.append((f"{ba}/party/{name}", "exclude", "excluded", "", reason, company))
    q = "ds_business_process/regression/queries"
    for name in QUERIES:
        rows.append((f"{ba}/regression/queries/{name}.rq", "migrate-generalized", "generalized", f"{q}/{name}.rq",
                     "the new prefix; its answer is recorded for check V9", built))
    for name in NEGATIVE:
        rows.append((f"{ba}/regression/queries/{name}.rq", "migrate-generalized", "generalized",
                     f"{batch}/negative-queries/{name}.rq",
                     "a question whose answer must be empty, which check V9 cannot hold; the batch test runs it",
                     built))
    rows += [
        (f"{ba}/regression/queries/q20b-real-parties-both-ways.rq", "exclude", "excluded", "",
         "reads one company's own parties, which belong to a company layer", f"{DECISION}; GOAL.md, the company layer "
                                                                              "is out of scope"),
        (f"{ba}/regression/queries/q24a-one-party-many-roles.rq", "migrate-generalized", "generalized",
         f"{q}/q24a-one-party-many-roles.rq", "uses the synthetic organizations of the module's examples", fixture),
        (f"{ba}/regression/queries/q26-one-role-per-order.rq", "migrate-generalized", "generalized",
         f"{q}/q26-one-role-per-order.rq", "requires one explicit Party role of the requested type on an order",
         f"{DECISION}; verified on Party fixtures with missing and ambiguous roles"),
    ]
    for name, target, reason in (("party.ttl", f"{party}/party.ttl", "the baseline of the module"),
                                 ("shapes.ttl", f"{party}/party-shapes.ttl", "the shapes the module keeps"),
                                 ("manifest.json", f"{party}/manifest.json", "the candidate's manifest")):
        rows.append((f"{ba}/releases/party/2.1.0/{name}", "migrate-generalized", "rebuilt", target, reason, built))
    for name, reason in (("CHANGELOG.md", "the package's change log, written by the module's first release; it opens "
                                          "with one line naming 1.2's party 2.1.0 and the migration map"),
                         ("catalog.ttl", "the package's catalog record, written by the module's first release"),
                         ("party.jsonld", "the package's JSON-LD, written by the module's first release")):
        rows.append((f"{ba}/releases/party/2.1.0/{name}", "migrate-generalized", "rebuilt", f"{party}/{name}", reason,
                     later))
    rows.append((f"{ba}/releases/party/CHANGELOG.md", "superseded", "excluded", "",
                 "1.2's cumulative change log of the module; release history", history))
    for name in ("CHANGELOG.md", "catalog.ttl", "manifest.json", "party.jsonld", "party.ttl", "shapes.ttl"):
        rows.append((f"{ba}/releases/previous/party/2.0.0/{name}", "superseded", "excluded", "",
                     "1.2's earlier party release, which release 2.1.0 superseded; release history", history))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


# The questions --------------------------------------------------------------------------------------------------------

# q23's second clause read the credit roll-up relationship type, which is held; the migrated query reads the account.
Q23_OLD = ("SELECT ?credit ?rollup WHERE {\n"
           "  party:creditTerms rdfs:domain party:CustomerAccount ; skos:definition ?credit .\n"
           "  <https://w3id.org/mpc/ontology/modules/party/relationship-type/credit-roll-up> skos:definition ?rollup .\n"
           "}")
Q23_NEW = ("SELECT ?credit WHERE {\n"
           "  party:creditTerms rdfs:domain party:CustomerAccount ; skos:definition ?credit .\n"
           "}")
Q23_COMMENT = ("(on the account; a credit roll-up relationship counts one role's exposure under another's)",
               "(on the account; the credit roll-up relationship type is held, so the query reads the account only)")


def migrated_query(name: str) -> str:
    text = (BASELINE_QUERIES / f"{name}.rq").read_text(encoding="utf-8")
    if name == "q23-where-credit-sits":
        for a, b in (Q23_COMMENT, (Q23_OLD, Q23_NEW)):
            if text.count(a) != 1:
                raise ValueError(f"{name}: expected one {a[:40]!r}")
            text = text.replace(a, b)
    if name == "q21c-no-ship-to-role":
        # The throughput holder is now the Shipper (decision pack 2, ORG-S-5), whose label holds "ship": the query
        # looks for a ship-to role, not any label with "ship" in it.
        a = 'FILTER(CONTAINS(LCASE(STR(?label)), "ship"))'
        if text.count(a) != 1:
            raise ValueError(f"{name}: expected one {a!r}")
        text = text.replace(a, 'FILTER(REGEX(LCASE(STR(?label)), "ship[- ]?to"))')
    text = text.replace(str(OLD_NS), str(d.DSBP))
    head = f"PREFIX party: <{d.DSBP}>"
    if text.count(head) not in (0, 1):
        raise ValueError(f"{name}: more than one party prefix line")
    text = text.replace(head, f"PREFIX dsbp: <{d.DSBP}>")
    return re.sub(r"(?<![?\w])party:", "dsbp:", text)


def answers(graph: rdflib.Graph, name: str, query: str) -> str:
    """The migrated query run on the module and the working core: the answer V9 expects. The batch test checks it
    against the baseline's answer, moved through the maps, with each difference the batch makes named."""
    names, got = d.answer_rows(graph, query)
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(names)
    w.writerows(sorted(got))
    return buf.getvalue()


# The manifest and the outputs -----------------------------------------------------------------------------------------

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
        "baseline": {"module": MODULE, "version": "2.1.0",
                     "path": "business_architecture/ontology/releases/party/2.1.0/party.ttl"},
        "decisions": [DECISION, REVIEW_DECISION, "DSBP-DEC-0162", "DSBP-DEC-0279", "DSBP-DEC-0282", "DSBP-DEC-0287", "DSBP-DEC-0289"],
        "questions": QUESTIONS,
        "evidence": "each new or changed definition cites a public source: a standard code list (UN/EDIFACT through "
                    "GS1), a regulation (IRS, EPA), a statute (the Petroleum Marketing Practices Act), EIA's glossary, "
                    "FIBO or the OECD Competition Committee's road fuel report, or three independent companies for the cardlock",
        "quotations": "the passages each term cites are in batch B32's quotes.csv, which stays out of the package: "
                      "they are the sources' text, quoted for citation, not CC BY 4.0",
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def build() -> dict:
    """Every output, as the text written to its path."""
    baseline, core = load_baseline(), d.load(d.WORKING_CORE)
    rows = term_rows(baseline)
    module = build_module(baseline, rows, core)
    shapes = build_shapes(rows, module)
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    out = {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
           "manifest": manifest(module_text, shapes_text, len(module))}
    for key, data, cols in (("map", rows, MAP_COLUMNS), ("files", file_rows(), FILE_COLUMNS + COUNT_COLUMNS)):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        out[key] = buf.getvalue()
    out["approved"] = "".join(f"{x}\n" for x in approved(baseline, module, rows))
    graph = module + core
    for q in QUERIES:
        out[f"query:{q}"] = migrated_query(q)
        out[f"answer:{q}"] = answers(graph, q, out[f"query:{q}"])
    for q in NEGATIVE:
        out[f"negative:{q}"] = migrated_query(q)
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
