"""Batch B30: the system module, brought across through the ontology skill's `references/new-module.md`
(DSBP-DEC-0105).

Decision pack 1, decision 3 (decided by the stand-in under DSBP-DEC-0104) sets the shape: one `System` class with no
members in the reference layer; a list of system capabilities aligned to ISA-95's levels, each entering only with a
public source for its definition; off-the-shelf products only as labelled examples, each cited to its vendor's page;
a system-kind list without "document"; and capability-to-process links rebuilt only where a public source ties the
capability to the process's work. So the script starts from 1.2's system release 1.5.0
(`business_architecture/ontology/releases/system/1.5.0/`, frozen and guarded by check V1) and:

* keeps the class `System`, the code list `SystemKind`, the property `systemKind` and the kinds application and
  office tool, each moved to https://w3id.org/ds-bp/ontology/ with its local path, the module segment dropped
  (DSBP-DEC-0091), except that the kinds' bare `kind/` becomes `system-kind/`, renamed by meaning (TECH-Q-5, rule 4;
  decision pack 7, TECH-S-1, decided by the stand-in under DSBP-DEC-0104). The class, the code list and the property
  get new definitions, each with a public source; the two kinds are otherwise unchanged;
* excludes the 49 systems (16 off-the-shelf products, 28 company-built or internal systems and 5 working documents),
  the code list of systems, the kind "document", `supports`, `namedBy` and the 1.2 source records that are internal
  or that only supported a system that leaves; two vendor records move to their public pages, since the products
  they describe stay as examples;
* adds the class `SystemCapability`, its code list `SystemCapabilities`, Levels 2, 3 and 4 of the ISA-95 model (of
  its five, as ISA's overview describes them) to group the capabilities that page places there, 8 capabilities whose
  definitions rest on passages in `quotes.csv`, the property
  `systemCapability` (a company's system to a capability) and the property `capabilityUsedIn` (a capability to a
  process of the core), with the 4 links in `links.csv`, each on a passage that ties the capability to the process;
* gives 2 capabilities an off-the-shelf product as `skos:example`, each the vendor's page, never a `dcterms:source`;
* writes new shapes, the competency question 6 queries (rewritten for capabilities) and a query for question 69, with
  the answers that `links.csv` and the examples give.

The script refuses a link to a process the core's map does not keep, a capability whose quotation names a source the
capability does not cite, and a term whose new IRI the core or another built module already declares.

It writes the module, its shapes, manifest and change log under `../../ontology/system/`, the module's map, approved
list and its rows of the files map under `../../migration/`, and the queries and answers under `../../regression/`;
its test fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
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

DECISION = "DSBP-DEC-0105"
REVIEW_DECISION = "DSBP-DEC-0136"
MODULE = "system"
OLD_NS = d.module_namespace(MODULE)
BASELINE = d.MODULE_BASELINES[MODULE]
OLD_ONTOLOGY = URIRef(str(OLD_NS).rstrip("/"))
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
DSBP = d.DSBP
CAP = f"{DSBP}system-capability/"
QUERIES = ("q06a-systems-for-process", "q06b-processes-for-system", "q69-capability-examples")
QUESTIONS = {"6": ["q06a-systems-for-process", "q06b-processes-for-system"], "69": ["q69-capability-examples"]}
MAP_COLUMNS = ["baseline_iri", "new_iri", "status", "note"]
FILE_COLUMNS = ["path", "disposition", "kind", "target_path", "reason", "basis"]
COUNT_COLUMNS = ["company_terms", "env_names", "old_ns_iris", "credential_like"]  # the full-file builder's

OUT = {"module": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}.ttl",
       "shapes": DSBP_ROOT / "ontology" / MODULE / f"{MODULE}-shapes.ttl",
       "manifest": DSBP_ROOT / "ontology" / MODULE / "manifest.json",
       "changelog": DSBP_ROOT / "ontology" / MODULE / "CHANGELOG.md",
       "map": DSBP_ROOT / "migration" / f"{MODULE}-term-map.csv",
       "approved": DSBP_ROOT / "migration" / f"{MODULE}-approved.txt",
       "files": DSBP_ROOT / "migration" / f"{MODULE}-files.csv",
       **{f"query:{q}": DSBP_ROOT / "regression" / "queries" / f"{q}.rq" for q in QUERIES},
       **{f"answer:{q}": DSBP_ROOT / "regression" / "answers" / f"{q}.csv" for q in QUERIES}}

TITLE = "Downstream Oil and Gas Business Process Ontology: System"
DESCRIPTION = ("The class of systems a company runs, with no members in this reference layer, the kinds of system, and "
               "the code list of system capabilities: kinds of work a system does, named without a product, some "
               "grouped under the ISA-95 level a source places them at, some linked to the processes of the core a "
               "public source ties them to, and some with an off-the-shelf product as a labelled example. Generalized from the "
               "system module of KPI Store 1.2, which this module's notes call \"1.2\"; the migration map pairs each "
               "of its terms with its new IRI or the reason it was excluded.")
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."

# The terms 1.2's module had that stay, by their 1.2 local paths. Each kept term's new IRI is its old local path under
# the new namespace, but the kinds' `kind/` becomes `system-kind/` (dsbp_checks.RENAMED_PATHS; decision pack 7).
KEPT = {"System": "modified", "SystemKind": "modified", "systemKind": "modified",
        "kind/application": "retained", "kind/office-tool": "retained"}
# The two kinds' new IRIs: `system-kind/`, not 1.2's bare `kind/`, which two other 1.2 modules also use (TECH-Q-5,
# rule 4; decision pack 7, TECH-S-1).
RENAMED = d.RENAMED_PATHS[("system", "kind/")]
KINDS = (DSBP[f"{RENAMED}application"], DSBP[f"{RENAMED}office-tool"])

# New or changed definitions of the module's structural terms: (label, definition, source keys).
STRUCTURAL = {
    "System": ("system",
               "A discrete set of information resources organized for the collection, processing, maintenance, use, "
               "sharing, dissemination or disposition of information, industrial and process control systems "
               "included. The reference layer has no members: a company adds its own systems in its own layer, each "
               "typed by its kind and by the capabilities it provides.",
               ["nist-information-system"]),
    "SystemKind": ("system kind",
                   "The kinds of system a company records in its own layer: an application or an office tool.",
                   ["archimate-3-2-secondary"]),
    "systemKind": ("system kind",
                   "The kind of a system, from the system-kind code list: an application or an office tool.",
                   ["archimate-3-2-secondary"]),
    "SystemCapability": ("system capability",
                         "A kind of work that a system does, named by the activity and not by any product or "
                         "technology, such as process control or laboratory informatics. A system may have "
                         "several capabilities. Off-the-shelf products appear only as labelled examples.",
                         ["isa-95-overview", "archimate-3-2-secondary"]),
    "SystemCapabilities": ("system capabilities",
                           "The code list of system capabilities, with Levels 2, 3 and 4 of the ISA-95 model, as "
                           "ISA's overview of the standard describes them, that group some of them. A capability "
                           "sits under a level only where a cited source places it there; the others are top "
                           "concepts.",
                           ["isa-95-overview"]),
    "systemCapability": ("system capability",
                         "A capability that the system provides, from the system-capability code list. Used in a "
                         "company layer, where a company records its own systems.",
                         ["archimate-3-2-secondary"]),
    "capabilityUsedIn": ("capability used in",
                         "A process of the core in whose work a system with the capability is used, as a cited public "
                         "source ties the capability to that work. The link states a typical use that the source "
                         "supports, not that every company uses the capability there; a process's children do not "
                         "inherit it.",
                         ["archimate-3-2-secondary"]),
}

# The structural terms pack 1, decision 3 keeps whose only source is the secondary copy of ArchiMate 3.2 (tier 3):
# kept by that decision, with a tier 1 source owed (the independent review of B30, round 1).
SOURCE_OWED = {"SystemKind", "systemKind", "systemCapability", "capabilityUsedIn"}

# Levels 2, 3 and 4 of the ISA-95 model's five, as ISA's overview page describes them, that group capabilities: (slug, label, notation, definition, sources).
LEVELS = [
    ("isa-95-level-2", "Monitoring and supervising control (ISA-95 Level 2)", "isa-95-level-2",
     "The level of the ISA-95 model, as ISA's overview of the standard describes it, of the monitoring and "
     "supervising of physical processes, through programmable logic controllers (PLCs), distributed control systems "
     "(DCSs) and other control devices.", ["isa-95-overview"]),
    ("isa-95-level-3", "Manufacturing operations management (ISA-95 Level 3)", "isa-95-level-3",
     "The level of the ISA-95 model, as ISA's overview of the standard describes it, of the systems that manage "
     "manufacturing operations, such as manufacturing execution systems (MES).", ["isa-95-overview"]),
    ("isa-95-level-4", "Business planning and logistics (ISA-95 Level 4)", "isa-95-level-4",
     "The level of the ISA-95 model, as ISA's overview of the standard describes it, of all the activities related "
     "to running a business, which the overview says includes enterprise resource planning (ERP) systems.",
     ["isa-95-overview"]),
]

# The capabilities: (slug, label, alt label or None, level slug or None, definition, sources).
CAPABILITIES = [
    ("process-control", "Process control", None, "isa-95-level-2",
     "Monitors and supervises physical processes through programmable logic controllers (PLCs), distributed control "
     "systems (DCSs) and other control devices. In a distributed control system, control is achieved by intelligence "
     "distributed about the process, rather than by a single central unit.", ["isa-95-overview", "nist-dcs"]),
    ("supervisory-control-and-data-acquisition", "Supervisory control and data acquisition", "SCADA",
     None,
     "Gathers and processes data and applies operational controls over long distances, as on pipeline systems.",
     ["nist-scada", "ecfr-49-195-446-2026-11-01"]),
    ("manufacturing-execution", "Manufacturing execution", "MES", "isa-95-level-3",
     "Manages manufacturing operations, as manufacturing execution systems (MES) do at Level 3 of the ISA-95 model, "
     "as ISA's overview of the standard describes it.",
     ["isa-95-overview"]),
    ("data-historian", "Data historian", None, None,
     "Stores data in a centralized database that supports data analysis using statistical process control "
     "techniques.", ["nist-data-historian"]),
    ("laboratory-informatics", "Laboratory informatics", None, None,
     "Collects, stores, processes, analyzes, reports and archives the data and information of a laboratory and its "
     "supporting processes. Laboratory information management systems (LIMS) are among its primary tools.",
     ["astm-e1578-18"]),
    ("terminal-automation", "Terminal loading automation", None, None,
     "Automates loading rack operations at a terminal and records the delivery and its measurements.",
     ["cdfa-ctep-5521-07"]),
    ("sanctions-screening", "Sanctions screening", None, None,
     "Checks the names of customers and other parties, by software, against government sanctions lists, such as "
     "the list of Specially Designated Nationals (SDN) that the U.S. Treasury publishes in formats a database can "
     "load, so that a possible match is researched further.", ["ofac-sdn-faqs"]),
    ("retail-point-of-sale", "Retail point of sale and back office", None, None,
     "Enables and records the sales transactions between a retail site and its customers, on the forecourt and in "
     "the store, and, through the back office, configures the point of sale and reports sales, fuel inventory and "
     "methods of payment at the site.", ["conexxus-pos-back-office"]),
]

# Off-the-shelf products as labelled examples: capability slug, source key, product name (DSBP-DEC-0034).
EXAMPLES = [("data-historian", "aveva-pi-system", "AVEVA PI System"),
            ("sanctions-screening", "lexisnexis-bridger-insight-xg", "LexisNexis Bridger Insight XG")]

# 1.2's vendor records that move to their public pages, because their products stay as examples.
SOURCE_MOVES = {"vendor-aveva-pi-system": "aveva-pi-system",
                "vendor-lexisnexis-bridger-insight-xg": "lexisnexis-bridger-insight-xg"}

# Why each of 1.2's 49 systems leaves (pack 1, decision 3; the technical research's dispositions).
PRODUCTS = {"aps": "refinery-scheduling", "bridger-insight": "sanctions-screening", "databricks": "data-platform",
            "hyperion": "financial-planning", "information-steward": "data-quality-management",
            "ms-excel": "office-tool", "ms-outlook": "office-tool", "ms-powerpoint": "office-tool",
            "ms-teams": "office-tool", "pi": "data-historian", "profisee": "master-data-management",
            "rightangle": "energy-trading-and-risk-management", "salesforce": "customer-relationship-management",
            "sap": "enterprise-resource-planning", "sap-mdg": "master-data-management",
            "sirion": "contract-lifecycle-management"}


def read_csv(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def sources() -> dict[str, dict]:
    return {r["key"]: r for r in read_csv("sources.csv")}


def cap(slug: str) -> URIRef:
    return URIRef(CAP + slug)


def held_slugs() -> set[str]:
    return {r["capability"] for r in read_csv("held.csv")}


def new_iri(term) -> URIRef:
    return d._same_predicate(term)


def old(local: str) -> URIRef:
    return OLD_NS[local]


def add_source(g: rdflib.Graph, key: str) -> URIRef:
    r = sources()[key]
    s = URIRef(r["url"])
    g.add((s, RDF.type, DCTERMS.BibliographicResource))
    g.add((s, DCTERMS.title, Literal(r["title"], lang="en")))
    g.add((s, DCTERMS.publisher, Literal(r["publisher"], lang="en")))
    if r["version"]:
        g.add((s, DCTERMS.hasVersion, Literal(r["version"], lang="en")))
    if r["issued"]:
        g.add((s, DCTERMS.issued, Literal(r["issued"], datatype=XSD.date)))
    g.add((s, DSBP.accessDate, Literal(r["access_date"], datatype=XSD.date)))
    return s


def links() -> list[dict]:
    return read_csv("links.csv")


def check_inputs(core: rdflib.Graph, rows: list[dict]) -> None:
    """Refuse a link to a process that is not in the working core or that the core's map does not keep (a process a
    later core batch added, such as DSBP-P-000714 Retail, has no map row), a capability or link whose quotation names a source
    it does not cite, a held capability in the module, a definition with no tier 1 source (outside SOURCE_OWED) and a
    vendor page behind a definition."""
    kept = {r["new_iri"] for r in rows if r["status"] in d.KEEPS_IRI}
    mapped = {r["new_iri"] for r in rows if r.get("new_iri")}
    procs = d.processes(core)
    cited = {slug: set(keys) for slug, *_, keys in CAPABILITIES}
    cited |= {slug: set(keys) for slug, *_, keys in LEVELS}
    cited |= {name: set(keys) for name, (_, _, keys) in STRUCTURAL.items()}
    for q in read_csv("quotes.csv"):
        if q["source"] not in cited.get(q["term"], set()):
            raise ValueError(f"{q['term']}: its quotation names {q['source']}, which it does not cite")
    for term, keys in cited.items():
        if not any(q["term"] == term and q["source"] in keys for q in read_csv("quotes.csv")):
            raise ValueError(f"{term}: no quotation from a source it cites")
        tiers = {sources()[k]["tier"] for k in keys}
        if "vendor example only" in tiers:
            raise ValueError(f"{term}: cites a vendor page, which supports an example only")
        if term in SOURCE_OWED:
            if tiers != {"3"}:
                raise ValueError(f"{term}: kept with a source owed, so it cites the tier 3 copy only; sourced now, "
                                 f"take it out of SOURCE_OWED")
        elif "1" not in tiers:
            raise ValueError(f"{term}: cites no tier 1 source")
    for link in links():
        p = URIRef(d.NEW_PROC + link["process"])
        if p not in procs or (str(p) not in kept and str(p) in mapped):
            raise ValueError(f"{link['process']}: not a process of the working core that the core's map keeps")
        if link["source"] not in cited[link["capability"]]:
            raise ValueError(f"{link['capability']}: its link cites {link['source']}, which the capability does not")
    slugs = {slug for slug, *_ in CAPABILITIES}
    if slugs & held_slugs():
        raise ValueError(f"held capabilities in the module: {sorted(slugs & held_slugs())}")


def declared_elsewhere() -> set[URIRef]:
    """Every IRI the core or another built module declares (gives a type to), so that this module declares none of
    them again (the naming rule, TECH-Q-5)."""
    out = set()
    for path in sorted((DSBP_ROOT / "ontology").glob("*/*.ttl")):
        if path.parent.name == MODULE or path.name.endswith("-shapes.ttl"):
            continue
        g = d.load(path)
        out |= {s for s in g.subjects(RDF.type, None) if isinstance(s, URIRef)}
    return out


def build_module(baseline: rdflib.Graph, core: rdflib.Graph, rows: list[dict]) -> rdflib.Graph:
    check_inputs(core, rows)
    g = rdflib.Graph()
    g.bind("dsbp", DSBP)
    g.bind("dcterms", DCTERMS)
    g.bind("skos", SKOS)
    g.bind("cap", rdflib.Namespace(CAP))
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))
    # The two kinds that stay, as 1.2 has them, under `system-kind/`.
    for local in ("kind/application", "kind/office-tool"):
        for p, o in baseline.predicate_objects(old(local)):
            g.add((new_iri(old(local)), new_iri(p), new_iri(o) if isinstance(o, URIRef) else o))
    types = {"System": OWL.Class, "SystemKind": SKOS.ConceptScheme, "systemKind": OWL.ObjectProperty,
             "SystemCapability": OWL.Class, "SystemCapabilities": SKOS.ConceptScheme,
             "systemCapability": OWL.ObjectProperty, "capabilityUsedIn": OWL.ObjectProperty}
    for local, (label, definition, keys) in STRUCTURAL.items():
        s = DSBP[local]
        g.add((s, RDF.type, types[local]))
        g.add((s, RDFS.label, Literal(label, lang="en")))
        g.add((s, SKOS.definition, Literal(definition, lang="en")))
        for k in keys:
            g.add((s, DCTERMS.source, add_source(g, k)))
    for kind in KINDS:
        g.add((DSBP.SystemKind, SKOS.hasTopConcept, kind))
    g.add((DSBP.systemKind, RDFS.domain, DSBP.System))
    g.add((DSBP.systemKind, RDFS.range, SKOS.Concept))
    g.add((DSBP.systemCapability, RDFS.domain, DSBP.System))
    g.add((DSBP.systemCapability, RDFS.range, DSBP.SystemCapability))
    g.add((DSBP.capabilityUsedIn, RDFS.domain, DSBP.SystemCapability))
    g.add((DSBP.capabilityUsedIn, RDFS.range, SKOS.Concept))
    for slug, label, notation, definition, keys in LEVELS:
        s = cap(slug)
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, SKOS.prefLabel, Literal(label, lang="en")))
        g.add((s, SKOS.notation, Literal(notation, datatype=XSD.string)))
        g.add((s, SKOS.definition, Literal(definition, lang="en")))
        g.add((s, SKOS.inScheme, DSBP.SystemCapabilities))
        g.add((s, SKOS.topConceptOf, DSBP.SystemCapabilities))
        g.add((DSBP.SystemCapabilities, SKOS.hasTopConcept, s))
        for k in keys:
            g.add((s, DCTERMS.source, add_source(g, k)))
    for slug, label, alt, level, definition, keys in CAPABILITIES:
        s = cap(slug)
        g.add((s, RDF.type, SKOS.Concept))
        g.add((s, RDF.type, DSBP.SystemCapability))
        g.add((s, SKOS.prefLabel, Literal(label, lang="en")))
        if alt:
            g.add((s, SKOS.altLabel, Literal(alt, lang="en")))
        g.add((s, SKOS.notation, Literal(slug, datatype=XSD.string)))
        g.add((s, SKOS.definition, Literal(definition, lang="en")))
        g.add((s, SKOS.inScheme, DSBP.SystemCapabilities))
        if level:
            g.add((s, SKOS.broader, cap(level)))
        else:
            g.add((s, SKOS.topConceptOf, DSBP.SystemCapabilities))
            g.add((DSBP.SystemCapabilities, SKOS.hasTopConcept, s))
        for k in keys:
            g.add((s, DCTERMS.source, add_source(g, k)))
    g.add((cap("terminal-automation"), SKOS.scopeNote, Literal(
        "California certificate 5521-07 describes two certified models. Its features include printing a bill of "
        "lading, and one model corrects metered volume to a reference temperature of 60 °F.", lang="en")))
    for link in links():
        g.add((cap(link["capability"]), DSBP.capabilityUsedIn, URIRef(d.NEW_PROC + link["process"])))
    for slug, key, product in EXAMPLES:
        page = add_source(g, key)
        g.add((page, RDFS.label, Literal(product, lang="en")))
        g.add((cap(slug), SKOS.example, page))
    clash = {s for s in g.subjects(RDF.type, None) if isinstance(s, URIRef)} & declared_elsewhere()
    if clash:
        raise ValueError(f"declared by the core or another module already: {sorted(map(str, clash))}")
    return g


def build_shapes() -> rdflib.Graph:
    g = rdflib.Graph()
    g.bind("dsbp", DSBP)
    g.bind("shp", SHAPES_NS)
    g.bind("sh", SH)

    def prop(shape, path, **kw) -> None:
        # A named property shape (shape-path), so the Turtle comes out in the same order on every run.
        name = f"{shape[len(str(SHAPES_NS)):]}-{rdflib.namespace.split_uri(path)[1]}"
        b = SHAPES_NS[name]
        assert (b, None, None) not in g, name
        g.add((b, RDF.type, SH.PropertyShape))
        g.add((shape, SH.property, b))
        g.add((b, SH.path, path))
        for k, v in kw.items():
            if k == "in_":
                lst = BNode()
                Collection(g, lst, v)
                g.add((b, SH["in"], lst))
            else:
                g.add((b, SH[k], v))

    one = Literal(1)
    s = SHAPES_NS.System
    g.add((s, RDF.type, SH.NodeShape))
    g.add((s, SH.targetClass, DSBP.System))
    g.add((s, SH.message, Literal("A system has one English name, one kind (an application or an office tool) and "
                                  "only system capabilities as its capabilities.")))
    prop(s, SKOS.prefLabel, minCount=one, maxCount=one, datatype=RDF.langString)
    prop(s, DSBP.systemKind, minCount=one, maxCount=one,
         in_=list(KINDS))
    prop(s, DSBP.systemCapability, **{"class": DSBP.SystemCapability})
    c = SHAPES_NS.SystemCapability
    g.add((c, RDF.type, SH.NodeShape))
    g.add((c, SH.targetClass, DSBP.SystemCapability))
    g.add((c, SH.message, Literal("A system capability has one English name, one notation, one definition with a "
                                  "source, sits in the capability list, and is used only in processes of the core.")))
    prop(c, SKOS.prefLabel, minCount=one, maxCount=one, datatype=RDF.langString)
    prop(c, SKOS.notation, minCount=one, maxCount=one, datatype=XSD.string)
    prop(c, SKOS.definition, minCount=one, maxCount=one, datatype=RDF.langString)
    prop(c, DCTERMS.source, minCount=one, nodeKind=SH.IRI)
    prop(c, SKOS.inScheme, minCount=one, maxCount=one, hasValue=DSBP.SystemCapabilities)
    prop(c, SKOS.broader, maxCount=one,
         in_=[cap(slug) for slug, *_ in LEVELS])
    prop(c, DSBP.capabilityUsedIn, minCount=Literal(0), nodeKind=SH.IRI,
         pattern=Literal(r"^https://w3id\.org/ds-bp/ontology/process/DSBP-P-[0-9]{6}$"),
         **{"class": SKOS.Concept})
    prop(c, SKOS.example, nodeKind=SH.IRI, node=SHAPES_NS.Example, **{"class": DCTERMS.BibliographicResource})
    # The language rule (policy 5) on the capability's name.
    for b in list(g.objects(c, SH.property)):
        if (b, SH.path, SKOS.prefLabel) in g:
            g.remove((b, SH.languageIn, None))
            lst = BNode()
            Collection(g, lst, [Literal("en")])
            g.add((b, SH.languageIn, lst))
    e = SHAPES_NS.Example
    g.add((e, RDF.type, SH.NodeShape))
    # Reached through the capability shape only: the core's examples are text, not pages.
    g.add((e, SH.message, Literal("A product given as an example names the product and its vendor's page, with the "
                                  "page's title, publisher and access date.")))
    prop(e, RDFS.label, minCount=one, maxCount=one)
    prop(e, DCTERMS.title, minCount=one)
    prop(e, DCTERMS.publisher, minCount=one)
    prop(e, DSBP.accessDate, minCount=one, datatype=XSD.date)
    # TECH-Q-4 (pack 2): a page that is a product's example supports that example only, never a definition.
    n = SHAPES_NS.CitedSource
    g.add((n, RDF.type, SH.NodeShape))
    g.add((n, SH.targetObjectsOf, DCTERMS.source))
    g.add((n, SH.message, Literal("A vendor's page given as a product's example is never cited as a source.")))
    b = SHAPES_NS["CitedSource-example"]
    inverse = BNode()
    g.add((inverse, SH.inversePath, SKOS.example))
    g.add((b, RDF.type, SH.PropertyShape))
    g.add((n, SH.property, b))
    g.add((b, SH.path, inverse))
    g.add((b, SH.maxCount, Literal(0)))
    return g


def term_rows(baseline: rdflib.Graph) -> list[dict]:
    out = []
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        local = str(term)[len(str(OLD_NS)):]
        if local in KEPT:
            status = KEPT[local]
            note = ("moved to the new namespace with its local path, the module segment dropped, unchanged"
                    if status == "retained" else
                    "moved to the new namespace with its local path; new definition with a public source, as the "
                    "module now has no members and no working documents")
            if status == "retained" and str(new_iri(term)) != str(DSBP) + local:
                note = (f"moved to the new namespace, the module segment dropped, unchanged; local path renamed "
                        f"`{RENAMED}` by meaning (TECH-Q-5, rule 4; decision pack 7)")
            out.append({"baseline_iri": str(term), "new_iri": str(new_iri(term)), "status": status,
                        "note": f"{note} ({DECISION})"})
            continue
        slug = local.split("/", 1)[1] if local.startswith("system/") else None
        if slug is None:
            note = {"Systems": "the code list of one company's named systems; replaced by the capability list "
                               "dsbp:SystemCapabilities, a new term since the meaning changes",
                    "supports": "linked one company's systems to its processes (306 links, 285 of them to processes "
                                "the core excludes); replaced by dsbp:capabilityUsedIn, a new term from a capability, "
                                "each link on a public source",
                    "namedBy": "recorded the internal source that named a company system",
                    "kind/document": "working documents are not systems, and no public term for them was found "
                                     "(DSBP-DEC-0007)"}[local]
        elif slug in PRODUCTS:
            target = PRODUCTS[slug]
            if target == "office-tool":
                note = ("an off-the-shelf office product; the company layer records it, typed by the kind office "
                        "tool, which the module keeps")
            elif target in held_slugs():
                note = (f"an off-the-shelf product; it may return as a labelled example once the capability "
                        f"{target}, held for evidence, enters")
            else:
                note = f"an off-the-shelf product; it stays only as a labelled example on the capability {target}"
        elif (term, OLD_NS.systemKind, OLD_NS["kind/document"]) in baseline:
            note = "a working document, not a system; no public term for it was found (DSBP-DEC-0007)"
        else:
            note = "a system built or run by the company 1.2 modelled; company layer, not shipped (DSBP-DEC-0006)"
        out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded", "note": f"{note} ({DECISION})"})
    srcs = sources()
    for rec in sorted(d.source_records(baseline), key=str):
        local = str(rec)[len(d.OLD_SOURCE):]
        if local in SOURCE_MOVES:
            out.append({"baseline_iri": str(rec), "new_iri": srcs[SOURCE_MOVES[local]]["url"], "status": "retained",
                        "note": f"the vendor's public page, re-opened on 2026-12-02; it supports the product's "
                                f"labelled example only ({DECISION})"})
        elif local.startswith("vendor-"):
            out.append({"baseline_iri": str(rec), "new_iri": "", "status": "excluded",
                        "note": f"a vendor page that supported a system the module excludes; not re-opened "
                                f"({DECISION})"})
        else:
            out.append({"baseline_iri": str(rec), "new_iri": "", "status": "excluded",
                        "note": f"an internal input or repository note of 1.2, not a public source ({DECISION})"})
    return out


def approved(baseline: rdflib.Graph, module: rdflib.Graph, map_rows: list[dict] | None = None) -> list[str]:
    """What check V3 may see change: every subject of the baseline, at its moved IRI, and every subject of the
    module, except the two kinds that stay unchanged, which V3 then guards. Given the map's rows, a term or source
    record the map excludes and the module removes is left out at its moved IRI: V3 approves it by its map row, and
    under the new namespace it would read as a reference term (decision pack 8, Part 8, under DSBP-DEC-0104, as
    batch B32 applies it)."""
    unchanged = {str(k) for k in KINDS}
    items = {str(OLD_ONTOLOGY)} | {str(new_iri(s)) for s in baseline.subjects() if isinstance(s, URIRef)}
    items |= {str(s) for s in baseline.subjects() if isinstance(s, URIRef) and str(s).startswith(d.OLD_SOURCE)}
    items |= {str(s) for s in module.subjects() if isinstance(s, URIRef)}
    held = {str(s) for s in module.subjects() if isinstance(s, URIRef)}
    if map_rows is None:
        return sorted(items - unchanged)
    # Since the stack check of B32 (minor 2): V3 approves by the map each removal map_approved_removals names, so the
    # list names no 1.2 IRI and none of the vendor records the module re-points to the vendor's page.
    removed = d.map_approved_removals(map_rows, OLD_NS)
    gone = ({d.moved_iri(x) for x in removed} | {x for x in items if x.startswith(d.OLD_SOURCE)}
            | {str(OLD_ONTOLOGY)}) - held
    return sorted(items - unchanged - gone)


def file_rows() -> list[dict]:
    """The system rows of the files map, in the columns of the full files map's draft (wave 1): each of 1.2's 27 files
    about the system module, with what batch B30 built for it."""
    ba = "business_architecture/ontology"
    mod = "ds_business_process/ontology/system"
    batch = "ds_business_process/batches/B30-system-module"
    built = f"{DECISION} (built by batch B30)"
    later = f"{DECISION}; not built by batch B30: written with the module's first release (Step 10)"
    guide = f"{DECISION}; module guide rendered by scripts/build_docs_html.py"
    history = ("the owner's card HC-3 of 2026-12-02, \"Exclude, note the predecessor\": release history stays in 1.2; "
               "the module's new change log names system 1.5.0 and the migration map")
    company = f"{DECISION}; company-only content (pack 1, decision 3)"
    rows = [
        (f"{ba}/system/README.html", "migrate-generalized", "rebuilt", f"{mod}/README.html",
         "the module's guide, regenerated from the Markdown", guide),
        (f"{ba}/system/README.md", "migrate-generalized", "generalized", f"{mod}/README.md",
         "the module's guide, rewritten for the capability list", guide),
        (f"{ba}/system/build_systems.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module", built),
        (f"{ba}/system/definitions.csv", "exclude", "excluded", "",
         "definitions of one company's systems; the module defines capabilities instead", company),
        (f"{ba}/system/other-systems.csv", "exclude", "excluded", "",
         "systems one company's pricing assets name", company),
        (f"{ba}/system/register.csv", "exclude", "excluded", "",
         "maps one company's process-map wording to its systems", company),
        (f"{ba}/system/shapes.ttl", "superseded", "excluded", f"{mod}/system-shapes.ttl",
         "the module's shapes, rewritten for systems with no members and the capability list", built),
        (f"{ba}/system/sources.csv", "superseded", "excluded", f"{batch}/sources.csv",
         "the sources the module cites, each re-opened", built),
        (f"{ba}/system/systems.csv", "exclude", "excluded", "", "one company's list of systems", company),
        (f"{ba}/system/systems.ttl", "superseded", "excluded", f"{mod}/system.ttl",
         "its kept terms are in the module", built),
        (f"{ba}/system/test_systems.py", "superseded", "excluded", f"{batch}/test_b30_system_module.py",
         "the batch test checks the module", built),
        (f"{ba}/system/vocabulary.ttl", "superseded", "excluded", f"{mod}/system.ttl",
         "its kept terms are in the module", built),
        (f"{ba}/regression/queries/q06a-systems-for-process.rq", "migrate-generalized", "generalized",
         "ds_business_process/regression/queries/q06a-systems-for-process.rq",
         "asks for the capabilities used in a process, under the new prefix", built),
        (f"{ba}/regression/queries/q06b-processes-for-system.rq", "migrate-generalized", "generalized",
         "ds_business_process/regression/queries/q06b-processes-for-system.rq",
         "asks for the processes a capability is used in, under the new prefix", built),
        (f"{ba}/releases/system/CHANGELOG.md", "exclude", "excluded", "",
         "1.2's cumulative change log of the module; release history", history),
    ]
    for name, kind, target, reason, basis in (
            ("CHANGELOG.md", "rebuilt", f"{mod}/CHANGELOG.md",
             "the module's change log, which opens with a line naming system 1.5.0 and the migration map", built),
            ("catalog.ttl", "rebuilt", f"{mod}/catalog.ttl",
             "the package's catalog record, written by the module's first release", later),
            ("system.jsonld", "rebuilt", f"{mod}/system.jsonld",
             "the package's JSON-LD, written by the module's first release", later),
            ("system.ttl", "rebuilt", f"{mod}/system.ttl", "the baseline of the module", built),
            ("manifest.json", "rebuilt", f"{mod}/manifest.json", "the candidate's manifest", built),
            ("shapes.ttl", "rebuilt", f"{mod}/system-shapes.ttl", "the module's shapes", built)):
        rows.append((f"{ba}/releases/system/1.5.0/{name}", "migrate-generalized", kind, target, reason, basis))
    for name in ("CHANGELOG.md", "catalog.ttl", "manifest.json", "shapes.ttl", "system.jsonld", "system.ttl"):
        rows.append((f"{ba}/releases/previous/system/1.4.0/{name}", "exclude", "excluded", "",
                     "1.2's earlier system release, which release 1.5.0 superseded; release history", history))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


PREFIXES = ("PREFIX dsbp: <https://w3id.org/ds-bp/ontology/>\n"
            "PREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n")
QUERY_TEXT = {
    "q06a-systems-for-process":
        "# Q6 Which system capabilities support process P? (1.2 asked for one company's systems; DSBP-DEC-0034)\n"
        + PREFIXES +
        "SELECT ?process ?capability ?name WHERE {\n"
        "  ?capability dsbp:capabilityUsedIn ?process ; skos:prefLabel ?name .\n"
        "}\n",
    "q06b-processes-for-system":
        "# Q6 Which processes depend on capability S? (here, terminal loading automation)\n"
        + PREFIXES +
        "SELECT ?process WHERE {\n"
        "  ?capability skos:prefLabel \"Terminal loading automation\"@en ; dsbp:capabilityUsedIn ?process .\n"
        "}\n",
    "q69-capability-examples":
        "# Q69 Which off-the-shelf products are examples of system capability S, and which public page supports "
        "each?\n"
        + PREFIXES +
        "PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>\n"
        "SELECT ?capability ?product ?page WHERE {\n"
        "  ?capability a dsbp:SystemCapability ; skos:example ?page .\n"
        "  ?page rdfs:label ?product .\n"
        "}\n",
}


def answers() -> dict[str, tuple[list[str], list[tuple]]]:
    """The answers each query must give, from `links.csv` and the examples, not from running the query."""
    labels = {slug: label for slug, label, *_ in CAPABILITIES}
    srcs = sources()
    return {
        "q06a-systems-for-process": (["process", "capability", "name"], sorted(
            (d.NEW_PROC + r["process"], CAP + r["capability"], labels[r["capability"]]) for r in links())),
        "q06b-processes-for-system": (["process"], sorted(
            (d.NEW_PROC + r["process"],) for r in links() if r["capability"] == "terminal-automation")),
        "q69-capability-examples": (["capability", "product", "page"], sorted(
            (CAP + slug, product, srcs[key]["url"]) for slug, key, product in EXAMPLES)),
    }


def csv_text(head: list[str], rows: list[tuple]) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(head)
    w.writerows(rows)
    return buf.getvalue()


CHANGELOG = (
    "# Change log: system module\n\n"
    "1.0.0 generalizes system 1.5.0 of KPI Store 1.2; its earlier history stays in 1.2; the migration map "
    "(`ds_business_process/migration/system-term-map.csv`) pairs each 1.2 term with its 1.0 term or the reason it "
    "was excluded.\n\n"
    "## Unreleased: candidate for 1.0.0\n\n"
    f"- Built by batch B30 ({DECISION}): the class `System` with no members, the kinds application and office tool "
    "(under `system-kind/`, renamed from 1.2's bare `kind/` by meaning: TECH-Q-5, rule 4; decision pack 7), "
    "the system-capability list, some capabilities under an ISA-95 level, capability-to-process links on "
    "public sources, and "
    "off-the-shelf products as labelled examples. Not released: the module's 1.0.0 waits for the owner's approval.\n")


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
        "baseline": {"module": MODULE, "version": "1.5.0",
                     "path": "business_architecture/ontology/releases/system/1.5.0/system.ttl"},
        "decisions": [DECISION, REVIEW_DECISION],
        "questions": QUESTIONS,
        "evidence": "each capability's definition and each capability-to-process link rests on a tier 1 source "
                    "(a standard, a sector standards body or a regulator), quoted in batch B30's quotes.csv and "
                    "links.csv; the ISA-95 levels and placements rest on ISA's overview page of the standard, not "
                    "on the standard's text; SystemKind, systemKind, systemCapability and capabilityUsedIn cite "
                    "only a secondary copy of ArchiMate 3.2 (tier 3) and the two kinds keep 1.2's definitions with "
                    "no source, all six kept by decision pack 1, decision 3, with a tier 1 source owed; the kinds "
                    "sit under system-kind/, renamed from 1.2's bare kind/ by meaning (TECH-Q-5, rule 4; decision "
                    "pack 7); capabilities with no source that meets the evidence rule are held, office and "
                    "collaboration software among them (decision pack 7), and listed in batch B30's held.csv; terminal "
                    "automation rests on one product's type-approval certificate, with a second source owed; "
                    "vendor pages support labelled examples only, and the shapes reject a page that is an example "
                    "and also a cited source",
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def build() -> dict:
    """Every output, as the text written to its path."""
    baseline, core = d.load(BASELINE), d.load(d.WORKING_CORE)
    rows = d.read_map(DSBP_ROOT / "migration" / "core-process-map.csv")
    module = build_module(baseline, core, rows)
    shapes = build_shapes()
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    out = {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
           "manifest": manifest(module_text, shapes_text, len(module)), "changelog": CHANGELOG}
    for key, data, cols in (("map", term_rows(baseline), MAP_COLUMNS),
                            ("files", file_rows(), FILE_COLUMNS + COUNT_COLUMNS)):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        out[key] = buf.getvalue()
    out["approved"] = "".join(f"{x}\n" for x in approved(baseline, module, term_rows(baseline)))
    for q, (head, rows_) in answers().items():
        out[f"query:{q}"] = QUERY_TEXT[q]
        out[f"answer:{q}"] = csv_text(head, rows_)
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
