"""Release checks for DS_Business_Process, the company-agnostic successor of KPI Store 1.2's process ontology.

Each check takes the baseline (KPI Store 1.2, frozen) and a candidate (the new release) and returns a list of
failure messages; an empty list means the check passed. ``main`` runs them all and exits non-zero on any failure.

The checks and what each proves:

V1  baseline_untouched      every KPI Store 1.2 release manifest in the recorded list is present and unchanged, and
                            every file it lists still has its recorded SHA-256
V2  nothing_lost            every baseline process IRI has exactly one row in the migration map, with a known status;
                            each living concept has its own neutral new ID (DSBP-P-000123) and is in the candidate,
                            and its old IRI is gone; a deprecated row is owl:deprecated in the candidate and no other
                            row is; an excluded concept has no new IRI and is gone from the candidate; with --term-map,
                            every module term (property, class, code list, code-list value) has exactly one row, a
                            kept one moves to the new namespace with its local path and types (DSBP-DEC-0091), and
                            none is left or minted in the old module namespace; with --source-map, every source
                            record the baseline names under the old source namespace has exactly one row, a kept one
                            either moves to the new namespace with its local path and types (DSBP-DEC-0092) or to a
                            public web address (batch B6, DSBP-DEC-0054), and no IRI is left or minted in the old
                            source namespace; with --fact-map, every canonical fact and scoped sequence of the
                            baseline has exactly one row, a kept one moves to the new namespace with its ends at
                            their new IRIs and its direct triple held, and an excluded one is gone with its direct
                            triple (DSBP-DEC-0093)
V3  only_approved_changed   a concept that differs from the baseline, is excluded, or is new, is on the approved list;
                            so is any other subject (a class, a property, the ontology header) whose statements differ;
                            a blank node is compared by its content and count, so a change inside one counts, and
                            blank nodes that nothing points at are compared together
V4  structure               no cycles; one parent below the top, and that parent is a process; one level, an integer,
                            not negative, = parent level + 1; skos:narrower, where given, is the inverse of
                            skos:broader; on every concept one preferred label per language, none blank, and no other
                            concept with the same label; one non-blank definition on every concept that is not
                            deprecated; optional SHACL shapes conform
V5  company_neutral         no term from the company-terms register in any literal of the candidate, on any subject
                            and any property, nor in any IRI, in any letter case and split at marks and case changes;
                            skos:example may name a company, never a company-built system; a phrase in the
                            allowed-terms register (a generic meaning of the same letters) is not a hit; a cited
                            source's own IRI, URL, title, description and publisher may name a company; no literal
                            carries the predecessor's parked-tree-change codes (PTC-001), and none outside a cited
                            source's record or an example carries a working file name (notes.md, plan.xlsx)
V6  evidence                every new or changed definition, on any subject, cites a public source with title,
                            publisher, URL, version or issue date, and access date, none of them blank, and cites no
                            internal source beside it. The access date is dsbp:accessDate, written as a date
                            (2026-11-27): Dublin Core has no term for the day a source was read (README.md, "How a
                            source is recorded")
V7  relationships_kept      the baseline's process-to-process statements (core properties, skos:related) still hold,
                            unless one end is excluded or the batch lists the statement as an approved removal
V8  logic                   the supplied graph is consistent under HermiT (needs Java and owlready2). The check strips
                            owl:imports and adds the working core and example for a profile fixture
V9  competency_questions    with --queries and --answers, each competency question's query, run on the candidate (and,
                            for a module, the working core it requires), returns exactly the rows its answer file
                            records. Missing queries and answers, queries that fail to run, and empty answers fail.
                            The waiting-list query may expect zero rows when the graph carries no waiting notes.
                            A module runs only the queries its manifest lists
                            under `questions`. Without --queries and --answers it fails, unless skipped: an unbuilt
                            check never reads as a pass

A module after the core (new-module.md) is checked with --module <name>: the baseline is that module's 1.2 release
(MODULE_BASELINES), the candidate is the module's own file, and --core names the working core it requires. --map is
still the core's process map; --term-map is the module's map, with one row for each of its terms, for each source
record it names under the old source namespace, and for each process it places (a placement row pairs the placed
process's old IRI with the new IRI the core's process map gives it). V2 then checks the module's terms, sources and
placements (module_moved), and that each retained term keeps its labels (skos:prefLabel, rdfs:label), definition, notation, scheme, top-concept link and range; V3 compares the module's subjects, approving by its map row each excluded term or re-pointed source record the module removes, and the 1.2 header; V4 runs the
module's shapes over the module and the core together. V5 reads the module, and V6 can use the core's source records.
For a profile using --query-fixture, V4 and V9 read the profile, fixture and core. V5 reads the profile and fixture,
Data Product V6 checks its profile header's source records. Its V8 reasons over the profile, fixture and core.
Party V6 checks mapped terms. Party V8 reads Party and Core, and V4 checks the dated Party fixture.
V7 has nothing to compare, since a module holds no process-to-process
statement of the core.

Usage, from the repository root:

    uv run --with rdflib --with pyshacl --with owlready2 python ds_business_process/validation/dsbp_checks.py \\
        --candidate <candidate.ttl> --map <migration-map.csv> --approved <approved.txt> [--term-map <term-map.csv>] \\
        [--source-map <source-map.csv>] [--fact-map <fact-map.csv>] [--shapes <shapes.ttl>] [--removals <removals.txt>] [--ignore skos:notation ...]

    and for a module, such as lane:

    ... dsbp_checks.py --module lane --candidate ds_business_process/ontology/lane/lane.ttl \\
        --core ds_business_process/ontology/core/core.ttl --map ds_business_process/migration/core-process-map.csv \\
        --term-map ds_business_process/migration/lane-term-map.csv --approved ds_business_process/migration/lane-approved.txt \\
        --shapes ds_business_process/ontology/lane/lane-shapes.ttl --queries ds_business_process/regression/queries \\
        --answers ds_business_process/regression/answers
"""
from __future__ import annotations

import argparse
import csv
import datetime
import hashlib
import json
import re
import sys
import tempfile
from pathlib import Path

import rdflib
from rdflib import RDF, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDFS, SKOS, XSD

ROOT = Path(__file__).resolve().parents[2]
RELEASES = ROOT / "business_architecture" / "ontology" / "releases"
BASELINE_CORE = RELEASES / "core" / "2.4.0" / "core.ttl"
# The 1.2 release each migrated module starts from (generalization.md, rule 1); V1 guards each one's manifest.
MODULE_BASELINES = {"kpi": RELEASES / "kpi" / "1.3.0" / "kpi.ttl",
                    "lane": RELEASES / "lane" / "1.1.0" / "lane.ttl",
                    "party": RELEASES / "party" / "2.1.0" / "party.ttl",
                    "system": RELEASES / "system" / "1.5.0" / "system.ttl",
                    "organization": RELEASES / "organization" / "2.2.0" / "organization.ttl",
                    "value-stream": RELEASES / "value-stream" / "1.2.0" / "value-stream.ttl",
                    "data-product": RELEASES / "data-product" / "1.2.0" / "data-product.ttl"}
WORKING_CORE = Path(__file__).resolve().parents[1] / "ontology" / "core" / "core.ttl"
TERMS = Path(__file__).resolve().parents[1] / "registers" / "company-terms.csv"
ALLOWED = Path(__file__).resolve().parents[1] / "registers" / "company-terms-allowed.csv"
# The terms DSBP-DEC-0427 added from release 1.0.1. A row here replaces a row in TERMS for the same term.
ADDED = Path(__file__).resolve().parents[1] / "registers" / "company-terms-added.csv"
# The company-terms register in force for each release line (V5). A build made for an earlier line is checked
# against that line's register, which a replay of the build names; the working graphs use the newest.
REGISTERS = {"1.0.0": (TERMS,), "1.0.1": (TERMS, ADDED)}
CURRENT_REGISTER = "1.0.1"
# From 1.0.1 the words of a register term may be joined by any run of spaces, non-breaking spaces, hyphens or
# underscores, so "KPI-Store" and "KPI_Store" match "KPI Store" (DSBP-DEC-0429).
LOOSE_SEPARATORS = {"1.0.0": False, "1.0.1": True}
MANIFESTS = Path(__file__).resolve().parents[1] / "registers" / "baseline-manifests.csv"
# The Core notes that left the published graph under DSBP-DEC-0427, kept by subject, property, value and language.
CORE_HISTORY = Path(__file__).resolve().parents[1] / "migration" / "core-history-notes.csv"

OLD_PROC = "https://w3id.org/mpc/ontology/process/"
OLD_MODULES = "https://w3id.org/mpc/ontology/modules/"
CORE = rdflib.Namespace(OLD_MODULES + "core/")
# A term under any old module namespace, `.../modules/<module>/<local path>`, moves to the new namespace with its local
# path (DSBP-DEC-0091 for the core; DSBP-DEC-0102 for the lane module).
OLD_MODULE_TERM = re.compile(re.escape(OLD_MODULES) + r"([a-z][a-z-]*)/(.+)")
# A local path a decision renames by meaning as the module segment is dropped (TECH-Q-5, rule 4): {(module, old path
# prefix): new prefix}. 1.2's system module keeps its kinds under a bare `kind/`, which two other 1.2 modules also
# use, so they move to `system-kind/` (decision pack 7, TECH-S-1; DSBP-DEC-0105).
RENAMED_PATHS = {("system", "kind/"): "system-kind/",
                 ("value-stream", "process/"): "value-stream-process/"}


def module_namespace(name: str) -> rdflib.Namespace:
    """A 1.2 module's old namespace, such as https://w3id.org/mpc/ontology/modules/lane/."""
    return rdflib.Namespace(f"{OLD_MODULES}{name}/")
DSBP = rdflib.Namespace("https://w3id.org/ds-bp/ontology/")
# The predecessor's source records (dcterms:BibliographicResource) and where batch B21 moves them (DSBP-DEC-0092).
OLD_SOURCE = "https://w3id.org/mpc/ontology/source/"
NEW_SOURCE = str(DSBP) + "source/"
# The predecessor's relationship records: its canonical facts and its scoped sequences, each a node under its own path
# of the old namespace, which batch B22 gives a disposition each (DSBP-DEC-0093).
OLD_FACT = "https://w3id.org/mpc/ontology/fact/"
OLD_SEQUENCE = "https://w3id.org/mpc/ontology/sequence/"
STATUSES = {"retained", "relabeled", "modified", "deprecated", "excluded"}
KEEPS_IRI = {"retained", "relabeled", "modified", "deprecated"}  # statuses whose concept lives on under a new IRI
NEW_PROC = str(DSBP) + "process/"
NEW_ID = re.compile(r"DSBP-P-\d{6}")  # neutral IDs that say nothing about place (DSBP-DEC-0031)
# Sources that are evidence of the predecessor only, never public evidence (V6). A `urn:` source IRI is one this
# project or its predecessor named without a place to find it; an identifier may still be a URN, such as an ISBN.
INTERNAL_SOURCE = re.compile(r"step3c-definition-workbook", re.IGNORECASE)
INTERNAL_IRI = re.compile(r"^urn:", re.IGNORECASE)
# IRIs this project or its predecessor minted: they name a source, but they are not where a reader can find it (V6).
# Matched under any scheme and letter case, with or without a path, so https://w3id.org/mpc and
# ftp://w3id.org/mpc#x are minted too.
MINTED = re.compile(r"^[a-z][a-z0-9+.-]*://w3id\.org/(?:ds-bp|mpc)(?:[/?#]|$)", re.IGNORECASE)
# What makes an IRI part of the ontology rather than a source it cites (V5): a statement in OWL or SKOS, a class or
# property axiom, or a type from OWL, SKOS or RDF Schema.
MODELING = (RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range)
MODELING_TYPES = (RDFS.Class, RDF.Property, RDFS.Datatype)
NEW_IRI = re.compile(re.escape(NEW_PROC) + r"DSBP-P-\d{6}")
# The predecessor's working trace, which a reader outside it cannot follow (V5): its parked-tree-change codes, which
# are never public, and the names of its working files. A public document's file name may stand on its source record
# and in an example; a web address is not read as a file name, so a site in .md or .py is not a hit.
TRACE_CODE = re.compile(r"(?<![A-Za-z0-9])PTC-\d+(?:-[A-Z]+)?(?![A-Za-z0-9])", re.IGNORECASE)
# The predecessor's own process codes (CM-1-3-3) and requirement numbers (RF 1.2.1), and its name for itself in notes
# ("1.2's intake review"), which belong in the migration records, not the published graphs (DSBP-DEC-0427). V5 looks
# for them from release 1.0.1.
LEGACY_CODE = re.compile(r"(?<![A-Za-z0-9])(?:CM-\d|RF \d+\.)|(?<![\d.])1\.2's(?![A-Za-z0-9])")
TRACE_CODES = {"1.0.0": (TRACE_CODE,), "1.0.1": (TRACE_CODE, LEGACY_CODE)}
RML_SOURCE = URIRef("http://semweb.mmlab.be/ns/rml#source")
TRACE_FILE = re.compile(r"(?<![A-Za-z0-9])[A-Za-z0-9_-]+\.(?:md|xlsx|xlsm|csv|json|py|ipynb|docx|pptx)(?![A-Za-z0-9])",
                        re.IGNORECASE)
WEB_ADDRESS = re.compile(r"\b(?:https?|ftp)://\S+", re.IGNORECASE)
INTEGER_TYPES = {XSD.integer, XSD.int, XSD.long, XSD.short, XSD.nonNegativeInteger, XSD.positiveInteger,
                 XSD.unsignedInt, XSD.unsignedLong, XSD.unsignedShort}
ISO_DATE = re.compile(r"\d{4}-\d{2}-\d{2}")


def load(path: Path) -> rdflib.Graph:
    g = rdflib.Graph()
    g.parse(path)
    return g


def local_id(iri: str) -> str:
    """The last segment of an IRI, after its last `/` or `#`: `CM-1-1`, `related`."""
    return re.split(r"[/#]", iri.rstrip("/"))[-1]


def processes(g: rdflib.Graph) -> set[URIRef]:
    """Concepts with a taxonomy level: the process hierarchy, under any namespace."""
    return {s for s in g.subjects(CORE.taxonomyLevel, None)} | {s for s in g.subjects(DSBP.taxonomyLevel, None)}


def _levels(g: rdflib.Graph, s) -> set:
    return set(g.objects(s, CORE.taxonomyLevel)) | set(g.objects(s, DSBP.taxonomyLevel))


def level(g: rdflib.Graph, s: URIRef) -> int | None:
    """The concept's one level, or None when it has none, more than one, or one that is not a whole number (V4
    reports the last two), so no check reads an arbitrary one of several."""
    values = _levels(g, s)
    whole = {_whole(v) for v in values}
    return whole.pop() if len(whole) == 1 and None not in whole else None


def _whole(v) -> int | None:
    """A level as a whole number: an integer-typed literal whose text is digits, such as 3 in Turtle. Anything else
    (a string "3", a boolean, "3_0", a blank node) is not one."""
    if not isinstance(v, Literal) or v.datatype not in INTEGER_TYPES or not re.fullmatch(r"[+-]?\d+", str(v)):
        return None
    return int(str(v))


def read_map(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def old_to_new(rows: list[dict]) -> dict[str, str]:
    return {r["baseline_iri"]: r["new_iri"] for r in rows if r.get("new_iri")}


def read_approved(path: Path | None) -> set[str]:
    """No path means nothing is approved. A path that does not exist is an error, not an empty list: a mistyped
    name must not turn the check into one that passes everything or nothing by surprise. A line that is a full IRI
    (with "://") stays whole and approves that IRI only, such as a cited source's page; any other line is an ID."""
    if path is None:
        return set()
    if not path.exists():
        raise FileNotFoundError(f"approved list {path} does not exist")
    lines = [x.strip() for x in path.read_text(encoding="utf-8").splitlines()]
    return {x if "://" in x else local_id(x) for x in lines if x and not x.startswith("#")}


# V1 ---------------------------------------------------------------------------------------------------------------
def read_manifest_list(path: Path = MANIFESTS) -> dict[str, str]:
    """The baseline's manifests, by path under the releases folder, with each manifest's own SHA-256."""
    with path.open(newline="", encoding="utf-8") as fh:
        return {r["manifest"]: r["sha256"] for r in csv.DictReader(fh)}


def baseline_untouched(releases: Path = RELEASES, listed: dict[str, str] | None = None) -> list[str]:
    """``listed`` is the recorded set of manifests; a manifest deleted or edited fails, not only a file one lists."""
    fails = []
    listed = read_manifest_list() if listed is None else listed
    manifests = sorted(releases.rglob("manifest.json"))
    if not manifests:
        return [f"V1: no release manifest found under {releases}"]
    for name, want in sorted(listed.items()):
        m = releases / name
        if not m.exists():
            fails.append(f"V1: manifest {name} is in the recorded list and missing")
        elif hashlib.sha256(m.read_bytes()).hexdigest() != want:
            fails.append(f"V1: manifest {name} differs from its recorded hash")
    for m in manifests:
        try:
            files = json.loads(m.read_text(encoding="utf-8")).get("files", {})
        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError) as e:
            fails.append(f"V1: {m.relative_to(releases).as_posix()} is not a readable manifest ({type(e).__name__})")
            continue
        if not isinstance(files, dict):
            fails.append(f"V1: {m.relative_to(releases).as_posix()} is not a readable manifest (files is not a map)")
            continue
        for name, want in files.items():
            f = m.parent / name
            if not f.exists():
                fails.append(f"V1: {f.relative_to(releases).as_posix()} is listed in its manifest and missing")
            elif hashlib.sha256(f.read_bytes()).hexdigest() != want:
                fails.append(f"V1: {f.relative_to(releases).as_posix()} differs from its manifest hash")
    return fails


# V2 ---------------------------------------------------------------------------------------------------------------
def deprecation_is_true(graph: rdflib.Graph, process: URIRef) -> bool:
    return any(isinstance(flag, Literal) and flag.value is True
               for flag in graph.objects(process, OWL.deprecated))


def nothing_lost(baseline: rdflib.Graph, rows: list[dict], candidate: rdflib.Graph | None = None) -> list[str]:
    """With a candidate, also checks that each living concept is a process in it (it has a level), and that an
    excluded one appears nowhere in it, as subject or as object."""
    fails = []
    procs_c = processes(candidate) if candidate is not None else set()
    seen: dict[str, int] = {}
    news: dict[str, int] = {}
    for r in rows:
        seen[r["baseline_iri"]] = seen.get(r["baseline_iri"], 0) + 1
        if r["status"] not in STATUSES:
            fails.append(f"V2: {r['baseline_iri']} has unknown status {r['status']!r}")
        if r["status"] in KEEPS_IRI:
            new = r.get("new_iri", "")
            if not NEW_IRI.fullmatch(new):
                fails.append(f"V2: {r['baseline_iri']} is {r['status']} but its new IRI {new!r} is not a "
                             f"neutral ID of the form {NEW_PROC}DSBP-P-000123 (DSBP-DEC-0031)")
            news[new] = news.get(new, 0) + 1
            if candidate is not None and URIRef(new) not in procs_c:
                fails.append(f"V2: {r['baseline_iri']} is {r['status']} but its new IRI {local_id(new)} "
                             f"is not a process in the candidate")
            old = URIRef(r["baseline_iri"])
            if candidate is not None and ((old, None, None) in candidate or (None, None, old) in candidate):
                fails.append(f"V2: {r['baseline_iri']} has the new IRI {local_id(new)} but the old IRI is "
                             f"still in the candidate")
            if candidate is not None and URIRef(new) in procs_c:
                dep = deprecation_is_true(candidate, URIRef(new))
                if dep != (r["status"] == "deprecated"):
                    fails.append(f"V2: {local_id(new)} is {r['status']} in the map but "
                                 f"{'is' if dep else 'is not'} owl:deprecated in the candidate")
        if r["status"] == "excluded":
            if not r.get("note", "").strip():
                fails.append(f"V2: {r['baseline_iri']} is excluded with no reason in the note column")
            if r.get("new_iri", "").strip():
                fails.append(f"V2: {r['baseline_iri']} is excluded but still has a new IRI")
            old = URIRef(r["baseline_iri"])
            if candidate is not None and ((old, None, None) in candidate or (None, None, old) in candidate):
                fails.append(f"V2: {r['baseline_iri']} is excluded but is still in the candidate")
    for p in sorted(map(str, processes(baseline))):
        n = seen.get(p, 0)
        if n != 1:
            fails.append(f"V2: {p} has {n} rows in the migration map; it needs exactly one")
    fails += [f"V2: new IRI {x} is given to {n} baseline processes; each needs its own"
              for x, n in sorted(news.items()) if n > 1]
    extra = set(seen) - set(map(str, processes(baseline)))
    fails += [f"V2: map row {x} is not a baseline process" for x in sorted(extra)]
    return fails


KPI_POPULATION_TERMS = frozenset(
    OLD_MODULES + "population/" + name for name in ("includes", "excludes", "populationEvidence")
)


def in_module_term_map(iri: str, ns: rdflib.Namespace) -> bool:
    """The KPI baseline also declares three population properties under a separate namespace."""
    return iri.startswith(str(ns)) or (str(ns) == OLD_MODULES + "kpi/" and iri in KPI_POPULATION_TERMS)


def module_terms(g: rdflib.Graph, ns: rdflib.Namespace = CORE) -> set[URIRef]:
    """The module's own terms under the old module namespace: every subject there with an rdf:type, such as a
    property, a class, a code list's scheme or one of its values. The ontology header's version IRIs have no type and
    stay with the header. The ontology's own IRI (`.../modules/core`, typed as owl:Ontology and as the processes'
    skos:ConceptScheme) is not under the namespace, which ends in a slash, so it is not a module term either: it stays
    for the release batch."""
    return {s for s in g.subjects(RDF.type, None) if isinstance(s, URIRef) and in_module_term_map(str(s), ns)}


def moved_iri(old: str) -> str:
    """Where a module term moves (DSBP-DEC-0091): the new namespace, with the same local path, as V3 and V7 read it."""
    return str(_same_predicate(URIRef(old)))


def new_iri_allowed(old: str, new: str) -> bool:
    """V2 accepts the normal move and the neutral KPI measure IDs approved in DSBP-DEC-0110."""
    if new == moved_iri(old):
        return True
    return old.startswith(OLD_MODULES + "kpi/measure/") and bool(
        re.fullmatch(re.escape(str(DSBP)) + r"measure/DSBP-M-[0-9]{6}", new)
    )


def source_records(g: rdflib.Graph) -> set[URIRef]:
    """The source records under the old source namespace: every subject there typed dcterms:BibliographicResource,
    such as a cited standard or one element of APQC's framework."""
    return {s for s in g.subjects(RDF.type, DCTERMS.BibliographicResource)
            if isinstance(s, URIRef) and str(s).startswith(OLD_SOURCE)}


def moved_source_iri(old: str) -> str:
    """Where a source record moves (DSBP-DEC-0092): the new namespace's source path, with the same local path."""
    return str(_same_predicate(URIRef(old)))


def terms_moved(baseline: rdflib.Graph, term_rows: list[dict], candidate: rdflib.Graph | None = None,
                ns: rdflib.Namespace = CORE) -> list[str]:
    """Part of V2, run when a term map is given: every module term of the baseline has exactly one row; a kept one
    moves to the new namespace with its local path and its types, and its old IRI is gone; an excluded one has a
    reason, no new IRI, and is gone; no row names anything else, and no term is left or minted in the old module
    namespace."""
    fails = []
    terms = {str(t) for t in module_terms(baseline, ns)}
    seen: dict[str, int] = {}
    targets: dict[str, int] = {}
    for r in term_rows:
        old = r["baseline_iri"]
        seen[old] = seen.get(old, 0) + 1
        if r["status"] not in STATUSES:
            fails.append(f"V2: term {old} has unknown status {r['status']!r}")
        if r["status"] in KEEPS_IRI:
            target = r.get("new_iri", "")
            if not new_iri_allowed(old, target):
                fails.append(f"V2: term {old} is {r['status']} but its new IRI {r.get('new_iri', '')!r} is not "
                             f"{moved_iri(old)} (DSBP-DEC-0091) or an allowed KPI measure IRI (DSBP-DEC-0110)")
            else:
                targets[target] = targets.get(target, 0) + 1
                if candidate is not None:
                    want = {_same_predicate(t) for t in baseline.objects(URIRef(old), RDF.type)}
                    got = {_same_predicate(t) for t in candidate.objects(URIRef(target), RDF.type)}
                    if want != got:
                        fails.append(f"V2: term {local_id(old)} is {r['status']} but its new IRI does not carry its "
                                     "types in the candidate")
        if r["status"] == "excluded":
            if not r.get("note", "").strip():
                fails.append(f"V2: term {old} is excluded with no reason in the note column")
            if r.get("new_iri", "").strip():
                fails.append(f"V2: term {old} is excluded but still has a new IRI")
        o = URIRef(old)
        if candidate is not None and ((o, None, None) in candidate or (None, None, o) in candidate
                                      or (None, o, None) in candidate):
            fails.append(f"V2: term {old} has a row in the term map but its old IRI is still in the candidate")
    fails += [f"V2: term {t} has {seen.get(t, 0)} rows in the term map; it needs exactly one"
              for t in sorted(terms) if seen.get(t, 0) != 1]
    fails += [f"V2: {target} is the destination of {n} module terms; each needs its own"
              for target, n in sorted(targets.items()) if n > 1]
    fails += [f"V2: term map row {x} is not a module term of the baseline" for x in sorted(set(seen) - terms)]
    if candidate is not None:
        fails += [f"V2: {t} is a term in the old module namespace, which the term map moves"
                  for t in sorted(map(str, module_terms(candidate, ns))) if t not in seen]
    return fails


def sources_moved(baseline: rdflib.Graph, source_rows: list[dict], candidate: rdflib.Graph | None = None) -> list[str]:
    """Part of V2, run when a source map is given: every source record of the baseline under the old source namespace
    has exactly one row. A kept one either moves to the new namespace with its local path, keeping its types
    (DSBP-DEC-0092), or moved to a public web address, where the candidate holds a source record (batch B6,
    DSBP-DEC-0054); either way its old IRI is gone and no other row moves there. An excluded one has a reason, no new
    IRI, and is gone. An excluded or re-pointed one is not in the candidate under the new source namespace either.
    No row names anything else, and no IRI is left or minted in the old source namespace."""
    fails = []
    records = {str(t) for t in source_records(baseline)}
    seen: dict[str, int] = {}
    news: dict[str, int] = {}
    for r in source_rows:
        old, new = r["baseline_iri"], r.get("new_iri", "").strip()
        seen[old] = seen.get(old, 0) + 1
        if r["status"] not in STATUSES:
            fails.append(f"V2: source {old} has unknown status {r['status']!r}")
        if r["status"] in KEEPS_IRI:
            news[new] = news.get(new, 0) + 1
            if new == moved_source_iri(old):
                if candidate is not None:
                    want = {_same_predicate(t) for t in baseline.objects(URIRef(old), RDF.type)}
                    if want != {_same_predicate(t) for t in candidate.objects(URIRef(new), RDF.type)}:
                        fails.append(f"V2: source {local_id(old)} is {r['status']} but its new IRI does not carry "
                                     f"its types in the candidate")
            elif _is_url(new):
                if candidate is not None and (URIRef(new), RDF.type, DCTERMS.BibliographicResource) not in candidate:
                    fails.append(f"V2: source {local_id(old)} moved to {new}, which is not a source record in the "
                                 f"candidate")
            else:
                fails.append(f"V2: source {old} is {r['status']} but its new IRI {new!r} is neither "
                             f"{moved_source_iri(old)} (DSBP-DEC-0092) nor a public web address")
        if r["status"] == "excluded":
            if not r.get("note", "").strip():
                fails.append(f"V2: source {old} is excluded with no reason in the note column")
            if new:
                fails.append(f"V2: source {old} is excluded but still has a new IRI")
        o = URIRef(old)
        if candidate is not None and ((o, None, None) in candidate or (None, None, o) in candidate):
            fails.append(f"V2: source {old} has a row in the source map but its old IRI is still in the candidate")
        # Checks V3 and V7 read the new-namespace IRI as the baseline record, so a record the map excludes or sends to
        # a web address must not appear there either, as subject or object.
        m = URIRef(moved_source_iri(old))
        if candidate is not None and new != str(m) and ((m, None, None) in candidate or (None, None, m) in candidate):
            fails.append(f"V2: source {local_id(old)} is {r['status']} but is in the candidate under the new source "
                         f"namespace as {m}")
    fails += [f"V2: source {t} has {seen.get(t, 0)} rows in the source map; it needs exactly one"
              for t in sorted(records) if seen.get(t, 0) != 1]
    fails += [f"V2: source map row {x} is not a source record of the baseline" for x in sorted(set(seen) - records)]
    fails += [f"V2: the new IRI {x} is given to {n} sources; each needs its own" for x, n in sorted(news.items())
              if n > 1]
    if candidate is not None:
        left = sorted({str(x) for t in candidate for x in t if isinstance(x, URIRef) and str(x).startswith(OLD_SOURCE)})
        fails += [f"V2: {x} is in the old source namespace, which the source map empties" for x in left
                  if x not in seen]
    return fails


def relationship_records(g: rdflib.Graph) -> set[URIRef]:
    """The relationship records under the old namespace: every subject under its fact or sequence path typed a
    canonical fact or a scoped sequence, in the old module namespace or the new one."""
    types = {CORE.CanonicalFact, CORE.ScopedSequence, DSBP.CanonicalFact, DSBP.ScopedSequence}
    return {s for t in types for s in g.subjects(RDF.type, t)
            if isinstance(s, URIRef) and str(s).startswith((OLD_FACT, OLD_SEQUENCE))}


def _direct(g: rdflib.Graph, fact: URIRef) -> tuple | None:
    """The direct triple a canonical fact records, from its subject, predicate and object, in either namespace."""
    def one(name: str):
        return g.value(fact, CORE[name]) or g.value(fact, DSBP[name])
    s, p, o = one("factSubject"), one("factPredicate"), one("factObject")
    return (s, p, o) if s is not None and p is not None and o is not None else None


def facts_dispositioned(baseline: rdflib.Graph, fact_rows: list[dict], candidate: rdflib.Graph | None = None,
                        rows: list[dict] | None = None) -> list[str]:
    """Part of V2, run when a fact map is given: every canonical fact and scoped sequence of the baseline under the old
    namespace has exactly one row. A kept one moves to the new namespace, keeping its types, and its ends are the new
    IRIs the process map gives the baseline's ends, so the check covers the two ends of every fact the reference keeps
    (skill gap SG-13); a kept fact's direct triple holds. An excluded one has a reason, no new IRI, and is gone, and so
    is the direct triple a fact records. No row names anything else, and no relationship record is left in the old
    namespace. With a candidate, no direct relationship between processes is left without a fact recording it."""
    fails = []
    mapping = old_to_new(rows or [])
    records = {str(t) for t in relationship_records(baseline)}
    seen: dict[str, int] = {}
    news: dict[str, int] = {}

    def moved(x):
        return _same_predicate(URIRef(mapping.get(str(x), str(x)))) if x is not None else None

    def holds(triple) -> bool:
        """The direct triple, its ends at their new IRIs, with its predicate in either namespace."""
        s, p, o = triple
        return any((moved(s), q, moved(o)) in candidate for q in (p, moved(p)))

    for r in fact_rows:
        old, new = r["baseline_iri"], r.get("new_iri", "").strip()
        seen[old] = seen.get(old, 0) + 1
        o = URIRef(old)
        direct = _direct(baseline, o)
        if r["status"] not in {"retained", "excluded"}:
            fails.append(f"V2: fact {old} has status {r['status']!r}; a fact is retained or excluded")
        if r["status"] == "retained":
            news[new] = news.get(new, 0) + 1
            if not new.startswith(str(DSBP)):
                fails.append(f"V2: fact {old} is retained but its new IRI {new!r} is not in the new namespace")
            elif candidate is not None:
                n = URIRef(new)
                want = {_same_predicate(t) for t in baseline.objects(o, RDF.type)}
                if want != {_same_predicate(t) for t in candidate.objects(n, RDF.type)}:
                    fails.append(f"V2: fact {local_id(old)} is retained but its new IRI does not carry its types")
                for name in ("factSubject", "factObject", "earlierProcess", "laterProcess"):
                    end = baseline.value(o, CORE[name])
                    if end is not None and moved(end) not in {candidate.value(n, DSBP[name]),
                                                              candidate.value(n, CORE[name])}:
                        fails.append(f"V2: fact {local_id(old)} is retained but its {name} is not the new IRI of "
                                     f"the baseline's {local_id(str(end))}")
                if direct is not None and not holds(direct):
                    fails.append(f"V2: fact {local_id(old)} is retained but its direct triple is gone")
        if r["status"] == "excluded":
            if not r.get("note", "").strip():
                fails.append(f"V2: fact {old} is excluded with no reason in the note column")
            if new:
                fails.append(f"V2: fact {old} is excluded but still has a new IRI")
            if candidate is not None and direct is not None and holds(direct):
                fails.append(f"V2: fact {local_id(old)} is excluded but its direct triple is still in the candidate")
        if candidate is not None and ((o, None, None) in candidate or (None, None, o) in candidate):
            fails.append(f"V2: fact {old} has a row in the fact map but its old IRI is still in the candidate")
    fails += [f"V2: fact {t} has {seen.get(t, 0)} rows in the fact map; it needs exactly one"
              for t in sorted(records) if seen.get(t, 0) != 1]
    fails += [f"V2: fact map row {x} is not a canonical fact or scoped sequence of the baseline"
              for x in sorted(set(seen) - records)]
    fails += [f"V2: the new IRI {x} is given to {n} facts; each needs its own" for x, n in sorted(news.items())
              if n > 1]
    if candidate is not None:
        left = sorted({str(x) for t in candidate for x in t
                       if isinstance(x, URIRef) and str(x).startswith((OLD_FACT, OLD_SEQUENCE))})
        fails += [f"V2: {x} is in the old namespace's fact or sequence path, which the fact map empties" for x in left
                  if x not in seen]
        fails += unrecorded_relationships(baseline, candidate)
    return fails


def unrecorded_relationships(baseline: rdflib.Graph, candidate: rdflib.Graph) -> list[str]:
    """Part of V2, run with the fact map: every direct triple between two processes with one of the baseline facts'
    predicates, in either namespace, is recorded by a canonical fact node in the candidate, so no relationship enters
    the core without a record (DSBP-DEC-0093). Whether that record carries public evidence is for the relationship
    batch's own check."""
    names = {str(_direct(baseline, f)[1])[len(str(CORE)):] for f in relationship_records(baseline)
             if _direct(baseline, f) is not None}
    procs = processes(candidate)
    recorded = {(s, _same_predicate(p), o) for f in set(candidate.subjects(RDF.type, CORE.CanonicalFact))
                | set(candidate.subjects(RDF.type, DSBP.CanonicalFact)) if (t := _direct(candidate, f)) is not None
                for s, p, o in [t]}
    return [f"V2: the relationship {local_id(str(s))} {n} {local_id(str(o))} has no canonical fact recording it"
            for n in sorted(names) for p in (CORE[n], DSBP[n]) for s, o in sorted(candidate.subject_objects(p))
            if s in procs and o in procs and (s, _same_predicate(p), o) not in recorded]


def split_module_rows(term_rows: list[dict], ns: rdflib.Namespace) -> tuple[list, list, list, list]:
    """A module map's rows by what their baseline IRI names: a term under the module's old namespace, a source record
    under the old source namespace, a process the module places, and anything else."""
    terms, sources, placements, other = [], [], [], []
    for r in term_rows:
        old = r["baseline_iri"]
        (terms if in_module_term_map(old, ns) else sources if old.startswith(OLD_SOURCE)
         else placements if old.startswith(OLD_PROC) else other).append(r)
    return terms, sources, placements, other


def placed(g: rdflib.Graph) -> set[URIRef]:
    """The processes a module places: subjects under a process namespace, old or new, with a statement in the graph.
    The module holds only its placements for them; the processes themselves are the core's."""
    return {s for s in g.subjects() if isinstance(s, URIRef) and str(s).startswith((OLD_PROC, NEW_PROC))}


def placements_moved(baseline: rdflib.Graph, placement_rows: list[dict], candidate: rdflib.Graph,
                     process_rows: list[dict]) -> list[str]:
    """Part of V2 for a module: every process the baseline module places has exactly one row; its new IRI is the one
    the core's process map gives it, and the core keeps that process; in the candidate the new IRI carries exactly the
    baseline's statements, with the module's terms moved, and the old IRI is gone; and the candidate places no other
    process."""
    fails = []
    core_map = {r["baseline_iri"]: r for r in process_rows}
    wanted = {str(s) for s in placed(baseline) if str(s).startswith(OLD_PROC)}
    seen: dict[str, int] = {}
    news: dict[str, int] = {}
    for r in placement_rows:
        old, new = r["baseline_iri"], r.get("new_iri", "").strip()
        seen[old] = seen.get(old, 0) + 1
        news[new] = news.get(new, 0) + 1
        core = core_map.get(old)
        if r["status"] not in KEEPS_IRI:
            fails.append(f"V2: placement of {local_id(old)} has status {r['status']!r}; a placement on a kept process "
                         f"is kept")
        if core is None or core["status"] not in KEEPS_IRI:
            fails.append(f"V2: placement of {local_id(old)} is on a process the core's map does not keep")
        elif new != core["new_iri"]:
            fails.append(f"V2: placement of {local_id(old)} moves to {new!r}, not to {local_id(core['new_iri'])}, "
                         f"the new IRI the core's process map gives it")
        elif _statements(baseline, URIRef(old), {}) != _statements(candidate, URIRef(new), {}):
            fails.append(f"V2: placement of {local_id(old)} (now {local_id(new)}) does not carry the baseline's "
                         f"statements")
        o = URIRef(old)
        if (o, None, None) in candidate or (None, None, o) in candidate:
            fails.append(f"V2: placement of {local_id(old)} has a row but its old IRI is still in the candidate")
    fails += [f"V2: placed process {x} has {seen.get(x, 0)} rows in the module map; it needs exactly one"
              for x in sorted(wanted) if seen.get(x, 0) != 1]
    fails += [f"V2: module map row {x} is not a process the baseline module places" for x in sorted(set(seen) - wanted)]
    fails += [f"V2: the new IRI {x} is given to {n} placements; each needs its own" for x, n in sorted(news.items())
              if n > 1]
    rowed = set(news)
    fails += [f"V2: the candidate places {local_id(str(x))}, which no row of the module map pairs with a placement of "
              f"the baseline" for x in sorted(placed(candidate), key=str) if str(x) not in rowed]
    return fails


# What a retained module term keeps: its labels, definition, notation, scheme, top-concept link and range (DSBP-DEC-0102, review rounds 1 and 2).
KEPT = (SKOS.prefLabel, RDFS.label, SKOS.definition, SKOS.notation, SKOS.inScheme, SKOS.topConceptOf, RDFS.range)


def terms_kept(baseline: rdflib.Graph, term_rows: list[dict], candidate: rdflib.Graph) -> list[str]:
    """Part of V2 for a module: each retained term has, at its new IRI, the baseline's labels (skos:prefLabel and
    rdfs:label), definition, notation, scheme, top-concept link and range, each IRI moved with the module's terms. V3 cannot see these, since its approved list names every term
    whose citation a module batch rewrites."""
    fails = []
    for r in term_rows:
        if r["status"] != "retained" or not r.get("new_iri"):
            continue
        old, new = URIRef(r["baseline_iri"]), URIRef(r["new_iri"])
        for p in KEPT:
            want = {_same_predicate(o) if isinstance(o, URIRef) else o for o in baseline.objects(old, p)}
            if want != set(candidate.objects(new, p)):
                fails.append(f"V2: term {local_id(str(new))} is retained but its {local_id(str(p))} differs from the "
                             f"baseline")
    return fails


def module_moved(baseline: rdflib.Graph, term_rows: list[dict], candidate: rdflib.Graph, process_rows: list[dict],
                 ns: rdflib.Namespace) -> list[str]:
    """V2 for a module after the core: its terms (terms_moved, under the module's old namespace), the source records it
    names under the old source namespace (sources_moved) and its placements (placements_moved), each from its own rows
    of the module's map; a row that names none of these fails."""
    terms, sources, placements, other = split_module_rows(term_rows, ns)
    fails = terms_moved(baseline, terms, candidate, ns)
    fails += terms_kept(baseline, terms, candidate)
    fails += sources_moved(baseline, sources, candidate)
    fails += placements_moved(baseline, placements, candidate, process_rows)
    fails += [f"V2: module map row {r['baseline_iri']} is neither a term, a source record nor a placed process of the "
              f"baseline module" for r in other]
    rowed = {r["baseline_iri"] for r in terms}
    left = sorted({str(x) for t in candidate for x in t if isinstance(x, URIRef) and str(x).startswith(OLD_MODULES)})
    fails += [f"V2: {x} is under an old module namespace" for x in left if x not in rowed]
    # An excluded term or source record must not come back under the new namespace, even carried over whole, which
    # V3 cannot see; and its row must say why it is excluded, since V3 approves its removal by that row alone
    # (decision pack 8, Part 8, under DSBP-DEC-0104; batch B32's quick check, findings 1 and 2).
    used = {x for t in candidate for x in t if isinstance(x, URIRef)}
    for r in terms + sources:
        moved = _same_predicate(URIRef(r["baseline_iri"]))
        if r["status"] != "excluded":
            new = r.get("new_iri", "")
            if new and str(moved) != new and new_iri_allowed(r["baseline_iri"], new) and moved in used:
                fails.append(f"V2: {r['baseline_iri']} has a new neutral IRI {new}, but {moved} is still in the candidate")
            continue
        if moved in used:
            fails.append(f"V2: {r['baseline_iri']} is excluded, but its new IRI {moved} is in the candidate")
        if not (r.get("note") or "").strip():
            fails.append(f"V2: {r['baseline_iri']} is excluded with no note saying why")
    return fails


def integration_terms_moved(baseline: rdflib.Graph, rows: list[dict], candidate: rdflib.Graph) -> list[str]:
    """Check the cross-namespace Integration term ledger against its published predecessor."""
    expected = {
        str(subject) for subject in baseline.subjects(RDF.type, None)
        if isinstance(subject, URIRef) and (subject, RDF.type, DCTERMS.BibliographicResource) not in baseline
    }
    seen = {}
    targets = set()
    findings = []
    for row in rows:
        old, new, status = row["baseline_iri"], row["new_iri"], row["status"]
        seen[old] = seen.get(old, 0) + 1
        if any(not row.get(field, "").strip() for field in ("basis", "note", "decision")):
            findings.append(f"V2: Integration term {old} lacks a disposition record.")
        if status == "modified":
            target = URIRef(new)
            previous_types = set(baseline.objects(URIRef(old), RDF.type))
            if not new.startswith(str(DSBP)) or not previous_types or previous_types != set(
                candidate.objects(target, RDF.type)
            ):
                findings.append(f"V2: Integration successor {new!r} does not preserve the types of {old}.")
            if target in targets:
                findings.append(f"V2: Integration successor {new!r} is assigned more than once.")
            targets.add(target)
        elif status != "excluded" or new:
            findings.append(f"V2: Integration term {old} has an invalid disposition or successor.")
        for related in row["related_reference"].split(" | "):
            if related.startswith(str(DSBP)) and (URIRef(related), RDF.type, None) not in candidate:
                findings.append(f"V2: Integration comparison term {related} is missing.")
    findings.extend(f"V2: Integration term {old} has {seen.get(old, 0)} rows, expected one."
                    for old in sorted(expected) if seen.get(old, 0) != 1)
    findings.extend(f"V2: Integration map contains a row for non-vocabulary IRI {old}."
                    for old in sorted(seen.keys() - expected))
    terms_in_candidate = {str(term) for triple in candidate for term in triple if isinstance(term, URIRef)}
    findings.extend(f"V2: predecessor Integration term {old} remains in the candidate."
                    for old in sorted(expected & terms_in_candidate))
    return findings


# V3 ---------------------------------------------------------------------------------------------------------------
def _same_predicate(p: URIRef) -> URIRef:
    """A module term or a source record moved from the old namespace to the new one with its local path is the same
    IRI for V3 and V7 (DSBP-DEC-0091, DSBP-DEC-0092). A term of any 1.2 module moves the same way: the module segment
    is dropped, so `.../modules/lane/officeLane` is `dsbp:officeLane` (DSBP-DEC-0102). A path in RENAMED_PATHS takes
    its new prefix: `.../modules/system/kind/application` is `dsbp:system-kind/application`."""
    m = OLD_MODULE_TERM.fullmatch(str(p))
    if m:
        module, local = m.group(1), m.group(2)
        for (renamed, prefix), to in RENAMED_PATHS.items():
            if module == renamed and local.startswith(prefix):
                local = to + local[len(prefix):]
        return URIRef(str(DSBP) + local)
    if str(p).startswith(OLD_SOURCE):
        return URIRef(NEW_SOURCE + str(p)[len(OLD_SOURCE):])
    return p


def _statements(g: rdflib.Graph, s, mapping: dict[str, str], ignore: frozenset = frozenset(),
                _path: tuple = ()) -> set[tuple]:
    """A subject's statements, comparable across two graphs: module IRIs move to the new namespace, mapped IRIs to
    their new ones, and a blank-node object becomes its own statements, since its label differs between graphs.
    Two blank nodes with the same content on one property count twice (each statement carries its count), and a
    loop back to a blank node on the path is written as how many steps back it goes."""
    counts: dict[tuple, int] = {}
    ignore = frozenset(map(_same_predicate, ignore))
    path = _path + (s,)
    for p, o in g.predicate_objects(s):
        p = _same_predicate(p)
        if p in ignore:
            continue
        if isinstance(o, URIRef):
            o = _same_predicate(URIRef(mapping.get(str(o), str(o))))
        elif isinstance(o, rdflib.BNode):
            o = (("_:cycle", len(path) - path.index(o)) if o in path
                 else ("_:", frozenset(_statements(g, o, mapping, ignore, path))))
        counts[(p, o)] = counts.get((p, o), 0) + 1
    return {(p, o) if n == 1 else (p, o, n) for (p, o), n in counts.items()}


UNREFERENCED = URIRef("urn:dsbp:v3:blank-nodes-no-named-subject-points-at")


def _others(g: rdflib.Graph, mapping: dict[str, str], ignore: frozenset,
            skip: frozenset = frozenset()) -> dict[URIRef, set]:
    """The statements of every named subject that is not a process, with module IRIs moved to the new namespace.
    A blank node is compared through the subject that points at it. Blank nodes that nothing points at, such as an
    owl:AllDisjointClasses axiom, are compared together, by content and count, under one placeholder subject."""
    procs = processes(g)
    out: dict[URIRef, set] = {}
    for s in set(g.subjects()):
        if not isinstance(s, URIRef) or s in procs or str(s) in mapping or str(s) in skip:
            continue
        stmts = _statements(g, s, mapping, ignore)
        if stmts:
            out[_same_predicate(s)] = stmts
    # Blank nodes no named subject reaches: those nothing points at, and one node of each detached loop.
    reached, todo = set(), [o for s in g.subjects() if isinstance(s, URIRef) for o in g.objects(s, None)
                            if isinstance(o, rdflib.BNode)]
    while todo:
        b = todo.pop()
        if b not in reached:
            reached.add(b)
            todo += [o for o in g.objects(b, None) if isinstance(o, rdflib.BNode)]
    loose = sorted({x for x in g.subjects() if isinstance(x, rdflib.BNode)} - reached, key=str)
    roots = [b for b in loose if (None, None, b) not in g]
    covered = set(roots)
    for b in roots:
        todo = [b]
        while todo:
            x = todo.pop()
            for o in g.objects(x, None):
                if isinstance(o, rdflib.BNode) and o not in covered:
                    covered.add(o)
                    todo.append(o)
    counts: dict = {}
    for b in roots:
        key = frozenset(_statements(g, b, mapping, ignore))
        if key:
            counts[key] = counts.get(key, 0) + 1
    # What is left holds a loop, with any blank nodes hanging off it. Each connected group, followed both ways so no
    # node's label decides where it starts, is read from each of its nodes, since a loop has no first node.
    rest = set(loose) - covered
    while rest:
        group, todo = set(), [min(rest, key=str)]
        while todo:
            x = todo.pop()
            if x in group:
                continue
            group.add(x)
            todo += [o for o in g.objects(x, None) if o in rest] + [y for y in g.subjects(None, x) if y in rest]
        rest -= group
        stmts = frozenset(k for x in group if (k := frozenset(_statements(g, x, mapping, ignore))))
        if stmts:
            key = ("_:loop", stmts)
            counts[key] = counts.get(key, 0) + 1
    if counts:
        out[UNREFERENCED] = {(k, n) for k, n in counts.items()}
    return out


def map_approved_removals(term_rows: list[dict], ns: rdflib.Namespace) -> frozenset:
    """The old IRIs whose removal at the moved IRI a module's map approves, so that its approved list names no 1.2 IRI
    (decision pack 8, Part 8, under DSBP-DEC-0104; batch B32's stack check, minor 2): each term or source record the
    map excludes, each source record it re-points to another IRI, such as a vendor's own page, and the 1.2 module's
    ontology header, whose statements V3 compares on the new header instead."""
    out = {r["baseline_iri"] for r in term_rows if r["status"] == "excluded"}
    out |= {r["baseline_iri"] for r in term_rows if r["baseline_iri"].startswith(OLD_SOURCE) and r.get("new_iri")
            and r["new_iri"] != str(_same_predicate(URIRef(r["baseline_iri"])))}
    out |= {r["baseline_iri"] for r in term_rows if r["status"] in KEEPS_IRI
            and r.get("new_iri") and r["new_iri"] != moved_iri(r["baseline_iri"])
            and new_iri_allowed(r["baseline_iri"], r["new_iri"])}
    return frozenset(out | {str(ns).rstrip("/")})


def only_approved_changed(baseline: rdflib.Graph, candidate: rdflib.Graph, rows: list[dict],
                          approved: set[str], ignore: frozenset = frozenset(), module: bool = False,
                          excluded: frozenset = frozenset(), refs: list[dict] | None = None) -> list[str]:
    """``ignore`` names predicates that a batch changes on every concept by an approved rule, such as
    skos:notation, which the ID batch moves to the migration map (DSBP-DEC-0031). With ``module``, ``rows`` are a
    module's placement rows, and the placed processes' new IRIs are compared through their rows, not as other
    subjects, since the processes themselves live in the core. ``excluded`` names the old IRIs whose removal the
    module's map approves (map_approved_removals): a term or source record among them that the candidate no longer
    holds at its moved IRI is approved by its map row, so the approved list never names it, under the new namespace
    or the old (decision pack 8, Part 8, under DSBP-DEC-0104). ``refs`` maps core process objects from the
    baseline to their current IRIs."""
    mapping = old_to_new([r for r in refs or [] if r["status"] in KEEPS_IRI]) | old_to_new(rows)
    gone = {_same_predicate(URIRef(x)) for x in excluded}
    fails = []
    for r in rows:
        if r["status"] == "excluded" and local_id(r["baseline_iri"]) not in approved:
            fails.append(f"V3: {local_id(r['baseline_iri'])} is excluded but is not on the approved list")
        if r["status"] not in KEEPS_IRI:
            continue
        old, new = URIRef(r["baseline_iri"]), URIRef(r["new_iri"])
        before = _statements(baseline, old, mapping, ignore)
        after = _statements(candidate, new, {}, ignore)
        if before != after and not {local_id(str(old)), local_id(str(new)), str(old), str(new)} & approved:
            fails.append(f"V3: {local_id(str(old))} (now {local_id(str(new))}) changed but is not on the approved list "
                         f"({len(before - after)} statements removed, {len(after - before)} added)")
    known = {r["new_iri"] for r in rows if r.get("new_iri")}
    for s in sorted(processes(candidate), key=str):
        if str(s) in known:
            continue
        if not NEW_IRI.fullmatch(str(s)):
            fails.append(f"V3: {s} is in the candidate but is neither a mapped concept nor a new neutral ID")
        elif local_id(str(s)) not in approved and str(s) not in approved:
            fails.append(f"V3: {local_id(str(s))} is a new concept but is not on the approved list")
    before = _others(baseline, mapping, ignore)
    after = _others(candidate, {}, ignore, frozenset(known) if module else frozenset())
    for s in sorted(set(before) | set(after), key=str):
        # A source record is compared under its new IRI. A record the candidate removes may be approved by its old
        # IRI, as batch B6's list names the records it re-pointed (DSBP-DEC-0054, DSBP-DEC-0092); a record the
        # candidate adds or changes must be approved by its own name.
        names = {local_id(str(s)), str(s)}
        if str(s).startswith(NEW_SOURCE) and not after.get(s):
            names.add(OLD_SOURCE + str(s)[len(NEW_SOURCE):])
        if s in gone and not after.get(s):
            continue
        if before.get(s, set()) != after.get(s, set()) and not names & approved:
            fails.append(f"V3: {s} is not a process, changed, and is not on the approved list "
                         f"({len(before.get(s, set()) - after.get(s, set()))} statements removed, "
                         f"{len(after.get(s, set()) - before.get(s, set()))} added)")
    # A property in both namespaces at once is a half-done move, which the comparison above cannot see.
    for s, p, _ in sorted(candidate):
        if OLD_MODULE_TERM.fullmatch(str(p)) and (s, _same_predicate(p), None) in candidate:
            fails.append(f"V3: {local_id(str(s))} carries {local_id(str(p))} in both the old and the new namespace")
    # Likewise a source record in both namespaces at once (DSBP-DEC-0092).
    for s in sorted({s for s in candidate.subjects() if isinstance(s, URIRef) and str(s).startswith(OLD_SOURCE)},
                    key=str):
        if (_same_predicate(s), None, None) in candidate:
            fails.append(f"V3: the source record {local_id(str(s))} is in both the old and the new namespace")
    return sorted(set(fails), key=fails.index)


# V4 ---------------------------------------------------------------------------------------------------------------
def structure(candidate: rdflib.Graph, shapes: Path | None = None, closure: rdflib.Graph | None = None,
              *, companion_shapes: Path | None = None) -> list[str]:
    """``closure`` is what the candidate requires, such as the working core for a module: the shapes run over the
    candidate and it together, so a shape that reads a core term sees it."""
    fails = []
    procs = processes(candidate)
    parents: dict[URIRef, list] = {s: list(candidate.objects(s, SKOS.broader)) for s in procs}
    for s, ps in parents.items():
        levels = _levels(candidate, s)
        bad = sorted(str(x) for x in levels if _whole(x) is None)
        if bad:
            fails.append(f"V4: {local_id(str(s))} has a level that is not a whole number ({', '.join(bad)})")
        whole = {_whole(x) for x in levels} - {None}
        if len(whole) > 1:
            fails.append(f"V4: {local_id(str(s))} has {len(whole)} different levels; it needs one")
        lv = level(candidate, s)
        if lv is not None and lv < 0:
            fails.append(f"V4: {local_id(str(s))} has a negative level {lv}")
        if lv is not None and lv > 0 and len(ps) != 1:
            fails.append(f"V4: {local_id(str(s))} at level {lv} has {len(ps)} parents; it needs one")
        for p in ps:
            if p not in procs:
                fails.append(f"V4: {local_id(str(s))} sits under {local_id(str(p))}, which is not a process "
                             f"in the candidate")
                continue
            plv = level(candidate, p)
            if lv is not None and plv is not None and lv != plv + 1:
                fails.append(f"V4: {local_id(str(s))} is level {lv} under a level-{plv} parent")
    # Depth-first search over every parent link, not only the first, so a cycle hides behind no second parent.
    state: dict = {}  # absent: not visited; 1: on the current path; 2: done
    cyclic: set = set()
    for root in sorted(procs, key=str):
        if root in state:
            continue
        stack = [(root, iter(parents.get(root, [])))]
        state[root] = 1
        while stack:
            node, it = stack[-1]
            nxt = next(it, None)
            if nxt is None:
                state[node] = 2
                stack.pop()
            elif state.get(nxt) == 1:
                cyclic.add(nxt)
            elif nxt not in state:
                state[nxt] = 1
                stack.append((nxt, iter(parents.get(nxt, []))))
    fails += [f"V4: the hierarchy has a cycle through {local_id(str(s))}" for s in sorted(cyclic, key=str)]
    # skos:narrower is optional, but where it is given it must be the exact inverse of skos:broader.
    for s, n in sorted(candidate.subject_objects(SKOS.narrower)):
        if (n, SKOS.broader, s) not in candidate:
            fails.append(f"V4: {local_id(str(s))} has narrower {local_id(str(n))}, which does not have it as broader")
    if any(True for _ in candidate.triples((None, SKOS.narrower, None))):
        for s, b in sorted(candidate.subject_objects(SKOS.broader)):
            if (b, SKOS.narrower, s) not in candidate:
                fails.append(f"V4: {local_id(str(s))} has broader {local_id(str(b))}, which does not list it as "
                             f"narrower")
    labels: dict[str, list] = {}
    for s in procs:
        prefs = list(candidate.objects(s, SKOS.prefLabel))
        if not [x for x in prefs if str(x).strip()]:
            fails.append(f"V4: {local_id(str(s))} has no preferred label")
        elif any(not str(x).strip() for x in prefs):
            fails.append(f"V4: {local_id(str(s))} has a blank preferred label")
        per_language: dict = {}
        for x in prefs:
            per_language[getattr(x, "language", None)] = per_language.get(getattr(x, "language", None), 0) + 1
        for lang, n in sorted(per_language.items(), key=lambda kv: str(kv[0])):
            if n > 1:
                fails.append(f"V4: {local_id(str(s))} has {n} preferred labels in {lang or 'no language'}; "
                             f"it needs one")
        # One concept's label in two languages, or the same label twice, is not a clash with another concept.
        for lab in {str(x).strip().casefold() for x in prefs if str(x).strip()}:
            labels.setdefault(lab, []).append(local_id(str(s)))
        deprecated = deprecation_is_true(candidate, s)
        defs = [x for x in candidate.objects(s, SKOS.definition) if str(x).strip()]
        if not deprecated and not defs:
            fails.append(f"V4: {local_id(str(s))} has no definition")
        if len(set(candidate.objects(s, SKOS.definition))) > 1:
            fails.append(f"V4: {local_id(str(s))} has {len(set(candidate.objects(s, SKOS.definition)))} "
                         f"definitions; it needs one")
    fails += [f"V4: preferred label {k!r} is shared by {', '.join(sorted(v))}"
              for k, v in labels.items() if len(v) > 1]
    if shapes is not None:
        import pyshacl
        data = candidate if closure is None else candidate + closure
        shape_graph = load(shapes)
        if companion_shapes is not None:
            shape_graph += load(companion_shapes)
        ok, _, text = pyshacl.validate(data, shacl_graph=shape_graph, inference="none", advanced=True)
        if not ok:
            fails.append("V4: SHACL shapes do not conform:\n" + text[:2000])
    return fails


# V5 ---------------------------------------------------------------------------------------------------------------
# Register kinds a cited source's record may name: a company, and the predecessor company, which may not stand in an
# example (DSBP-DEC-0427). A system kind is never exempt.
CITABLE = ("company", "predecessor")


def read_terms(path: Path = TERMS, *, loose: bool = False) -> list[tuple[str, re.Pattern, str]]:
    """Each term as a whole word, with its kind. Only a letter or a digit joins words here, so "XPIMS-based",
    "MPC-owned" and "XPIMS_run" match. With ``loose``, any run of whitespace, hyphens or underscores separates the
    words of a term (LOOSE_SEPARATORS)."""
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    out = []
    for r in rows:
        flags = 0 if r["case_sensitive"].strip().lower() == "yes" else re.IGNORECASE
        body = (r"[\s_-]+".join(re.escape(word) for word in r["term"].split()) if loose
                else re.escape(r["term"]))
        out.append((r["term"], re.compile(r"(?<![A-Za-z0-9])" + body + r"(?![A-Za-z0-9])", flags),
                    r.get("kind", "").strip()))
    return out


def register_terms(register: str = CURRENT_REGISTER) -> list[tuple[str, re.Pattern, str]]:
    """The terms of one release line's register (REGISTERS). A later file's row for a term replaces an earlier one."""
    if register not in REGISTERS:
        raise ValueError(f"no company-terms register for {register!r}; the registers are {sorted(REGISTERS)}")
    terms = []
    for path in REGISTERS[register]:
        rows = read_terms(path, loose=LOOSE_SEPARATORS[register])
        names = {term for term, _, _ in rows}
        terms = [row for row in terms if row[0] not in names] + rows
    return terms


def read_allowed(path: Path = ALLOWED) -> list[re.Pattern]:
    """Phrases in which a register term has a generic meaning, such as "days payable outstanding (DPO)". A
    missing file allows nothing."""
    if not path.exists():
        return []
    with path.open(newline="", encoding="utf-8") as fh:
        return [re.compile(re.escape(r["phrase"]), re.IGNORECASE) for r in csv.DictReader(fh) if r["phrase"].strip()]


def _words(text: str) -> list[str]:
    """An IRI's words, in lower case: split at every mark and at a change of case, so `hasXpimsId`, `xpims-run`
    and `MPCProcess` all hold the word for the term."""
    return [w.casefold() for w in re.findall(r"[A-Z]+(?![a-z])|[A-Z]?[a-z]+|\d+", text)]


def _iri_names(iri: str, term: str) -> bool:
    """Whether an IRI names a register term, in any letter case: the term's words appear in a row among the IRI's
    words, or, for a term of five letters or more, inside one of its runs of letters, as `marathon` does in
    `marathonpetroleum.com`. A shorter term, such as MPC, must stand as a word of its own, so `rmpcx` is not a hit."""
    want = _words(term)
    if not want:
        return False
    have = _words(iri)
    if any(have[i:i + len(want)] == want for i in range(len(have) - len(want) + 1)):
        return True
    flat = "".join(want)
    return len(flat) >= 5 and any(flat in run.casefold() for run in re.findall(r"[A-Za-z0-9]+", iri))


def company_neutral(candidate: rdflib.Graph, terms_path: Path | None = None, allowed_path: Path = ALLOWED,
                    *, packaged_rml_sources=(), register: str = CURRENT_REGISTER) -> list[str]:
    """Every literal of every subject on every property, the ontology header and module properties included.
    skos:example is read for company-built systems, which leave the reference ontology even as examples
    (DSBP-DEC-0006); a company name may stand in an example (GOAL.md, done line 4), and in the title,
    description, publisher, URL or IRI of a cited source, such as a peer's filing. The predecessor company may stand
    only in a cited source's record (DSBP-DEC-0427). The register holds only the commercial products that examples
    once named, and they may stand nowhere, not even in a cited record (DSBP-DEC-0427). ``register`` names the
    release line whose register applies (REGISTERS) and whose working-trace codes V5 looks for (TRACE_CODES): a
    replay of a build made before 1.0.1 passes "1.0.0". ``terms_path`` replaces the register's terms with one file."""
    terms = read_terms(terms_path) if terms_path is not None else register_terms(register)
    codes = TRACE_CODES[register]
    allowed = read_allowed(allowed_path)
    sources = _cited_sources(candidate)
    fails = []
    # IRIs, in every position. A cited source's own IRI, and an IRI given as its identifier, may name the company that
    # published it, such as a peer's filing, but never a company-built system.
    # The exemption holds only in those places: the object of dcterms:source, the subject of any statement about the
    # source (its record, its rdf:type and the rest), and a URIRef given as its identifier; never for an IRI this
    # project or its predecessor minted, and never for an IRI the ontology models (_cited_sources). The same IRI as
    # the object of any other statement is not exempt.
    seen = set()
    reported = set()
    for s, p, o in sorted(candidate, key=lambda x: (str(x[0]), str(x[1]), str(x[2]))):
        datatype = o.datatype if isinstance(o, Literal) else None
        for iri, cited in ((s, s in sources), (p, False), (datatype, False),
                           (o, (p == DCTERMS.source and o in sources) or (s in sources and p == DCTERMS.identifier))):
            if not isinstance(iri, URIRef):
                continue
            cited = cited and not MINTED.match(str(iri))
            # Scan each use once. A citation can also appear in an ordinary, non-exempt statement.
            occurrence = (iri, cited)
            if occurrence in seen:
                continue
            seen.add(occurrence)
            for term, _, kind in terms:
                if (kind in CITABLE and cited) or (iri, term) in reported or not _iri_names(str(iri), term):
                    continue
                reported.add((iri, term))
                fails.append(f"V5: the IRI {iri} contains {term!r}")
    for s, prop, o in sorted(candidate, key=lambda x: (str(x[0]), str(x[1]), str(x[2]))):
        if not isinstance(o, Literal):
            continue
        text = str(o)
        citation = s in sources and prop in (DCTERMS.title, DCTERMS.description, DCTERMS.publisher, DCTERMS.identifier)
        local_source = prop == RML_SOURCE and text in packaged_rml_sources
        hit = next((match for pattern in codes if (match := pattern.search(text))), None)
        if hit is None and not citation and not local_source and prop != SKOS.example:
            hit = TRACE_FILE.search(WEB_ADDRESS.sub(" ", text))
        if hit:
            fails.append(f"V5: {local_id(str(s))} {prop.n3(candidate.namespace_manager)} carries the working "
                         f"trace {hit.group(0)!r}, which a reader outside the predecessor cannot follow")
        for rx in allowed:
            text = rx.sub(" ", text)
        # A cited source's own words and address (citation, above): a peer's filing may name the peer (DSBP-DEC-0002).
        for term, rx, kind in terms:
            if o.language and _iri_names(o.language, term):
                fails.append(f"V5: {local_id(str(s))} {prop.n3(candidate.namespace_manager)} "
                             f"has a language tag containing {term!r}")
            if (kind == "company" and prop == SKOS.example) or (kind in CITABLE and citation):
                continue
            if rx.search(text):
                fails.append(f"V5: {local_id(str(s))} {prop.n3(candidate.namespace_manager)} "
                             f"contains {term!r}")
    return fails


# V6 ---------------------------------------------------------------------------------------------------------------
def _filled(g: rdflib.Graph, s: URIRef, p: URIRef) -> bool:
    return any(str(o).strip() for o in g.objects(s, p))


def _is_url(x) -> bool:
    return str(x).lower().startswith(("http://", "https://")) and not MINTED.match(str(x))


def _cited_sources(g: rdflib.Graph) -> set:
    """The objects of dcterms:source that are sources and not part of the ontology (V5). A subject that cites itself
    is not a source, and neither is an IRI that is the subject of a statement in OWL or SKOS or of a class or property
    axiom, or that has a type from OWL, SKOS or RDF Schema: a concept, class, property or ontology header."""
    def models(x) -> bool:
        for p, o in g.predicate_objects(x):
            if p in MODELING or str(p).startswith((str(OWL), str(SKOS))):
                return True
            if p == RDF.type and (o in MODELING_TYPES or str(o).startswith((str(OWL), str(SKOS)))):
                return True
        return False
    return {o for s, o in g.subject_objects(DCTERMS.source) if o != s and not models(o)}


def _is_date(text: str) -> bool:
    """A real calendar date written YYYY-MM-DD: 2026-02-31 is not one."""
    if not ISO_DATE.fullmatch(text):
        return False
    try:
        datetime.date.fromisoformat(text)
    except ValueError:
        return False
    return True


def _public(g: rdflib.Graph, src: URIRef) -> list[str]:
    """What a source lacks to count as public evidence. The URL is a dcterms:identifier that is a web address, or
    else the source's own IRI; an IRI this project or its predecessor minted is not a place a reader can go."""
    ids = [str(x) for x in g.objects(src, DCTERMS.identifier)]
    if INTERNAL_IRI.search(str(src)) or any(INTERNAL_SOURCE.search(x) for x in [str(src)] + ids):
        return ["a public source (this one is internal)"]
    missing = []
    if not _filled(g, src, DCTERMS.title):
        missing.append("title")
    if not _filled(g, src, DCTERMS.publisher):
        missing.append("publisher")
    if not any(_is_url(x) for x in ids) and not _is_url(src):
        missing.append("URL")
    if not _filled(g, src, DCTERMS.hasVersion) and not _filled(g, src, DCTERMS.issued):
        missing.append("version or issue date")
    if not any(_is_date(str(o).strip()) for o in g.objects(src, DSBP.accessDate)):
        missing.append("access date (as a date, such as 2026-11-27)")
    return missing


def require_public_bibliography(graph: rdflib.Graph, source: URIRef) -> None:
    """Refuse a proposed citation without an identified public bibliography record."""
    if (source, RDF.type, DCTERMS.BibliographicResource) not in graph:
        raise ValueError(f"No selected bibliography record for {source}.")
    if missing := _public(graph, source):
        raise ValueError(f"The bibliography for {source} lacks {', '.join(missing)}.")


def reuse_public_bibliography(consumer: rdflib.Graph, owner: rdflib.Graph, source: URIRef) -> None:
    """Keep the citation and let the named owner supply the public source record."""
    if (source, RDF.type, DCTERMS.BibliographicResource) not in owner or _public(owner, source):
        raise ValueError(f"The owning module must supply the complete public bibliography for {source}.")
    if (None, DCTERMS.source, source) not in consumer:
        raise ValueError(f"The consumer must cite the shared source {source}.")
    local = set(consumer.predicate_objects(source))
    shared = set(owner.predicate_objects(source))
    local_edition = {fact for fact in local if fact[0] != DSBP.accessDate}
    shared_edition = {fact for fact in shared if fact[0] != DSBP.accessDate}
    if local_edition != shared_edition:
        raise ValueError(f"Shared source metadata does not agree for {source}.")
    consumer.remove((source, None, None))


def package_bibliography(graphs: dict[str, rdflib.Graph], dependencies: dict[str, set[str]]) -> list[str]:
    """Require one source owner and a direct dependency for each cross-module citation."""
    owners = {}
    failures = []
    for module, graph in sorted(graphs.items()):
        for source in sorted(set(graph.subjects(RDF.type, DCTERMS.BibliographicResource)), key=str):
            if source in owners:
                failures.append(f"{source}: bibliography is declared by {owners[source]} and {module}.")
            else:
                owners[source] = module
    for module, graph in sorted(graphs.items()):
        for source in sorted(set(graph.objects(None, DCTERMS.source)), key=str):
            owner = owners.get(source)
            if owner is None:
                failures.append(f"{module}: no selected bibliography record for {source}.")
            elif owner != module and owner not in dependencies[module]:
                failures.append(f"{module}: declare {owner} as a direct bibliography dependency for {source}.")
    return failures


def _unmoved(iri: str, ns: rdflib.Namespace) -> str:
    """The old module namespace's IRI that _same_predicate moves to ``iri``, a renamed path (RENAMED_PATHS) included."""
    if not iri.startswith(str(DSBP)):
        return iri
    local, module = iri[len(str(DSBP)):], str(ns)[len(OLD_MODULES):].rstrip("/")
    for (renamed, prefix), to in RENAMED_PATHS.items():
        if module == renamed and local.startswith(to):
            local = prefix + local[len(to):]
    return str(ns) + local


def evidence(baseline: rdflib.Graph, candidate: rdflib.Graph, rows: list[dict],
             ns: rdflib.Namespace = CORE, records: rdflib.Graph | None = None) -> list[str]:
    """V6. A module may cite a source whose record is the core's, so a module run passes the core in `records` too."""
    records = candidate if records is None else records
    back = {r["new_iri"]: r["baseline_iri"] for r in rows if r.get("new_iri")}
    fails = []
    for s in sorted(set(candidate.subjects(SKOS.definition, None)), key=str):
        new_defs = set(candidate.objects(s, SKOS.definition))
        # The same concept in the baseline: by the map, under the same IRI, or moved from the old module namespace.
        olds = [back.get(str(s)), str(s), _unmoved(str(s), ns)]
        if any(o and set(baseline.objects(URIRef(o), SKOS.definition)) == new_defs for o in olds):
            continue  # definition unchanged: the predecessor's provenance stands
        problems = [(src, _public(records, src)) for src in candidate.objects(s, DCTERMS.source)]
        internal = [src for src, miss in problems if miss == ["a public source (this one is internal)"]]
        if internal:
            fails.append(f"V6: {local_id(str(s))} has a new or changed definition that still cites an internal "
                         f"source ({', '.join(local_id(str(x)) for x in internal)})")
        elif not any(not miss for _, miss in problems):
            detail = "; ".join(f"{local_id(str(src))} lacks {', '.join(m)}" for src, m in problems) or "no source"
            fails.append(f"V6: {local_id(str(s))} has a new or changed definition without a complete public "
                         f"source ({detail})")
    return fails


def profile_evidence(candidate: rdflib.Graph, records: rdflib.Graph, module: str) -> list[str]:
    """V6 for a header-only profile. Require a public record for every declared artifact."""
    header = URIRef(str(DSBP) + "modules/" + module)
    citations = set(candidate.objects(header, DCTERMS.source))
    if not citations:
        return [f"V6: {module} profile header needs a public source"]
    failures = []
    for source in sorted(citations, key=str):
        if not isinstance(source, URIRef):
            failures.append(f"V6: {module} profile source must be an IRI")
            continue
        missing = _public(records, source)
        if missing:
            failures.append(f"V6: {module} profile source {source} lacks {', '.join(missing)}")
    return failures


def core_history(path: Path = CORE_HISTORY) -> rdflib.Graph:
    """The Core's history notes as a graph, read from the migration record that keeps them (DSBP-DEC-0427)."""
    graph = rdflib.Graph()
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            graph.add((URIRef(row["subject"]), URIRef(row["property"]),
                       Literal(row["value"], lang=row["language"] or None)))
    return graph


# V7 ---------------------------------------------------------------------------------------------------------------
def read_removals(path: Path | None) -> set[str]:
    """Approved removals, one per line as `<subject> <property> <object>` in old local IDs."""
    if path is None:
        return set()
    return {" ".join(x.split()) for x in path.read_text(encoding="utf-8").splitlines()
            if x.strip() and not x.strip().startswith("#")}


def relationships_kept(baseline: rdflib.Graph, candidate: rdflib.Graph, rows: list[dict],
                       removals: set[str] = frozenset()) -> list[str]:
    """Every statement is checked, an approved concept's too: a rename or a move does not license losing a
    dependency. A statement may go only when one end is excluded, or when ``removals`` names it."""
    mapping = old_to_new(rows)
    excluded = {r["baseline_iri"] for r in rows if r["status"] == "excluded"}
    procs = processes(baseline)
    fails = []
    for s, p, o in sorted(baseline):
        if s in procs and o in procs and (str(p).startswith(str(CORE)) or p == SKOS.related):
            if str(s) in excluded or str(o) in excluded:
                continue
            if f"{local_id(str(s))} {local_id(str(p))} {local_id(str(o))}" in removals:
                continue
            ns, no = URIRef(mapping.get(str(s), "")), URIRef(mapping.get(str(o), ""))
            if (ns, p, no) not in candidate and (ns, _same_predicate(p), no) not in candidate:
                fails.append(f"V7: {local_id(str(s))} {local_id(str(p))} {local_id(str(o))} is gone")
    return fails


# V8 ---------------------------------------------------------------------------------------------------------------
# Datatypes XML Schema defines that the OWL 2 datatype map leaves out, which HermiT therefore refuses (V8).
NOT_OWL2_DATATYPES = {XSD.date, XSD.time, XSD.gYear, XSD.gYearMonth, XSD.gMonth, XSD.gMonthDay, XSD.gDay,
                      XSD.duration, XSD.yearMonthDuration, XSD.dayTimeDuration}


def logic(candidate: rdflib.Graph) -> list[str]:
    try:
        import owlready2
    except ImportError:
        return ["V8: owlready2 is not installed, so the reasoner did not run"]
    g = rdflib.Graph()
    for t in candidate.triples((None, None, None)):
        if t[1] == OWL.imports:  # the reasoner reads this file alone; an import would fetch from the web or fail
            continue
        if t[1] == RDFS.range and t[2] in NOT_OWL2_DATATYPES:
            # HermiT refuses a datatype outside the OWL 2 datatype map, such as xsd:date (the party module's validFrom,
            # batch B32). The reasoner reads such a range as rdfs:Literal: a weaker axiom, so it can miss a clash of
            # date values but never reports a false one.
            t = (t[0], t[1], RDFS.Literal)
        g.add(t)
    with tempfile.TemporaryDirectory() as tmp:
        nt = Path(tmp) / "candidate.nt"
        g.serialize(nt, format="nt", encoding="utf-8")
        world = owlready2.World()
        try:
            # Load from an open file: owlready2 cannot open a file: URI with a drive letter on Windows.
            with open(nt, "rb") as f:
                onto = world.get_ontology("https://w3id.org/ds-bp/v8-candidate/").load(fileobj=f, format="ntriples")
        except Exception as e:  # noqa: BLE001 - a file the loader cannot read is a failure, not a crash
            return [f"V8: the candidate could not be loaded for the reasoner ({type(e).__name__}: {e})"]
        try:
            with onto:
                owlready2.sync_reasoner_hermit(world, infer_property_values=False, debug=0)
        except owlready2.OwlReadyInconsistentOntologyError:
            return ["V8: the reasoner found the candidate inconsistent"]
        except (owlready2.OwlReadyJavaError, FileNotFoundError, OSError) as e:
            return [f"V8: the reasoner could not run ({type(e).__name__}); HermiT needs a working Java"]
        except Exception as e:  # noqa: BLE001 - a file the loader cannot read is a failure, not a crash
            return [f"V8: the candidate could not be loaded for the reasoner ({type(e).__name__}: {e})"]
        bad = list(world.inconsistent_classes())
        return [f"V8: class {c} is unsatisfiable" for c in bad]


# V9 ---------------------------------------------------------------------------------------------------------------
def _cell(term) -> str:
    """A result value as an answer file writes it: an IRI or a literal's text; an unbound value is empty."""
    return "" if term is None else str(term)


def read_answer(path: Path) -> tuple[list[str], list[tuple]]:
    with path.open(newline="", encoding="utf-8") as fh:
        rows = list(csv.reader(fh))
    return (rows[0], [tuple(r) for r in rows[1:]]) if rows else ([], [])


def valid_fixture_namespace(namespace: object) -> bool:
    prefix = "https://example.org/"
    return (isinstance(namespace, str) and namespace.startswith(prefix)
            and len(namespace) > len(prefix) and namespace.endswith("/")
            and not any(character.isspace() for character in namespace))


def fixture_defects(fixture: rdflib.Graph, reference: rdflib.Graph, local_namespace: str,
                    register: str = CURRENT_REGISTER) -> list[str]:
    """Check a local example before loading it with the company-neutral reference. ``register`` names the
    company-terms register V5 applies (REGISTERS)."""
    if not valid_fixture_namespace(local_namespace):
        raise ValueError("A local fixture needs a dedicated example namespace.")
    declared = set(reference.subjects())
    schemes = set(reference.subjects(RDF.type, SKOS.ConceptScheme))
    concepts = {concept for scheme in schemes for concept in (
        *reference.subjects(SKOS.inScheme, scheme), *reference.subjects(SKOS.topConceptOf, scheme),
        *reference.objects(scheme, SKOS.hasTopConcept))}
    hierarchy = {SKOS.broader, SKOS.narrower, SKOS.broaderTransitive, SKOS.narrowerTransitive,
                 SKOS.broadMatch, SKOS.narrowMatch, SKOS.hasTopConcept}
    schema_properties = {RDFS.subClassOf, RDFS.subPropertyOf, RDFS.domain, RDFS.range}
    schema_types = {RDF.Property, RDFS.Class, RDFS.Datatype}
    defects = set()
    for subject, predicate, value in fixture:
        if not isinstance(subject, URIRef) or not str(subject).startswith(local_namespace) or subject in declared:
            defects.add(f"Fixture statement outside its local namespace: {subject}")
        for term in (subject, predicate, value):
            iri = term.datatype if isinstance(term, Literal) else term
            if isinstance(iri, URIRef) and MINTED.match(str(iri)):
                if not str(iri).startswith(str(DSBP)) or iri not in declared:
                    defects.add(f"Unpublished reference term: {iri}")
        if (predicate in (SKOS.inScheme, SKOS.topConceptOf) and value in schemes
                or predicate in hierarchy and value in concepts):
            defects.add(f"Fixture changes a governed concept scheme: {predicate} {value}")
        if (predicate in schema_properties or str(predicate).startswith(str(OWL))
                or predicate == RDF.type and (value in schema_types or str(value).startswith(str(OWL)))):
            defects.add(f"Fixture declares schema: {subject} {predicate} {value}")
    return sorted(defects | set(company_neutral(fixture, register=register)))


def query_rows(result):
    """Return the columns and RDF values of a SELECT or the boolean row of an ASK."""
    if result.type == "ASK":
        return ["answer"], [(Literal(result.askAnswer),)]
    if result.type != "SELECT":
        raise ValueError("A competency question needs an ASK or SELECT query.")
    return list(map(str, result.vars)), result


def answer_rows(graph: rdflib.Graph, query: str) -> tuple[list[str], list[tuple]]:
    """The query's columns and rows as its answer file records them."""
    columns, rows = query_rows(graph.query(query))
    return columns, [tuple(_cell(value) for value in row) for row in rows]


def question_graph(graph: rdflib.Graph, query: Path) -> rdflib.Graph:
    """Build the temporary CONSTRUCT result when the question supplies a preparation query."""
    folder = query.resolve().parent.parent / "preparations"
    preparation = folder / query.name
    for line in query.read_text(encoding="utf-8").splitlines():
        if line.startswith("# Prepare: "):
            name = line.removeprefix("# Prepare: ").strip()
            if not re.fullmatch(r"[a-z0-9][a-z0-9-]*\.rq", name):
                raise ValueError(f"{query.name}: invalid preparation filename.")
            preparation = folder / name
            if not preparation.is_file():
                raise ValueError(f"{query.name}: missing preparation {name}.")
            break
        if line.strip() and not line.startswith("#"):
            break
    if not preparation.is_file():
        return graph
    result = graph.query(preparation.read_text(encoding="utf-8"))
    if result.type != "CONSTRUCT" or result.graph is None:
        raise ValueError(f"{preparation.name}: question preparation must return a CONSTRUCT graph.")
    return result.graph


def competency_questions(graph: rdflib.Graph, queries: Path, answers: Path, only: list[str] | None = None,
                         *, control_checked: frozenset[str] = frozenset()) -> list[str]:
    """Each `*.rq` under ``queries`` has an answer file of the same name under ``answers`` (`.csv`: a header of the
    query's variables, then one row per expected result, values as IRIs or literal text), and the query run on the
    graph returns exactly those rows, in any order. Missing files and invalid queries fail. An empty answer
    requires a passing counterexample in ``control_checked``. The KPI waiting list has its own check for waiting
    notes. With ``only``, run the listed queries and require that they all exist."""
    fails = []
    qs = {p.stem: p for p in sorted(queries.glob("*.rq"))}
    ans = {p.stem: p for p in sorted(answers.glob("*.csv"))}
    if only is not None:
        fails += [f"V9: query {n} is listed but has no query file" for n in only if n not in qs]
        qs = {n: p for n, p in qs.items() if n in only}
        ans = {n: p for n, p in ans.items() if n in only}
    if not qs:
        return fails or [f"V9: no competency-question query under {queries}"]
    fails += [f"V9: answer {n}.csv has no query" for n in sorted(set(ans) - set(qs))]
    for name, path in qs.items():
        if name not in ans:
            fails.append(f"V9: query {name}.rq has no answer file")
            continue
        head, want = read_answer(ans[name])
        waiting_list = name == "q33c-waiting-links" and head == ["notation"]
        if not want and not (head and (name in control_checked or waiting_list)):
            fails.append(f"V9: answer {name}.csv records no rows, which would prove nothing")
            continue
        try:
            names, got = answer_rows(question_graph(graph, path), path.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001 - a query that does not run is a failure, not a crash
            fails.append(f"V9: query {name}.rq does not run ({type(e).__name__}: {e})")
            continue
        if names != head:
            fails.append(f"V9: query {name}.rq returns the variables {names}, not the answer's {head}")
        elif sorted(got) != sorted(want):
            missing, extra = sorted(set(want) - set(got)), sorted(set(got) - set(want))
            fails.append(f"V9: query {name}.rq returns {len(got)} rows, not the {len(want)} its answer records "
                         f"({len(missing)} missing, {len(extra)} not expected)")
        elif name == "q33c-waiting-links" and not want:
            if any(str(note).startswith("Waiting link") for note in graph.objects(None, SKOS.editorialNote)):
                fails.append(f"V9: query {name}.rq returns no rows but the graph carries a waiting-link note")
    return fails


_PREFIXES = {"skos": str(SKOS), "dcterms": str(DCTERMS), "rdfs": str(RDFS), "owl": str(OWL), "rdf": str(RDF),
             "core": str(CORE), "dsbp": str(DSBP)}


def expand(name: str) -> URIRef:
    """A predicate given on the command line, as a full IRI or as prefix:name with a known prefix."""
    if name.startswith(("http://", "https://")):
        return URIRef(name)
    prefix, sep, rest = name.partition(":")
    if not sep or prefix not in _PREFIXES:
        raise ValueError(f"--ignore {name!r}: give a full IRI or one of {', '.join(sorted(_PREFIXES))}:<name>")
    return URIRef(_PREFIXES[prefix] + rest)


def module_questions(candidate: Path) -> list[str] | None:
    """The queries a module's manifest lists for its competency questions (`questions`: question number to query
    names), so that V9 in module mode runs only those; None when the module has no manifest or lists none."""
    manifest = candidate.parent / "manifest.json"
    if not manifest.exists():
        return None
    questions = json.loads(manifest.read_text(encoding="utf-8")).get("questions")
    return None if not questions else sorted(n for names in questions.values() for n in names)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--candidate", type=Path)
    ap.add_argument("--map", type=Path)
    ap.add_argument("--release-tree", type=Path, help="run all nine Core checks on a verified package selection")
    ap.add_argument("--package-index", type=Path, help="the index for --release-tree")
    ap.add_argument("--kpionto-source", type=Path, help="pinned publisher RDF for the packaged KPI mapping")
    ap.add_argument("--fibo-caa-source", type=Path, help="pinned publisher RDF/XML for the packaged Party mapping")
    ap.add_argument("--qudt-source-dir", type=Path, help="directory with the two pinned QUDT publisher files")
    ap.add_argument("--preview", action="store_true", help="allow an explicitly marked package preview")
    ap.add_argument("--approved", type=Path)
    ap.add_argument("--term-map", type=Path,
                    help="the module terms' map (migration/core-term-map.csv); V2 then checks their move too")
    ap.add_argument("--source-map", type=Path,
                    help="the source records' map (migration/core-source-map.csv); V2 then checks their move too")
    ap.add_argument("--fact-map", type=Path,
                    help="the canonical facts' and scoped sequences' map (migration/core-fact-map.csv); V2 then checks "
                         "their dispositions too")
    ap.add_argument("--shapes", type=Path)
    ap.add_argument("--value-stream-shapes", type=Path,
                    help="companion shapes for the data-product fixture; defaults beside the selected core")
    ap.add_argument("--removals", type=Path, help="approved removals of statements, one `S P O` per line (V7)")
    ap.add_argument("--baseline", type=Path,
                    help="the baseline release file; by default the core's, or the module's with --module")
    ap.add_argument("--module", choices=sorted(MODULE_BASELINES),
                    help="check a module after the core: the candidate is the module's file, --term-map its map")
    ap.add_argument("--core", type=Path, default=WORKING_CORE,
                    help="with --module: working core for V4, V6 and V9, and V8 for a profile fixture")
    ap.add_argument("--source-records", action="append", type=Path, default=[],
                    help="with --module: a required module that supplies public source records (V6)")
    ap.add_argument("--queries", type=Path, help="the competency questions' queries (V9)")
    ap.add_argument("--answers", type=Path, help="the competency questions' expected answers (V9)")
    ap.add_argument("--query-fixture", type=Path, help="example RDF for the profile checks V4, V5, V8 and V9")
    ap.add_argument("--fixture-namespace", help="dedicated example namespace for a Party fixture")
    ap.add_argument("--ignore", nargs="*", default=[],
                    help="predicates V3 leaves out, as full IRIs or skos:/dcterms:/rdfs:/owl: names, such as "
                         "skos:notation, which the ID batch moves to the migration map (DSBP-DEC-0031)")
    ap.add_argument("--skip", nargs="*", default=[], help="check IDs to skip, such as V8")
    ap.add_argument("--company-terms-register", choices=sorted(REGISTERS),
                    help=f"the release line whose company-terms register V5 applies, {CURRENT_REGISTER} by default; "
                         "a build made for an earlier line names that line (DSBP-DEC-0427)")
    a = ap.parse_args(argv)
    if a.release_tree or a.package_index:
        if not a.release_tree or not a.package_index:
            ap.error("Supply the release tree and package index together.")
        options = {"release_tree", "package_index", "preview", "core", "kpionto_source", "fibo_caa_source", "qudt_source_dir"}
        if a.core != WORKING_CORE or any(value for key, value in vars(a).items() if key not in options):
            ap.error("Packaged Core checks use committed inputs and run all nine gates.")
        if __package__:
            from . import packaged_core
        else:
            import packaged_core
        try:
            return packaged_core.run(sys.modules[__name__], a.release_tree, a.package_index,
                                     preview=a.preview, kpionto_source=a.kpionto_source,
                                     fibo_caa_source=a.fibo_caa_source, qudt_source_dir=a.qudt_source_dir)
        except (OSError, ValueError, KeyError) as error:
            ap.exit(2, f"{error}\n")
    if a.preview or a.kpionto_source or a.fibo_caa_source or a.qudt_source_dir or not a.candidate or not a.map:
        ap.error("Provide --candidate and --map for working-graph checks, or use --release-tree.")
    if a.module and not a.term_map:
        ap.error("--module needs --term-map, the module's map")
    fixture_modules = {"data-product", "party"}
    if a.fixture_namespace is not None and (a.module != "party" or not valid_fixture_namespace(a.fixture_namespace)):
        ap.error("--fixture-namespace needs --module party and a dedicated example namespace.")
    if a.module in fixture_modules and not a.query_fixture:
        ap.error(f"--module {a.module} needs --query-fixture")
    if a.query_fixture and a.module not in fixture_modules:
        ap.error("--query-fixture is available only for profile modules with example competency data")
    if a.query_fixture and (not all((a.shapes, a.queries, a.answers)) or {"V4", "V5", "V9"} & set(a.skip)):
        ap.error("--query-fixture needs shapes, queries and answers, with V4, V5 and V9 enabled")
    if a.query_fixture and a.shapes.resolve() != a.candidate.with_name(f"{a.module}-shapes.ttl").resolve():
        ap.error("--query-fixture needs the profile shapes beside the candidate")

    companion_shapes = None
    if a.module == "data-product":
        companion_shapes = a.value_stream_shapes or a.core.resolve().parents[1] / "value-stream/value-stream-shapes.ttl"
        if not companion_shapes.is_file():
            ap.error("data-product needs Value Stream shapes beside the selected core or via --value-stream-shapes")
    elif a.value_stream_shapes:
        ap.error("--value-stream-shapes is available only with --module data-product")

    baseline_path = a.baseline or (MODULE_BASELINES[a.module] if a.module else BASELINE_CORE)
    baseline, candidate, rows = load(baseline_path), load(a.candidate), read_map(a.map)
    approved = read_approved(a.approved)
    removals = read_removals(a.removals)
    ignore = frozenset(expand(x) for x in a.ignore)
    fixture = load(a.query_fixture) if a.query_fixture else None
    validation_graph = candidate + fixture if fixture is not None else candidate

    def v9() -> list[str]:
        if not (a.queries and a.answers):
            return ["V9: no competency-question queries and answers given (--queries, --answers)"]
        if a.module:
            return competency_questions(validation_graph + core, a.queries, a.answers, module_questions(a.candidate))
        return competency_questions(candidate, a.queries, a.answers)

    if a.module:
        ns = module_namespace(a.module)
        core = load(a.core)
        records = candidate + core
        for path in a.source_records:
            records += load(path)
        term_rows = read_map(a.term_map)
        placements = split_module_rows(term_rows, ns)[2]
        excluded = map_approved_removals(term_rows, ns)
        def v4() -> list[str]:
            if a.module == "party":
                namespace = a.fixture_namespace or "https://example.org/dsbp/party/"
                register = a.company_terms_register or CURRENT_REGISTER
                if findings := fixture_defects(fixture, records, namespace, register):
                    return [f"V4: {finding}" for finding in findings]
            return structure(validation_graph, a.shapes, core, companion_shapes=companion_shapes)

        checks = {
            "V1": lambda: baseline_untouched(),
            "V2": lambda: module_moved(baseline, term_rows, candidate, rows, ns),
            "V3": lambda: only_approved_changed(baseline, candidate, placements, approved, ignore, module=True,
                                                excluded=excluded, refs=rows),
            "V4": v4,
            "V5": lambda: company_neutral(validation_graph, register=a.company_terms_register or CURRENT_REGISTER),
            "V6": lambda: (profile_evidence(candidate, records, a.module) if a.module == "data-product" else
                           evidence(baseline, candidate, term_rows, ns, records)),
            "V7": lambda: relationships_kept(baseline, candidate, placements, removals),
            # Party dates are validated by SHACL. HermiT's OWL 2 datatype map does not accept xsd:date assertions.
            "V8": lambda: logic(validation_graph + core if a.module == "data-product"
                                else candidate + core if a.module == "party" else candidate),
            "V9": v9,
        }
        return _run(checks, a.skip)
    checks = {
        "V1": lambda: baseline_untouched(),
        "V2": lambda: nothing_lost(baseline, rows, candidate) + (
            terms_moved(baseline, read_map(a.term_map), candidate) if a.term_map else []) + (
            sources_moved(baseline, read_map(a.source_map), candidate) if a.source_map else []) + (
            facts_dispositioned(baseline, read_map(a.fact_map), candidate, rows) if a.fact_map else []),
        "V3": lambda: only_approved_changed(baseline, candidate, rows, approved, ignore),
        "V4": lambda: structure(candidate, a.shapes),
        "V5": lambda: company_neutral(candidate, register=a.company_terms_register or CURRENT_REGISTER),
        "V6": lambda: evidence(baseline, candidate, rows),
        "V7": lambda: relationships_kept(baseline, candidate, rows, removals),
        "V8": lambda: logic(candidate),
        "V9": v9,
    }
    return _run(checks, a.skip)


def _run(checks: dict, skip: list[str]) -> int:
    failed = 0
    for cid, fn in checks.items():
        if cid in skip:
            print(f"{cid}: skipped")
            continue
        fails = fn()
        print(f"{cid}: {'pass' if not fails else f'FAIL ({len(fails)})'}")
        for f in fails[:50]:
            print("   ", f)
        if len(fails) > 50:
            print(f"    ... and {len(fails) - 50} more")
        failed += bool(fails)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
