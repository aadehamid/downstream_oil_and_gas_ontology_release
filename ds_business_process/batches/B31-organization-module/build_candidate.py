"""Batch B31: the organization module, brought across through the ontology skill's `references/new-module.md`
(DSBP-DEC-0106).

The reference/company split is the stand-in's, by the owner's delegation of 2026-12-01: decision pack 1, decision 1, and decision pack 2, ORG-S-1
to ORG-S-9. The reference keeps the RACI pattern, the RACI list and the control relationship; a company's own job titles
and RACI rows belong to its company layer. So the script starts from 1.2's organization release 2.2.0
(`business_architecture/ontology/releases/organization/2.2.0/`, frozen and guarded by check V1) and:

* moves the module's 14 vocabulary terms (the classes ResponsibilityAssignment and ControlRelationship, their 8
  properties, the RACI list and its 4 levels) to https://w3id.org/ds-bp/ontology/ with their local paths, the module
  segment dropped (DSBP-DEC-0091, DSBP-DEC-0102); the RACI list's label becomes "RACI levels", since the property
  raciLevel has the label "RACI level" (one name, one meaning); the citations that named 1.2's working files are
  rewritten in words;
* leaves out the property sourceRoleText, the source's own wording of a role, which only a company's records hold
  (ORG-S-1), and its shape;
* leaves out 1.2's 60 company role titles and its 940 RACI rows, every one of them on a process the core's map excludes;
  each title's map row names its generic successor, from `role-successors.csv`;
* adds the role types and unit types of `role-types.csv` that are built: each with one label, one definition and the
  public sources whose passages are in `quotes.csv`, in two code lists, and a role family per area of the core that
  groups its role types; the held ones (ORG-S-3, and the heads of function whose filings were not re-opened) wait;
* writes no typical RACI row: the rows `owed-raci.csv` lists wait for 3 or more downstream companies (ORG-S-2) or, for
  the process-safety and control room processes now in the core, for a follow-up batch that links them (ORG-S-7);
* writes the module's header under the new namespace, with a neutral title, and a change log that names its 1.2
  predecessor and the map (HC-3);
* adds competency question 60's query, the role types with their sources and O*NET matches, and its answer, read from
  `role-types.csv`.

It writes the module, its shapes, manifest and change log under `../../ontology/organization/`, the module's map, approved
list and files map under `../../migration/`, and the query and answer under `../../regression/`; its test fails when a
written file differs by one byte from a fresh run (DSBP-DEC-0050).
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

DECISION = "DSBP-DEC-0106"
REVIEW_DECISION = "DSBP-DEC-0136"
MODULE = "organization"
OLD_NS = d.module_namespace(MODULE)
BASELINE = d.MODULE_BASELINES[MODULE]
BASELINE_SHAPES = BASELINE.parent / "shapes.ttl"
BASELINE_QUERIES = REPO / "business_architecture" / "ontology" / "regression" / "queries"
QUERY = "q60a-role-types"
RACI_QUERIES = ("q03a-raci", "q03b-assignments-resolve", "q04a-no-accountable",
                "q04b-raci-has-accountable", "q05-roles")
OLD_ONTOLOGY = URIRef(str(OLD_NS).rstrip("/"))
ONTOLOGY = URIRef(f"{d.DSBP}modules/{MODULE}")
SHAPES_NS = rdflib.Namespace(f"{ONTOLOGY}/shapes/")
OLD_SHAPES_NS = f"{OLD_NS}shapes/"
OLD_SOURCE = URIRef(d.OLD_SOURCE + "downstream-process-map")
ORG = rdflib.Namespace("http://www.w3.org/ns/org#")
SH = rdflib.Namespace("http://www.w3.org/ns/shacl#")
ACCESS = "2026-12-02"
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
       f"query:{QUERY}": DSBP_ROOT / "regression" / "queries" / f"{QUERY}.rq",
       f"answer:{QUERY}": DSBP_ROOT / "regression" / "answers" / f"{QUERY}.csv",
       **{f"query:{name}": DSBP_ROOT / "regression" / "queries" / f"{name}.rq" for name in RACI_QUERIES}}

TITLE = "Downstream Oil and Gas Business Process Ontology: Organization"
DESCRIPTION = ("The organization pattern of the ontology: the RACI pattern, which gives one role type one RACI level on "
               "one process of the core, the RACI levels, the control of one legal entity by another, and the role "
               "types and organizational unit types a downstream company has, each defined from a public occupational "
               "standard, a regulation or government guidance. A company's own posts, job titles and RACI rows belong to its company layer. "
               "Generalized from the organization module of KPI Store 1.2, which this module's notes call \"1.2\"; the "
               "migration map pairs each of its terms with its new IRI or the reason it left.")
# Decision pack 2, H-4: a pre-release statement now; the CC BY 4.0 grant waits for the release (listed in OWED).
RIGHTS = "Pre-release working copy. On release this module is licensed under CC BY 4.0."
# The citations that named 1.2's working files, each rewritten in words with its dates kept (generalization.md, rule 6).
CITATIONS = {
    "ontology-playbook.md, Step 5 (cite a source and an as-of date for each fact); the decision of 2026-10-13":
        "1.2's ontology playbook, Step 5 (cite a source and an as-of date for each fact); the decision of 2026-10-13",
    "ontology-playbook.md, Step 5; the decision of 2026-10-13":
        "1.2's ontology playbook, Step 5; the decision of 2026-10-13",
    "ontology-playbook.md, Step 5; the decision of 2026-10-05, the decision of 2026-10-05, the decision of 2026-10-13":
        "1.2's ontology playbook, Step 5; the decisions of 2026-10-05 and 2026-10-13",
    "The four levels as the process authority uses them: business_architecture/business_process/"
    "downstream_process_map.json, raci (responsible, accountable, consulted, informed). Generic support only: PMI, "
    "Roles, responsibilities, and resources (https://www.pmi.org/learning/library/best-practices-managing-people-quality-"
    "management-7012), which names the RACI chart.":
        "The four levels as 1.2's process map used them (responsible, accountable, consulted, informed). Generic support "
        "only: PMI, Roles, responsibilities, and resources (https://www.pmi.org/learning/library/best-practices-managing-"
        "people-quality-management-7012), which names the RACI chart.",
}
RACI_LABEL = "RACI levels"  # the scheme's; the property raciLevel keeps "RACI level"
# The core's L1 area each role family sits on (decision pack 1, decision 1: role families are the L1 area names). A
# role type joins a family only through a process of the core below the L1 area whose definition covers its work
# (role-types.csv, family_basis), and that process must sit in the family's area; an area with no such role type has no
# family yet. The match is this module's reading of the two definitions, and each family's scope note says so.
FAMILIES = {
    "commercial-and-marketing": "DSBP-P-000001",
    "midstream-and-logistics": "DSBP-P-000682",
}
# What the module owes, stated in the manifest and README (review round 1, findings 3 and 11).
OWED = [
    "a skos:closeMatch from ControlRelationship to the situation of the OMG Commons Parties and Situations ontology "
    "(decision pack 1, decision 1), with a quoted public source, not opened in batch B31",
    "a public source for the RACI pattern (ResponsibilityAssignment and its properties), such as ISA-95 or B2MML, not "
    "opened in batch B31; the pattern keeps 1.2's definitions and citations",
    "the third part of question 60, the processes with no RACI yet, which 1.2's query q04a answers once typical RACI "
    "rows land",
    "the typical RACI rows of owed-raci.csv, and the held role types",
    "the decision on asOf's range xsd:date, kept from 1.2 and outside OWL 2's datatype map: since batch B32 "
    "(DSBP-DEC-0107) check V8's reasoner reads such a range as rdfs:Literal, a weaker axiom that can miss a clash of "
    "date values, so V8 passes on the module as written; whether that reading settles the range, or the range "
    "changes, is a separate decision",
    "the CC BY 4.0 grant, which waits for the release (decision pack 2, H-4); until then the module says it is a "
    "pre-release working copy",
]
ASSIGNED_ROLE_NOTE = ("In this ontology the role is a role type of the reference (an org:Role), or a company's own post in "
                      "its company layer; it is never a person.")
W3C_ORG = "w3c-org-2014"
SCHEMES = {
    "role type": (d.DSBP.RoleTypes, "Role types",
                  "The kinds of role a person or other agent can take in a downstream company, each defined from a "
                  "public occupational standard, a regulation or government guidance: the abstract role, not a position in one company or the "
                  "person holding it."),
    "unit type": (d.DSBP.OrganizationalUnitTypes, "Organizational unit types",
                  "The kinds of organizational unit a downstream company has, each named by a public regulation that "
                  "requires or defines it, used to classify a company's own units."),
}
UNIT_CLASS_LABEL = "organizational unit type"
UNIT_CLASS_DEFINITION = ("A kind of organizational unit, such as a team a regulation requires, used as the classification "
                         "of a company's own organizational units.")
KINDS = {OWL.ObjectProperty: "object property", OWL.DatatypeProperty: "datatype property", OWL.Class: "class",
         SKOS.ConceptScheme: "code list", SKOS.Concept: "code-list value", ORG.Role: "role title",
         OWL.NamedIndividual: "individual"}


def read(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def load_baseline() -> rdflib.Graph:
    return d.load(BASELINE)


def core_rows() -> list[dict]:
    return d.read_map(DSBP_ROOT / "migration" / "core-process-map.csv")


def new_iri(term) -> URIRef:
    """A term of the old module namespace at its new IRI, with its local path (DSBP-DEC-0091's rule)."""
    return d._same_predicate(term)


def proc(ident: str) -> URIRef:
    return URIRef(f"{d.NEW_PROC}{ident}")


def built_rows() -> list[dict]:
    return [r for r in read("role-types.csv") if r["status"] == "built"]


def term_iri(r: dict) -> URIRef:
    return URIRef(f"{d.DSBP}{'role-type' if r['kind'] == 'role type' else 'unit-type'}/{r['slug']}")


def area_of(core: rdflib.Graph, process: URIRef) -> URIRef:
    """The L1 area of the core a process sits under."""
    while core.value(process, d.DSBP.taxonomyLevel) != Literal(1):
        process = core.value(process, SKOS.broader)
    return process


def family_iri(slug: str) -> URIRef:
    return URIRef(f"{d.DSBP}role-family/{slug}")


def sources() -> dict:
    """Each source key the batch cites, with its record: the batch's own list first, then the register's."""
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as fh:
        register = {r["key"]: r for r in csv.DictReader(fh)}
    batch = {r["key"]: r | {"address": r["url"], "batch_access_date": r["access_date"]} for r in read("sources.csv")}
    return {k: register.get(k, {}) | batch.get(k, {}) for k in set(register) | set(batch)}


def kind_of(baseline: rdflib.Graph, term) -> str:
    return next(KINDS[t] for t in KINDS if (term, RDF.type, t) in baseline)


def is_vocabulary(term) -> bool:
    local = str(term)[len(str(OLD_NS)):]
    return not local.startswith(("assignment/", "role/"))


def leaves(term) -> bool:
    """A term of 1.2 the module does not keep: an assignment, a role title or sourceRoleText."""
    return not is_vocabulary(term) or term == OLD_NS.sourceRoleText


CORE_SOURCES = {
    URIRef("https://www.ecfr.gov/current/title-17/chapter-I/part-23/subpart-J/section-23.600"),
    URIRef("https://www.ecfr.gov/current/title-29/subtitle-B/chapter-XVII/part-1910/subpart-H/section-1910.119"),
}
OWNERSHIP_DECISION = "DSBP-DEC-0161"


def add_source(g: rdflib.Graph, rec: dict, core: rdflib.Graph) -> URIRef:
    s = URIRef(rec["address"])
    if s in CORE_SOURCES:
        if (s, RDF.type, DCTERMS.BibliographicResource) not in core or d._public(core, s):
            raise ValueError(f"Core must supply the bibliography record for {s}")
        for name, predicate in (("title", DCTERMS.title), ("publisher", DCTERMS.publisher),
                                ("version", DCTERMS.hasVersion)):
            if set(core.objects(s, predicate)) != {Literal(rec[name], lang="en")}:
                raise ValueError(f"Core and Organization identify different {name} for {s}")
        return s
    g.add((s, RDF.type, DCTERMS.BibliographicResource))
    g.add((s, DCTERMS.title, Literal(rec["title"], lang="en")))
    g.add((s, DCTERMS.publisher, Literal(rec["publisher"], lang="en")))
    if rec.get("version"):
        g.add((s, DCTERMS.hasVersion, Literal(rec["version"], lang="en")))
    if rec.get("issued"):
        g.add((s, DCTERMS.issued, Literal(rec["issued"], datatype=XSD.date)))
    g.add((s, d.DSBP.accessDate, Literal(rec.get("batch_access_date") or ACCESS, datatype=XSD.date)))
    return s


def build_module(baseline: rdflib.Graph, core: rdflib.Graph) -> rdflib.Graph:
    used = {x for t in core for x in t if isinstance(x, URIRef)}
    for r in built_rows():
        if term_iri(r) in used:
            raise ValueError(f"{r['slug']}: its IRI {term_iri(r)} is already used by the core")
    g = rdflib.Graph()
    for prefix, ns in (("dsbp", d.DSBP), ("dcterms", DCTERMS), ("skos", SKOS), ("org", ORG), ("owl", OWL)):
        g.bind(prefix, ns)
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        if not leaves(term) and new_iri(term) in used:
            raise ValueError(f"{term}: its new IRI {new_iri(term)} is already used by the core")

    def move(x):
        if isinstance(x, URIRef):
            return new_iri(x)
        if isinstance(x, Literal) and str(x) in CITATIONS:
            return Literal(CITATIONS[str(x)], lang=x.language)
        return x

    for s, p, o in baseline:
        if s in (OLD_ONTOLOGY, OLD_SOURCE) or (isinstance(s, URIRef) and str(s).startswith(str(OLD_NS)) and leaves(s)):
            continue  # the header is written below; the process map, the titles, the rows and sourceRoleText leave
        g.add((move(s), move(p), move(o)))
    g.set((d.DSBP.RaciLevel, RDFS.label, Literal(RACI_LABEL, lang="en")))
    g.add((d.DSBP.assignedRole, SKOS.scopeNote, Literal(ASSIGNED_ROLE_NOTE, lang="en")))
    g.add((ONTOLOGY, RDF.type, OWL.Ontology))
    g.add((ONTOLOGY, DCTERMS.title, Literal(TITLE, lang="en")))
    g.add((ONTOLOGY, DCTERMS.description, Literal(DESCRIPTION, lang="en")))
    g.add((ONTOLOGY, DCTERMS.rights, Literal(RIGHTS, lang="en")))

    srcs = sources()
    w3c = add_source(g, srcs[W3C_ORG], core)
    for kind, (scheme, label, definition) in SCHEMES.items():
        g.add((scheme, RDF.type, SKOS.ConceptScheme))
        g.add((scheme, SKOS.prefLabel, Literal(label, lang="en")))
        g.add((scheme, SKOS.definition, Literal(definition, lang="en")))
        g.add((scheme, DCTERMS.source, w3c))
    unit_class = d.DSBP.OrganizationalUnitType
    g.add((unit_class, RDF.type, OWL.Class))
    g.add((unit_class, RDFS.subClassOf, SKOS.Concept))
    g.add((unit_class, RDFS.label, Literal(UNIT_CLASS_LABEL, lang="en")))
    g.add((unit_class, SKOS.definition, Literal(UNIT_CLASS_DEFINITION, lang="en")))
    g.add((unit_class, DCTERMS.source, w3c))
    for r in built_rows():
        t = term_iri(r)
        scheme = SCHEMES[r["kind"]][0]
        g.add((t, RDF.type, SKOS.Concept))
        g.add((t, RDF.type, ORG.Role if r["kind"] == "role type" else unit_class))
        g.add((t, SKOS.prefLabel, Literal(r["label"], lang="en")))
        g.add((t, SKOS.notation, Literal(str(t)[len(str(d.DSBP)):])))  # its local path (DSBP-DEC-0100's rule)
        if r["alt_label"]:
            g.add((t, SKOS.altLabel, Literal(r["alt_label"], lang="en")))
        g.add((t, SKOS.definition, Literal(r["definition"], lang="en")))
        if r["scope_note"]:
            g.add((t, SKOS.scopeNote, Literal(r["scope_note"], lang="en")))
        g.add((t, SKOS.inScheme, scheme))
        g.add((t, SKOS.topConceptOf, scheme))
        g.add((scheme, SKOS.hasTopConcept, t))
        if r["close_match"]:
            g.add((t, SKOS.closeMatch, URIRef(r["close_match"])))
        for k in r["sources"].split():
            g.add((t, DCTERMS.source, add_source(g, srcs[k], core)))
    for slug, area in sorted(FAMILIES.items()):
        rows = [r for r in built_rows() if r["family"] == slug]
        if not rows or core.value(proc(area), d.DSBP.taxonomyLevel) != Literal(1):
            raise ValueError(f"role family {slug}: no member, or {area} is not an L1 area of the core")
        for r in rows:
            if core.value(proc(r["family_basis"]), d.DSBP.taxonomyLevel) == Literal(1):
                raise ValueError(f"{r['slug']}: {r['family_basis']} is an area, not a process in it")
            if area_of(core, proc(r["family_basis"])) != proc(area):
                raise ValueError(f"{r['slug']}: its process {r['family_basis']} is not under {area}")
        members = [term_iri(r) for r in rows]
        f, name = family_iri(slug), str(core.value(proc(area), SKOS.prefLabel))
        basis = "; ".join(f"{r['label']}: {core.value(proc(r['family_basis']), SKOS.prefLabel)} ({r['family_basis']})"
                          for r in sorted(rows, key=lambda r: r["label"]))
        g.add((f, RDF.type, SKOS.Collection))
        g.add((f, SKOS.prefLabel, Literal(f"{name} roles", lang="en")))
        g.add((f, SKOS.scopeNote, Literal(f"The role types whose work matches a process of the core's area {name}, "
                                          f"each with that process: {basis}. Each match is this module's reading of "
                                          "the role type's definition and the process's.", lang="en")))
        g.add((f, DCTERMS.subject, proc(area)))
        for m in members:
            g.add((f, SKOS.member, m))
    unplaced = {r["family"] for r in built_rows()} - set(FAMILIES) - {""}
    if unplaced:
        raise ValueError(f"role families with no area: {sorted(unplaced)}")
    return g


def build_shapes() -> rdflib.Graph:
    """Move the 1.2 shapes and apply the reference role, unit type and assignment constraints."""
    old = d.load(BASELINE_SHAPES)
    g = rdflib.Graph()
    g.bind("dsbp", d.DSBP)
    g.bind("shp", SHAPES_NS)
    g.bind("sh", SH)
    g.bind("org", ORG)

    def move(x):
        if isinstance(x, URIRef) and str(x).startswith(OLD_SHAPES_NS):
            return SHAPES_NS[str(x)[len(OLD_SHAPES_NS):]]
        return new_iri(x) if isinstance(x, URIRef) else x

    dropped = {b for b in old.subjects(SH.path, OLD_NS.sourceRoleText)}
    for s, p, o in old:
        if s in dropped or o in dropped:
            continue
        g.add((move(s), move(p), move(o)))
    assignment_level = next(prop for prop in g.objects(SHAPES_NS.Assignment, SH.property)
                            if (prop, SH.path, d.DSBP.raciLevel) in g)
    allowed_levels = g.value(assignment_level, SH["in"], any=False)
    g.remove((assignment_level, SH["in"], allowed_levels))
    level = SHAPES_NS.RaciLevel
    membership = BNode()
    g.add((assignment_level, SH.node, level))
    g.add((level, RDF.type, SH.NodeShape))
    g.add((level, SH.targetObjectsOf, d.DSBP.raciLevel))
    g.add((level, SH["in"], allowed_levels))
    g.add((level, SH.property, membership))
    g.add((membership, SH.path, SKOS.inScheme))
    g.add((membership, SH.hasValue, d.DSBP.RaciLevel))
    g.add((membership, SH.message, Literal("A RACI level comes from the RACI level list.")))

    definition = next(b for b in g.objects(SHAPES_NS.Role, SH.property) if (b, SH.path, SKOS.definition) in g)
    g.set((definition, SH.minCount, Literal(1)))
    g.add((definition, SH.message, Literal("A role type has exactly one definition.")))
    unit = SHAPES_NS.UnitType
    g.add((unit, RDF.type, SH.NodeShape))
    g.add((unit, SH.targetClass, d.DSBP.OrganizationalUnitType))
    for path, message, kind in (
            (SKOS.prefLabel, "A unit type has exactly one English name.", "label"),
            (SKOS.definition, "A unit type has exactly one definition.", "text"),
            (DCTERMS.source, "A unit type cites the source that names it.", "source")):
        b = BNode(f"unit-{kind}")
        g.add((unit, SH.property, b))
        g.add((b, SH.path, path))
        g.add((b, SH.minCount, Literal(1)))
        g.add((b, SH.message, Literal(message)))
        if kind == "source":
            g.add((b, SH.nodeKind, SH.IRI))
        else:
            g.add((b, SH.maxCount, Literal(1)))
            g.add((b, SH.datatype, RDF.langString))
        if kind == "label":  # "English name", as the role shape asks: the language tag "en"
            g.add((b, SH.languageIn, Collection(g, BNode("unit-label-languages"), [Literal("en")]).uri))
    return g


def generic_successors() -> dict:
    return {r["baseline_iri"]: r["generic_successor"] for r in read("role-successors.csv")}


def term_rows(baseline: rdflib.Graph, rows: list[dict]) -> list[dict]:
    process_status = {r["baseline_iri"]: r["status"] for r in rows}
    successors = generic_successors()
    out = []
    for term in sorted(d.module_terms(baseline, OLD_NS), key=str):
        local = str(term)[len(str(OLD_NS)):]
        if local.startswith("assignment/"):
            p = baseline.value(term, OLD_NS.forProcess)
            if process_status.get(str(p)) != "excluded":
                raise ValueError(f"{term}: its process {p} is not one the core's map excludes")
            level = d.local_id(str(baseline.value(term, OLD_NS.raciLevel)))
            out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded",
                        "note": f"1.2's RACI row ({level}) on its process {d.local_id(str(p))}, which the core's "
                                f"process map excludes, and a company's own RACI row, which belongs to its company "
                                f"layer (decision pack 1, decision 1); typical rows are owed ({DECISION})"})
        elif local.startswith("role/"):
            out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded",
                        "note": f"1.2's company role title, which belongs to a company layer as a post (decision pack "
                                f"1, decision 1); generic successor: {successors[str(term)]} ({DECISION})"})
        elif term == OLD_NS.sourceRoleText:
            out.append({"baseline_iri": str(term), "new_iri": "", "status": "excluded",
                        "note": f"datatype property; the source's own wording of a role, which only a company's "
                                f"records hold: stand-in decision ORG-S-1 moves it to the company layer, and the "
                                f"assignment shape no longer asks for it ({DECISION})"})
        else:
            kind = kind_of(baseline, term)
            note = f"{kind}; moved to the new namespace with its local path, the module segment dropped ({DECISION})"
            status = "retained"
            if term == OLD_NS.RaciLevel:
                status = "relabeled"
                note += (f"; its label becomes \"{RACI_LABEL}\", since the property raciLevel has the label "
                         f"\"RACI level\" (one name, one meaning); its citation names 1.2's process map in words")
            elif any(str(o) in CITATIONS for o in baseline.objects(term, DCTERMS.bibliographicCitation)):
                note += "; its citation names 1.2's ontology playbook in words"
            if term == OLD_NS.assignedRole:
                note += ("; a scope note now says the role is a role type of the reference or a company's own post, "
                         "never a person, since 1.2's \"a position people hold\" is a post in the company layer")
            out.append({"baseline_iri": str(term), "new_iri": str(new_iri(term)), "status": status, "note": note})
    out.append({"baseline_iri": str(OLD_SOURCE), "new_iri": "", "status": "excluded",
                "note": f"1.2's internal process map, not a public source; it was the source of the titles and RACI "
                        f"rows that leave, and each role type and unit type cites a public source instead ({DECISION})"})
    return out


def approved(baseline: rdflib.Graph, module: rdflib.Graph, rows: list[dict]) -> list[str]:
    """What check V3 may see change: the old and new header, the removed process map, the vocabulary terms whose label
    or citation changed, and every subject the batch adds. The titles, rows and sourceRoleText that leave are excluded
    by the map, which approves their removal, so the list does not name them under the new namespace, where they would
    read as reference terms (decision pack 8, Part 8, under DSBP-DEC-0104, as batch B32's list does). The 4 RACI
    levels and the terms with no rewritten citation are not on it, so V3 fails if they change."""
    items = {str(OLD_ONTOLOGY), str(ONTOLOGY), str(OLD_SOURCE)}
    for term in d.module_terms(baseline, OLD_NS):
        if leaves(term) or term == OLD_NS.RaciLevel or any(
                str(o) in CITATIONS for o in baseline.objects(term, DCTERMS.bibliographicCitation)):
            items.add(str(new_iri(term)))
    kept = {new_iri(t) for t in d.module_terms(baseline, OLD_NS) if not leaves(t)}
    items |= {str(s) for s in module.subjects() if isinstance(s, URIRef) and s not in kept and s != ONTOLOGY}
    gone = {d.moved_iri(r["baseline_iri"]) for r in rows if r["status"] == "excluded"}
    gone = {x for x in gone if x.startswith(str(d.DSBP)) and (URIRef(x), None, None) not in module}
    return sorted(items - gone)


def file_rows() -> list[dict]:
    """The organization rows of the files map, in the columns of the full files map's draft (wave 1): each of 1.2's
    files about the organization module, with what batch B31 built for it. The count columns are the full-file
    builder's and stay empty here. A file whose content the module or the batch now holds is superseded, with kind
    "excluded" and its successor in target_path; company-only content is excluded; release history is excluded by the
    owner's card HC-3."""
    ba = "business_architecture"
    home = "ds_business_process/ontology/organization"
    batch = "ds_business_process/batches/B31-organization-module"
    built = f"{DECISION} (built by batch B31)"
    later = f"{DECISION}; not built by batch B31: written with the module's first release (Step 10)"
    guide = f"{DECISION}; module guide rendered by scripts/build_docs_html.py"
    history = ("HC-3 (owner card, 2026-12-02 00:42 UTC, \"Exclude, note the predecessor\"); the module's new change "
               "log names organization 2.2.0 and the migration map")
    company = f"decision pack 1, decision 1; {DECISION}"
    raci_query = f"{DECISION}; migrated query verified on synthetic assignments"
    rows = [
        (f"{ba}/ontology/organization/README.html", "migrate-generalized", "rebuilt", f"{home}/README.html",
         "the module's guide, regenerated from the Markdown", guide),
        (f"{ba}/ontology/organization/README.md", "migrate-generalized", "generalized", f"{home}/README.md",
         "the module's guide", guide),
        (f"{ba}/ontology/organization/assignments.ttl", "exclude", "excluded", "",
         "1.2's 940 RACI rows, each on a process the core's map excludes; company-only content", company),
        (f"{ba}/ontology/organization/raci-conservation.csv", "exclude", "excluded", "",
         "counts of 1.2's RACI rows, which all leave; company-only content", company),
        (f"{ba}/ontology/organization/role-register.csv", "exclude", "excluded", "",
         "maps 1.2's process map's role wording to its job titles; company-only content", company),
        (f"{ba}/ontology/organization/build_assignments.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the module; there are no RACI rows to build", built),
        (f"{ba}/ontology/organization/build_roles.py", "superseded", "excluded", f"{batch}/build_candidate.py",
         "the batch script builds the role types from role-types.csv", built),
        (f"{ba}/ontology/organization/roles.csv", "superseded", "excluded", f"{batch}/role-types.csv",
         "the role types, each from a public source, replace 1.2's titles", built),
        (f"{ba}/ontology/organization/roles.ttl", "superseded", "excluded", f"{home}/{MODULE}.ttl",
         "the role types are in the module", built),
        (f"{ba}/ontology/organization/shapes.ttl", "superseded", "excluded", f"{home}/{MODULE}-shapes.ttl",
         "the module's shapes file", built),
        (f"{ba}/ontology/organization/test_assignments.py", "superseded", "excluded",
         f"{batch}/test_b31_organization_module.py", "the batch test checks the RACI pattern and its queries", built),
        (f"{ba}/ontology/organization/test_roles.py", "superseded", "excluded",
         f"{batch}/test_b31_organization_module.py", "the batch test checks the role types", built),
        (f"{ba}/ontology/organization/test_vocabulary.py", "superseded", "excluded",
         f"{batch}/test_b31_organization_module.py", "the batch test checks the moved vocabulary", built),
        (f"{ba}/ontology/organization/vocabulary.ttl", "superseded", "excluded", f"{home}/{MODULE}.ttl",
         "its terms are in the module", built),
        (f"{ba}/ontology/releases/organization/CHANGELOG.md", "exclude", "excluded", "",
         "1.2's cumulative change log of the module; release history", history),
    ]
    for q in RACI_QUERIES:
        rows.append((f"{ba}/ontology/regression/queries/{q}.rq", "migrate-generalized", "generalized",
                     f"ds_business_process/regression/queries/{q}.rq", "the new prefix (migrated_query)", raci_query))
    rows.append((f"{ba}/ontology/regression/queries/q49-who-answers.rq", "migrate-generalized", "generalized",
                 "ds_business_process/regression/queries/q49-who-answers.rq",
                 "joins deployment design links to product production and Core process accountability",
                 "DSBP-DEC-0163; the Q49 regression uses synthetic deployment assertions"))
    for name, disposition, kind, target, reason, basis in (
            ("CHANGELOG.md", "migrate-generalized", "rebuilt", f"{home}/CHANGELOG.md",
             "the package's change log, which opens with its 1.2 predecessor", built),
            ("catalog.ttl", "migrate-generalized", "rebuilt", f"{home}/catalog.ttl",
             "the package's catalog record, written by the module's first release", later),
            ("organization.jsonld", "migrate-generalized", "rebuilt", f"{home}/{MODULE}.jsonld",
             "the package's JSON-LD, written by the module's first release", later),
            ("organization.ttl", "migrate-generalized", "rebuilt", f"{home}/{MODULE}.ttl", "the baseline of the module",
             built),
            ("manifest.json", "migrate-generalized", "rebuilt", f"{home}/manifest.json", "the candidate's manifest",
             built),
            ("shapes.ttl", "migrate-generalized", "rebuilt", f"{home}/{MODULE}-shapes.ttl", "the module's shapes",
             built)):
        rows.append((f"{ba}/ontology/releases/organization/2.2.0/{name}", disposition, kind, target, reason, basis))
    for name in ("CHANGELOG.md", "catalog.ttl", "manifest.json", "organization.jsonld", "organization.ttl",
                 "shapes.ttl"):
        rows.append((f"{ba}/ontology/releases/previous/organization/2.1.0/{name}", "exclude", "excluded", "",
                     "1.2's earlier organization release, which release 2.2.0 superseded; release history", history))
    return [dict(zip(FILE_COLUMNS, r)) | {c: "" for c in COUNT_COLUMNS} for r in sorted(rows)]


def migrated_query(name: str) -> str:
    """One of 1.2's RACI queries on the new prefix. A process of the core is a concept with a taxonomy level, as
    check V9 and dsbp_checks.processes read it: the core's scheme IRI is still 1.2's until the release batch."""
    text = (BASELINE_QUERIES / f"{name}.rq").read_text(encoding="utf-8")
    lines = text.splitlines()
    body = [x for x in lines if not x.startswith("PREFIX ")]
    kept = [x for x in lines if x.startswith("PREFIX ") and "w3id.org/mpc" not in x]
    body = "\n".join(body)
    body = body.replace("skos:inScheme mod:core", "dsbp:taxonomyLevel []")
    body = re.sub(r"(?<![?\w])(?:orgm|core):", "dsbp:", body)
    new = [f"PREFIX dsbp: <{d.DSBP}>"]
    if re.search(r"(?<![?\w])raci:", body):
        new.append(f"PREFIX raci: <{d.DSBP}raci-level/>")
    if re.search(r"(?<![?\w])kind:", body):
        new.append(f"PREFIX kind: <{d.DSBP}concept-kind/>")
    if re.search(r"(?<![?\w])mod:", body) or "w3id.org/mpc" in body:
        raise ValueError(f"{name}: a term of 1.2 is left after the move")
    comment, _, rest = body.partition("\n")
    if name == "q03b-assignments-resolve":
        comment = "# Which responsibility assignments fail to resolve to an eligible process and a named role?"
    elif name == "q04a-no-accountable":
        rest = rest.replace("?process owl:deprecated true",
                            "?process owl:deprecated ?processFlag . FILTER(?processFlag = true)")
    elif name == "q04b-raci-has-accountable":
        comment = "# Which processes with responsibility assignments lack an accountable role?"
    return "\n".join([comment, *kept, *new, rest]) + "\n"


def q60_query() -> str:
    return (
        "# Q60. Which role types does the reference define, from which public source, and which O*NET occupation does\n"
        "# each match? (one row per role type and source; the match is empty where the source is a regulation)\n"
        f"PREFIX dsbp: <{d.DSBP}>\n"
        "PREFIX skos: <http://www.w3.org/2004/02/skos/core#>\n"
        "PREFIX dcterms: <http://purl.org/dc/terms/>\n"
        "PREFIX org: <http://www.w3.org/ns/org#>\n"
        "SELECT ?role ?label ?source ?closeMatch WHERE {\n"
        "  ?role a org:Role ; skos:inScheme dsbp:RoleTypes ; skos:prefLabel ?label ; dcterms:source ?source .\n"
        "  OPTIONAL { ?role skos:closeMatch ?closeMatch }\n"
        "}\n")


def q60_answer() -> str:
    """Read from role-types.csv and the source lists, not from the module, so the query is checked against the
    batch's inputs."""
    srcs = sources()
    rows = sorted((str(term_iri(r)), r["label"], srcs[k]["address"], r["close_match"]) for r in built_rows()
                  if r["kind"] == "role type" for k in r["sources"].split())
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["role", "label", "source", "closeMatch"])
    w.writerows(rows)
    return buf.getvalue()


def changelog() -> str:
    return (
        "Predecessor: organization 2.2.0 of KPI Store 1.2; `migration/organization-term-map.csv` pairs each of its "
        "terms with its new IRI or the reason it left.\n\n"
        "# Change log: Downstream Oil and Gas Business Process Ontology: Organization\n\n"
        "## 1.0.0 (release candidate, not released)\n\n"
        f"- Batch B31 ({DECISION}): the RACI pattern, the RACI levels and the control relationship move to "
        "`https://w3id.org/ds-bp/ontology/`; the RACI list is relabeled \"RACI levels\"; sourceRoleText leaves "
        "(ORG-S-1).\n"
        "- 1.2's company role titles and RACI rows leave for the company layer; role types and organizational unit "
        "types, each from a public occupational standard, a regulation or government guidance, and role families on the core's areas are "
        "added.\n"
        "- No typical RACI row yet: the rows owed are listed in batch B31's `owed-raci.csv` (ORG-S-2, ORG-S-7).\n"
        f"- Reuse the Core bibliography for two federal regulations ({OWNERSHIP_DECISION}).\n"
        "- Use O*NET occupation identifiers for all eight role matches and keep the reports as evidence "
        "(DSBP-DEC-0288).\n")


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
        "baseline": {"module": MODULE, "version": "2.2.0",
                     "path": "business_architecture/ontology/releases/organization/2.2.0/organization.ttl"},
        "decisions": [DECISION, REVIEW_DECISION, OWNERSHIP_DECISION, "DSBP-DEC-0288"],
        "questions": {"60": [QUERY]},
        "owed": OWED,
        "evidence": "each role type and unit type rests on a tier 1 public source, an occupational standard (O*NET), "
                    "a regulation or government guidance (the UK data roles), whose passages are recorded word for "
                    "word; the RACI pattern and the control relationship keep 1.2's definitions",
        "quotations": "the passages each term rests on are in batch B31's quotes.csv, which stays out of the package",
        "triples": triples,
        "approved_by": None,
        "files": {f"{MODULE}-shapes.ttl": hashlib.sha256(shapes_text).hexdigest(),
                  f"{MODULE}.ttl": hashlib.sha256(module_text).hexdigest()},
    }
    return json.dumps(data, indent=2, sort_keys=False) + "\n"


def csv_text(rows: list[dict], cols: list[str]) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


def build() -> dict:
    """Every output, as the text written to its path."""
    baseline, rows, core = load_baseline(), core_rows(), d.load(d.WORKING_CORE)
    module = build_module(baseline, core)
    shapes = build_shapes()
    map_rows = term_rows(baseline, rows)
    module_text = module.serialize(format="turtle").encode("utf-8")
    shapes_text = shapes.serialize(format="turtle").encode("utf-8")
    return {"module": module_text.decode("utf-8"), "shapes": shapes_text.decode("utf-8"),
            "manifest": manifest(module_text, shapes_text, len(module)), "changelog": changelog(),
            "map": csv_text(map_rows, MAP_COLUMNS),
            "files": csv_text(file_rows(), FILE_COLUMNS + COUNT_COLUMNS),
            "approved": "".join(f"{x}\n" for x in approved(baseline, module, map_rows)),
            f"query:{QUERY}": q60_query(), f"answer:{QUERY}": q60_answer(),
            **{f"query:{name}": migrated_query(name) for name in RACI_QUERIES}}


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
