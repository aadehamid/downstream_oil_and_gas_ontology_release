"""Batch B34: the value-stream module brought across through the ontology skill's `references/new-module.md`
(DSBP-DEC-0109).

The script starts from 1.2's value-stream release 1.2.0 (`business_architecture/ontology/releases/value-stream/1.2.0/`,
frozen and guarded by check V1) and the dispositions of the wave-1 research (market data and value streams), with the
stand-in's decisions MV-S-1 to MV-S-6 (decision pack 2). It:

* moves the module's terms to https://w3id.org/ds-bp/ontology/ with their local paths, the module segment dropped
  (DSBP-DEC-0091's rule), except that its processes move to `dsbp:value-stream-process/`, not the core's
  `dsbp:process/` folder (the naming rule, decision pack 2, TECH-Q-5; dsbp_checks.RENAMED_PATHS);
* re-points every `realizes` and `alignsToProcessGroup` link to the new IRI the core's process map gives its process,
  and refuses a link to a process the core does not keep;
* writes the labels' "&" as "and" and their abbreviations in full, and renames the capability "Performance Management
  and Backcasting" to "Performance Management and Plan-versus-Actual Analysis" (MV-S-5);
* drops the two internal source records (1.2's slide decks and taxonomy file) that every stream, stage, capability and
  process cited, and the free-text `sourceDomain` (a stream's area follows from the core processes it realizes);
* leaves out, as owed to later batches, the measure links (six that wait for the kpi batch, one excluded under decision pack 1,
  decision 4), the `produces` and `consumes` links to data products and the scope notes that name a data product
  (the data-product batch), and the range of `measure` (the kpi batch);
* keeps the two inherited streams under DSBP-DEC-0133 and restores the Backcasting alternative label;
* migrates the shapes and the two question 10 queries, with the baseline answers moved through the maps.

It writes the module, its shapes, manifest and change log under `../../ontology/value-stream/`, the module's map,
approved list and files map under `../../migration/`, and the queries and answers under `../../regression/`; its test
fails when a written file differs by one byte from a fresh run (DSBP-DEC-0050).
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
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
REPO = HERE.parents[2]
sys.path.insert(0, str(DSBP_ROOT / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0109"
STREAM_SCOPE_DECISION = "DSBP-DEC-0133"
BATCH = "B34"
MODULE = "value-stream"
OLD_NS = d.module_namespace(MODULE)
V = OLD_NS  # 1.2's value-stream terms
BASELINE = d.MODULE_BASELINES[MODULE]
BASELINE_SHAPES = BASELINE.parent / "shapes.ttl"
BASELINE_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
QUERIES = ("q10a-capability-processes", "q10b-value-stream-processes")
OLD_ONTOLOGY = URIRef(str(OLD_NS).rstrip("/"))
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
OLD_SHAPES_NS = f"{OLD_NS}shapes/"
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
OLD_SOURCES = (URIRef(d.OLD_SOURCE + "value-stream-commercial-lifecycle"),
               URIRef(d.OLD_SOURCE + "value-stream-order-to-cash"))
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

TITLE = "Downstream Oil and Gas Business Process Ontology: Value Stream"
DESCRIPTION = ("Value streams of a downstream oil and gas company: their stages, the capabilities they use and the "
               "value-stream processes done in each stage, which realize processes of the core by IRI and are never "
               "their parent. Holds the Commercial Hydrocarbon Lifecycle and Order to Cash streams. "
               "Generalized from the value-stream module of KPI Store 1.2, which this module's notes call \"1.2\"; the "
               "migration map pairs each of its terms with its new IRI.")
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."

# Links and notes that leave for later batches (owed), and the terms that leave for good.
OWED_PREDICATES = (V.produces, V.consumes, V.measureLink)
DROPPED_PREDICATES = (V.sourceDomain,)
EXCLUDED_LINK = "performance-tracking-analysis--distribution-cost-per-barrel"
# The 12 scope notes that say which of 1.2's data products a process owns or uses: they return with the produces and
# consumes links in the data-product batch. The thirteenth scope note, on a credit review, stays, rewritten below.
DATA_PRODUCT_NOTES = {"deal-negotiation-capture", "logistics-planning-scheduling", "market-intelligence-planning",
                      "market-price-calculation-validation", "performance-tracking-analysis",
                      "quality-assessment-blending", "rack-price-setting", "retail-sales-payment",
                      "risk-management-position-monitoring", "settlement-post-trade-reconciliation",
                      "supply-procurement-strategy", "terminal-transport-operations"}
CREDIT_NOTE_OLD = ("Realizes Establish Credit Limit & Risk Code (CM 1.3.7.4.2), whose scope includes periodic and "
                   "event-triggered reviews of the limit and risk code (MPC-P10.2, the decision of 2026-10-23). Monitor "
                   "Credit Against Limit (CM 1.3.7.4.3) watches exposure against a limit and does not revise it.")
CREDIT_NOTE_NEW = ("Realizes Establish Credit Limit & Risk Code (DSBP-P-000620), whose scope includes periodic and "
                   "event-triggered reviews of the limit and risk code (1.2's decision of 2026-10-23). Monitor Credit "
                   "Against Limit (DSBP-P-000621) watches exposure against a limit and does not revise it.")
# EIA covers outlet ownership and public resale. WorkSafeBC gives payment examples before and after fueling.
# NIST Handbook 44 UR.3.3(c)(2) gives the receipt condition for the exemption named in the scope note.
RETAIL_DEF_OLD = ("Execute the final sale to the end consumer at branded retail sites, securely process payments, and "
                  "capture granular transaction data. Applicability: where independent jobbers and dealers run the "
                  "sites, as at MPC since it sold its company-operated retail in 2021 (MPC FY2025 Form 10-K, Item 1), "
                  "they make the sale and set the pump price; for the brand owner this process is an external "
                  "interface, not one it performs; the scope note follows the decision of 2026-10-18, MPC-P07.")
RETAIL_DEF_NEW = "Retail sale of fuel to the public and completion of the payment transaction."
RETAIL_SCOPE = ("A retail outlet may be operated by a refiner or by an independent retailer. One condition of the "
                "NIST Handbook 44 exemption for dispensers offering a post-delivery unit-price discount is that "
                "all purchases of fuel are accompanied by a receipt recorded by the system.")
BACKCASTING = "performance-management-backcasting"
PLANNING_DEF_OLD = ("Cross-stage value chain planning and optimization capability; owns the Planning & Optimization "
                    "data product line.")
PLANNING_DEF_NEW = "Cross-stage value chain planning and optimization capability."
# The 10-Ks the core's DSBP-P-000002 (Planning, Scheduling and Optimization) cites: three refiners describe the
# planning and optimization the capability names, and the clause on 1.2's data product line leaves.
PLANNING_SOURCES = [URIRef(u) for u in (
    "https://www.sec.gov/Archives/edgar/data/1510295/000151029526000009/mpc-20251231.htm",
    "https://www.sec.gov/Archives/edgar/data/1534504/000153450426000010/pbf-20251231.htm",
    "https://www.sec.gov/Archives/edgar/data/1534701/000153470126000006/psx-20251231.htm")]
BACKCASTING_LABEL = "Performance Management and Plan-versus-Actual Analysis"  # MV-S-5
SCHEMA = "business_architecture/schema/value_stream.schema.json"
STREAM_NOTE = ("Evidence class I (interpretation): each value-stream process links to retained core processes. "
               "Public evidence for those processes varies. The grouping into stages and their order are the modeller's. "
               "The inherited definitions still need a public-evidence review (VS-3; DSBP-DEC-0109; decision pack 2, {q}).")

EIA_GASOLINE = URIRef("https://www.eia.gov/energyexplained/gasoline/factors-affecting-gasoline-prices.php")
NIST_RETAIL_FUEL = URIRef("https://www.nist.gov/system/files/documents/2026/01/02/2026-HB-44-Full_Document-20260102.pdf")
WORKSAFEBC_RETAIL_FUEL = URIRef(
    "https://www.worksafebc.com/en/law-policy/occupational-health-safety/searchable-ohs-regulation/"
    "ohs-guidelines/guidelines-part-04#SectionNumber:G4.22.2"
)
RETAIL_SOURCES = {EIA_GASOLINE, NIST_RETAIL_FUEL, WORKSAFEBC_RETAIL_FUEL}


def dsbp(path: str) -> URIRef:
    return d.DSBP[path]


def relabel(label: str) -> str:
    """"&" as "and" and the abbreviations written out (wave-1 research, 43 labels)."""
    out = label.replace(" & ", " and ").replace("Mgmt.", "Management")
    return re.sub(r" Ops$", " Operations", out)


def citation(text: str) -> str:
    """A citation that named 1.2's working files, rewritten in words with its dates kept (generalization.md, rule 6)."""
    out = text.replace("; the decision of 2026-10-18 (MPC-P09)", "; 1.2's decision of 2026-10-18")
    out = out.replace("ontology-playbook.md, Step 7", "1.2's ontology playbook, Step 7")
    out = out.replace("the decision of 2026-10-19", "1.2's decision of 2026-10-19")
    out = out.replace(f"{SCHEMA}, $defs.process", "1.2's value-stream schema, its process definition")
    out = re.sub(re.escape(SCHEMA) + r", (\w+)", r"1.2's value-stream schema, its \1 field", out)
    return out.replace(SCHEMA, "1.2's value-stream schema")


def load_baseline() -> rdflib.Graph:
    return d.load(BASELINE)


def core_rows() -> list[dict]:
    return d.read_map(DSBP_ROOT / "migration" / "core-process-map.csv")


def process_table(rows: list[dict]) -> dict[str, URIRef]:
    return {r["baseline_iri"]: URIRef(r["new_iri"]) for r in rows if r["status"] in d.KEEPS_IRI}


def measure_links(baseline: rdflib.Graph) -> set[URIRef]:
    return set(baseline.subjects(RDF.type, V.MeasureLink))


def build_module(baseline: rdflib.Graph, rows: list[dict], core: rdflib.Graph) -> rdflib.Graph:
    table = process_table(rows)
    core_processes = d.processes(core)
    used = {x for t in core for x in t if isinstance(x, URIRef)}
    for term in d.module_terms(baseline, OLD_NS):
        if d._same_predicate(term) in used:
            raise ValueError(f"{term}: its new IRI {d._same_predicate(term)} is already used by the core")
    links = measure_links(baseline)
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("dcterms", DCTERMS)
    g.bind("skos", SKOS)

    def move(x):
        if isinstance(x, URIRef):
            if str(x).startswith(d.OLD_PROC):
                if str(x) not in table or table[str(x)] not in core_processes:
                    raise ValueError(f"{x}: linked, but the core does not keep it")
                return table[str(x)]
            return d._same_predicate(x)
        return x

    for s, p, o in baseline:
        if s in (OLD_ONTOLOGY, *OLD_SOURCES) or s in links or s == V.sourceDomain:
            continue  # the header is written below; the internal sources, measure links and sourceDomain leave
        if p in OWED_PREDICATES or p in DROPPED_PREDICATES or o in OLD_SOURCES:
            continue
        if s == V.measure and p == RDFS.range:
            continue  # the kpi batch settles the measure class's IRI
        if p == SKOS.scopeNote and d.local_id(str(s)) in DATA_PRODUCT_NOTES:
            continue
        if p == SKOS.prefLabel:
            o = Literal(BACKCASTING_LABEL if d.local_id(str(s)) == BACKCASTING else relabel(str(o)), lang=o.language)
        elif p == DCTERMS.bibliographicCitation:
            o = Literal(citation(str(o)), lang=o.language, datatype=o.datatype)
        elif p == SKOS.scopeNote and str(o) == CREDIT_NOTE_OLD:
            o = Literal(CREDIT_NOTE_NEW, lang=o.language)
        elif p == SKOS.definition and str(o) == PLANNING_DEF_OLD:
            o = Literal(PLANNING_DEF_NEW, lang=o.language)
            for src in PLANNING_SOURCES:
                g.add((move(s), DCTERMS.source, src))
        elif p == SKOS.definition and str(o) == RETAIL_DEF_OLD:
            o = Literal(RETAIL_DEF_NEW, lang=o.language)
            g.add((move(s), SKOS.scopeNote, Literal(RETAIL_SCOPE, lang=o.language)))
            for source in RETAIL_SOURCES:
                g.add((move(s), DCTERMS.source, source))
        g.add((move(s), move(p), move(o)))

    for slug, q in (("commercial-hydrocarbon-lifecycle", "MV-S-3"), ("order-to-cash", "MV-S-4 and MV-S-6")):
        g.add((dsbp(f"stream/{slug}"), SKOS.note, Literal(STREAM_NOTE.format(q=q), lang="en")))
    sources = {URIRef(row["url"]): row for row in d.read_map(HERE / "sources.csv")}
    if sources.keys() != RETAIL_SOURCES:
        raise ValueError("sources.csv must list the retail definition's public sources")
    for source, record in sources.items():
        g.add((source, RDF.type, DCTERMS.BibliographicResource))
        g.add((source, DCTERMS.title, Literal(record["title"], lang="en")))
        g.add((source, DCTERMS.publisher, Literal(record["publisher"], lang="en")))
        g.add((source, DCTERMS.hasVersion, Literal(record["version"], lang="en")))
        g.add((source, d.DSBP.accessDate, Literal(record["access_date"], datatype=XSD.date)))
    g.add((dsbp(f"capability/{BACKCASTING}"), SKOS.altLabel, Literal("Performance Management and Backcasting", lang="en")))
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))
    return g


def build_shapes() -> rdflib.Graph:
    """1.2's shapes at their new IRIs, changed only where the module changed: a public source is no longer required
    of every item (the commercial streams rest on the core processes they realize), `sourceDomain` leaves, the
    data-product and kpi class constraints wait for those batches, the designation shape (which
    reads kpi terms) waits for the kpi batch, and the targets of `realizes` and `alignsToProcessGroup` must be the
    core's processes."""
    old = d.load(BASELINE_SHAPES)
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("shp", SHAPES_NS)
    g.bind("sh", SH)

    def move(x):
        if isinstance(x, URIRef) and str(x).startswith(OLD_SHAPES_NS):
            return SHAPES_NS[str(x)[len(OLD_SHAPES_NS):]]
        return d._same_predicate(x) if isinstance(x, URIRef) else x

    designation = URIRef(OLD_SHAPES_NS + "LinkIsNotADesignation")
    drop = set()  # property nodes (and their lists) to leave out
    for node in old.subjects(SH.path, None):
        path = old.value(node, SH.path)
        if path in (V.sourceDomain,):
            drop.add(node)
    # The blank nodes the left-out parts hang from (the designation shape's paths, the sh:or lists) leave with them.
    roots = {designation, *drop, *old.objects(None, SH["or"])}
    gone, todo = set(), list(roots)
    while todo:
        x = todo.pop()
        if x in gone:
            continue
        gone.add(x)
        todo += [o for o in old.objects(x, None) if isinstance(o, rdflib.BNode)]
    for s, p, o in old:
        if s in gone or (p == SH.property and o in drop):
            continue
        if (s, SH.path, DCTERMS.source) in old and p == SH.maxCount:
            continue
        if (s, SH.path, DCTERMS.source) in old and p == SH.minCount:
            o = Literal(0)
        if (s, SH.path, DCTERMS.source) in old and p == SH.message:
            o = Literal("An item cites a public source when it has one of its own. A realization link identifies a core "
                        "process and does not establish evidence for the value-stream definition.")
        if p == SH["class"] and o == URIRef(d.OLD_MODULES + "kpi/MeasureDefinition"):
            continue  # owed: the kpi batch's measure class
        if p == SH["or"]:
            continue  # owed: the data-product batch's classes
        g.add((move(s), move(p), move(o)))
    for b in list(g.subjects(SH.path, dsbp("measure"))):
        g.set((b, SH.message, Literal("A measure link names exactly one measure (its class waits for the kpi "
                                      "batch).")))
    for shape, path in (("ValueStreamProcess", "realizes"), ("Capability", "alignsToProcessGroup")):
        for node in list(g.objects(SHAPES_NS[shape], SH.property)):
            if g.value(node, SH.path) == dsbp(path):
                g.add((node, SH.pattern, Literal(f"^{re.escape(d.NEW_PROC)}DSBP-P-[0-9]{{6}}$")))
                g.add((node, SH.message, Literal(f"The target of {path} is a process of the core.")))
    return g


def term_rows(baseline: rdflib.Graph) -> list[dict]:
    out = []
    links = measure_links(baseline)
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        local = d.local_id(str(term))
        labels = [str(o) for o in baseline.objects(term, SKOS.prefLabel)]
        if term in links:
            if local == EXCLUDED_LINK:
                note = (f"measure link; excluded: decision pack 1, decision 4 puts distribution cost per barrel in "
                        f"the company layer ({DECISION})")
            else:
                note = (f"measure link; held: waits for the kpi batch's measure and a public citation in place of 1.2's "
                        f"company fact sheet; returns as a new link when the measure lands ({DECISION})")
            out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded", "note": note})
            continue
        if term == V.sourceDomain:
            out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded",
                        "note": f"free text copied from 1.2's source files, the same word on both streams; a stream's "
                                f"area follows from the core processes it realizes (question 10) ({DECISION})"})
            continue
        if term == V.measure:
            status, note = "modified", "property; its range, the kpi module's measure class, is left out until the kpi batch settles that class's IRI"
        elif local in ("commercial-hydrocarbon-lifecycle", "order-to-cash"):
            status = "modified"
            note = ("value stream; its source domain leaves, its internal source is dropped and a note records its "
                    "evidence class")
        elif local == "retail-sales-payment":
            status = "modified"
            note = ("value-stream process; '&' written as 'and'; EIA describes public resale and WorkSafeBC gives "
                    "payment examples before and after fueling; the scope note covers outlet ownership and the NIST "
                    "exemption's receipt condition")
        elif local == "planning-optimization":
            status = "modified"
            note = ("capability; '&' written as 'and', and its definition loses the clause on 1.2's Planning and "
                    "Optimization data product line; it cites the three refiners' 10-Ks that the core's DSBP-P-000002 "
                    "cites")
        elif local == BACKCASTING:
            status, note = "relabeled", f"capability; renamed '{BACKCASTING_LABEL}' (decision pack 2, MV-S-5)"
        elif labels and relabel(labels[0]) != labels[0]:
            status, note = "relabeled", "label: '&' and abbreviations written out"
        else:
            status, note = "retained", "kept as 1.2 has it"
        kind = local_kind(baseline, term)
        extras = []
        if local in DATA_PRODUCT_NOTES and (term, SKOS.scopeNote, None) in baseline:
            extras.append("its scope note, which named 1.2's company data products, is owed to the data-product batch")
        if any(str(o) == CREDIT_NOTE_OLD for o in baseline.objects(term, SKOS.scopeNote)):
            extras.append("its scope note names the core's processes DSBP-P-000620 and DSBP-P-000621 in place of "
                          "1.2's process codes")
        if any(citation(str(o)) != str(o) for o in baseline.objects(term, DCTERMS.bibliographicCitation)):
            extras.append("its citation names 1.2's working files and decision codes in words")
        if extras and status == "retained":
            note = "label and definition kept as 1.2 has them"
        note = "; ".join([note, *extras])
        if kind in ("value stream", "stage", "capability", "value-stream process") and "internal source" not in note:
            note += "; its internal source is dropped"
        if kind == "value-stream process":
            note += f"; moved to the value-stream-process folder, not the core's process folder"
            dropped = [d.local_id(str(p)) for p in OWED_PREDICATES if (term, p, None) in baseline]
            if dropped:
                note += f"; its {', '.join(dropped)} links are owed to later batches"
        out.append({"baseline_iri": str(term), "new_iri": str(d._same_predicate(term)), "status": status,
                    "note": f"{note} ({DECISION})"})
    for src in OLD_SOURCES:
        out.append({"baseline_iri": str(src), "new_iri": "", "status": "excluded",
                    "note": f"1.2's internal slide decks and taxonomy file; the inherited definitions await public "
                            f"evidence under VS-3 ({DECISION})"})
    return out


def local_kind(g: rdflib.Graph, term) -> str:
    kinds = {V.ValueStream: "value stream", V.Stage: "stage", V.Capability: "capability",
             V.ValueStreamProcess: "value-stream process", OWL.ObjectProperty: "property", OWL.DatatypeProperty:
             "property", OWL.Class: "class", SKOS.ConceptScheme: "code list", SKOS.Concept: "code-list value"}
    return next(kinds[t] for t in kinds if (term, RDF.type, t) in g)


def approved(baseline: rdflib.Graph, rows: list[dict]) -> list[str]:
    """What check V3 may see change: the new header, the added retail source records,
    every kept term whose statements this batch changes (each row's note says how) as approved. A retained
    property or class is listed because its citation is rewritten in words; a retained item because its internal
    source is dropped."""
    items = {str(item) for item in RETAIL_SOURCES | {ONTOLOGY}}
    items |= {r["new_iri"] for r in rows if r["status"] != "excluded"
              and (r["status"] != "retained" or "internal source" in r["note"]
                   or (URIRef(r["baseline_iri"]), DCTERMS.bibliographicCitation, None) in baseline)}
    return sorted(items)


def file_rows() -> list[dict]:
    """The value-stream rows of the files map, in the columns of the full files map's draft (wave 1)."""
    ba = "business_architecture"
    mod = f"ds_business_process/ontology/{MODULE}"
    batch = f"ds_business_process/batches/{BATCH}-value-stream-module"
    built = f"{DECISION} (built by batch {BATCH})"
    later = f"{DECISION}; not built by batch {BATCH}: written with the module's first release (Step 10)"
    history = "HC-3 (owner's card, 2026-12-02): exclude, note the predecessor"
    authority = (f"{DECISION}; not built by batch {BATCH}: it migrates with the process authority, as the draft has "
                 f"it, since migrating files read it (business_process/test_business_process.py and the KPI intake's "
                 f"pick lists)")
    rows = [
        (f"{ba}/business_process/value_stream_commercial_lifecycle.json", "migrate-generalized", "generalized",
         "ds_business_process/process-authority/value_stream_commercial_lifecycle.json",
         "1.2's source file for the stream, part of the process authority; the module holds its content", authority),
        (f"{ba}/business_process/value_stream_order_to_cash.json", "migrate-generalized", "generalized",
         "ds_business_process/process-authority/value_stream_order_to_cash.json",
         "1.2's source file for the stream, part of the process authority; the module holds its content", authority),
        (f"{ba}/schema/value_stream.schema.json", "migrate-generalized", "generalized",
         "ds_business_process/process-authority/schema/value_stream.schema.json",
         "the source files' schema, part of the process authority; the module's citations name it in words",
         authority),
        (f"{ba}/ontology/value-stream/README.html", "migrate-generalized", "rebuilt", f"{mod}/README.html",
         "the module's guide, regenerated from the Markdown", later),
        (f"{ba}/ontology/value-stream/README.md", "migrate-generalized", "generalized", f"{mod}/README.md",
         "the module's guide", later),
        (f"{ba}/ontology/value-stream/build_value_streams.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module from 1.2's release", built),
        (f"{ba}/ontology/value-stream/value-streams.ttl", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its streams are in the module", built),
        (f"{ba}/ontology/value-stream/vocabulary.ttl", "superseded", "excluded", f"{mod}/{MODULE}.ttl",
         "its terms are in the module", built),
        (f"{ba}/ontology/value-stream/shapes.ttl", "superseded", "excluded", f"{mod}/{MODULE}-shapes.ttl",
         "the shapes, in the module's shapes file", built),
        (f"{ba}/ontology/value-stream/test_value_streams.py", "superseded", "excluded",
         f"{batch}/test_b34_value_stream_module.py", "the batch test checks the streams, links and shapes", built),
        (f"{ba}/ontology/regression/queries/q10a-capability-processes.rq", "migrate-generalized", "generalized",
         "ds_business_process/regression/queries/q10a-capability-processes.rq", "the new prefix", built),
        (f"{ba}/ontology/regression/queries/q10b-value-stream-processes.rq", "migrate-generalized", "generalized",
         "ds_business_process/regression/queries/q10b-value-stream-processes.rq", "the new prefix", built),
        (f"{ba}/ontology/releases/value-stream/CHANGELOG.md", "superseded", "excluded", "",
         "1.2's cumulative change log of the module; release history; the new change log names it", history),
    ]
    for name, disposition, kind, target, reason, basis in (
            ("CHANGELOG.md", "migrate-generalized", "rebuilt", f"{mod}/CHANGELOG.md",
             "the new change log, which opens by naming 1.2's version and the migration map", built),
            ("catalog.ttl", "migrate-generalized", "rebuilt", f"{mod}/catalog.ttl",
             "the package's catalog record, written by the module's first release", later),
            ("value-stream.jsonld", "migrate-generalized", "rebuilt", f"{mod}/{MODULE}.jsonld",
             "the package's JSON-LD, written by the module's first release", later),
            ("value-stream.ttl", "migrate-generalized", "rebuilt", f"{mod}/{MODULE}.ttl", "the baseline of the module",
             built),
            ("manifest.json", "migrate-generalized", "rebuilt", f"{mod}/manifest.json", "the candidate's manifest",
             built),
            ("shapes.ttl", "migrate-generalized", "rebuilt", f"{mod}/{MODULE}-shapes.ttl", "the shapes", built)):
        rows.append((f"{ba}/ontology/releases/value-stream/1.2.0/{name}", disposition, kind, target, reason, basis))
    for name in ("CHANGELOG.md", "catalog.ttl", "manifest.json", "shapes.ttl", "value-stream.jsonld",
                 "value-stream.ttl"):
        rows.append((f"{ba}/ontology/releases/previous/value-stream/1.1.0/{name}", "superseded", "excluded", "",
                     "1.2's earlier value-stream release, which release 1.2.0 superseded; release history", history))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


def migrated_query(name: str, text: str) -> str:
    old = f"PREFIX vs: <{OLD_NS}>"
    if text.count(old) != 1:
        raise ValueError(f"{name}: expected one `{old}` line")
    text = text.replace(old, f"PREFIX dsbp: <{d.DSBP}>")
    return re.sub(r"(?<![?\w])vs:", "dsbp:", text)


def baseline_answers(graph: rdflib.Graph, mapping: dict[str, str], query: str) -> str:
    """The baseline query run on 1.2's value-stream release and core 2.4.0, with each value moved through the migration maps. The migrated query must return these rows (V9)."""
    names, got = d.answer_rows(graph, query)
    moved = {tuple(str(d._same_predicate(URIRef(mapping.get(v, v)))) if v.startswith("https://") else v for v in r)
             for r in got}
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(names)
    w.writerows(sorted(moved))
    return buf.getvalue()


OWED = {
    "definition-review": "Rewrite the inherited definitions in a separate VS-3 batch before release.",
    "backcasting": "Repoint the capability when the core Backcasting process is available.",
    "kpi": "the range of measure (the kpi module's measure class) and six measure links that wait for it: crack spreads twice, "
           "refining margin per barrel twice, refining operating expense per barrel and turnaround cost per barrel "
           "(decision pack 2: 5 re-pointed when the kpi batch lands, turnaround cost stays held)",
    "data-product": "the produces and consumes links of 1.2's value-stream processes and the 12 scope notes that name "
                    "a data product",
}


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
        "baseline": {"module": MODULE, "version": "1.2.0",
                     "path": f"business_architecture/ontology/releases/{MODULE}/1.2.0/{MODULE}.ttl"},
        "decisions": [DECISION, STREAM_SCOPE_DECISION],
        "questions": {"10": list(QUERIES)},
        "evidence": "Commercial Hydrocarbon Lifecycle and Order to Cash: evidence class I, each value-stream process "
                    "realizing retained core processes. Public evidence varies by target. The inherited "
                    "definitions await public evidence under VS-3.",
        "owed": OWED,
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def changelog() -> str:
    return (f"# Change log: value-stream module\n\n"
            f"1.0.0 generalizes value-stream 1.2.0 of KPI Store 1.2; its earlier history stays in 1.2; the migration map "
            f"(`migration/{MODULE}-term-map.csv`) pairs each 1.2 term with its 1.0 term.\n\n"
            f"## 1.0.0 (candidate, not released)\n\n"
            f"- Batch {BATCH} ({DECISION}): the module moves to the new namespace, its labels write out \"&\" and "
            f"abbreviations, its links point at the core's processes, and its internal sources leave. See `batches/{BATCH}-value-stream-module/README.md`.\n")


def build() -> dict:
    """Every output, as the text written to its path."""
    baseline, rows, core = load_baseline(), core_rows(), d.load(d.WORKING_CORE)
    module = build_module(baseline, rows, core)
    shapes = build_shapes()
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    terms = term_rows(baseline)
    out = {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
           "manifest": manifest(module_text, shapes_text, len(module)), "changelog": changelog()}
    for key, data, cols in (("map", terms, MAP_COLUMNS), ("files", file_rows(), FILE_COLUMNS + COUNT_COLUMNS)):
        buf = io.StringIO()
        w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        w.writeheader()
        w.writerows(data)
        out[key] = buf.getvalue()
    out["approved"] = "".join(f"{x}\n" for x in approved(baseline, terms))
    baseline_graph = baseline + d.load(d.BASELINE_CORE)
    process_ids = d.old_to_new(rows)
    for q in QUERIES:
        query = (BASELINE_QUERIES / f"{q}.rq").read_text(encoding="utf-8")
        out[f"query:{q}"] = migrated_query(q, query)
        out[f"answer:{q}"] = baseline_answers(baseline_graph, process_ids, query)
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
