"""Apply the KPI process-link decisions recorded in DSBP-DEC-0131.

The original tables distinguish targets that were available, targets the approved
Core batches still owed, and links the owner kept at their original processes.
The builder uses the Core it is given and verifies that any already applied
decision still matches the graph and ledger.
"""
from __future__ import annotations

import csv
import importlib.util
import io
import json
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SKOS

HERE = Path(__file__).resolve().parent
B35_DIR = HERE.parent / "B35-kpi-module"
DECISION = "DSBP-DEC-0131"

sys.path.insert(0, str(HERE.parents[1] / "validation"))
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2]))
from ds_business_process.intake.measure_additions import apply as apply_measure_additions, link_rows as added_links
from term_changes import apply as apply_term_changes
_spec = importlib.util.spec_from_file_location("b35_build_candidate", B35_DIR / "build_candidate.py")
b35 = importlib.util.module_from_spec(_spec)
sys.modules.setdefault("b35_build_candidate", b35)
_spec.loader.exec_module(b35)

from dsbp_checks import answer_rows

DS = b35.DS
RECORD_DECISION = "DSBP-DEC-0184"
GRAIN_DECISION = "DSBP-DEC-0188"
BENZENE_GRAIN = "Per refinery and 14-day sampling period, as a rolling average of the latest 26 period-level facility impact values."
BENZENE_SOURCE = URIRef("https://www.ecfr.gov/current/title-40/section-63.658")
GRAIN_QUERY = HERE.parents[1] / "regression/queries/q29-grain.rq"
GRAIN_ANSWER = HERE.parents[1] / "regression/answers/q29-grain.csv"
CATALOGUE_ANSWERS = ("q37a-typical-kpi-placement", "q39b-meaning-dependents", "q44-sources",
                     "q44b-evidence-priority", "q44c-multiple-cited-sources")
GRAIN_SHAPE = r"""
shp:Measure sh:class dsbp:MeasureDefinition ;
    sh:property shp:Grain ;
    sh:targetSubjectsOf dsbp:grain .

shp:Grain sh:path dsbp:grain ;
    sh:datatype xsd:string ;
    sh:maxCount 1 ;
    sh:pattern "\\S" .
"""
QUALIFIED_RECORD_PATTERN = URIRef("https://www.w3.org/TR/swbp-n-aryRelations/")
RECORD_RANGES = (
    (DS.hasClassification, DS.MeasureClassification, "measure classification record",
     "A record of one measure nature or role that gives the assigned code-list value and the reason for assigning it."),
    (DS.hasComponent, DS.MeasureComponent, "measure component record",
     "A record of one part of a measure's calculation, with the part's role and either its measure or its name."),
    (DS.publicFormula, DS.PublicFormula, "public formula record",
     "A record of a measure's calculation expression as stated by a cited public source."),
    (DS.measurePopulation, DS.MeasurePopulation, "measure population record",
     "A record of what a cited publication includes in or excludes from a measure's scope."),
)
PENDING_COLUMNS = ["measure", "measure_key", "link", "current_process", "gap_process", "proposed_id",
                   "proposed_level", "proposed_parent", "parent_status", "proposal"]
LINK_COLUMNS = ["notation", "measure_key", "link", "process", "match", "reason", "waits_for"]


def read(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def key(r: dict) -> tuple[str, str, str]:
    """A waiting link: its measure, its link and the process it waits for. B35 has one row per such triple."""
    return r["measure"], r["link"], r["gap_process"]


def decisions() -> dict[tuple, tuple[str, dict]]:
    """Each waiting link's decision, from the three tables. A link in two tables is an error."""
    out: dict[tuple, tuple[str, dict]] = {}
    for kind, name in (("repoint", "repoints.csv"), ("held", "held.csv"), ("declined", "declined.csv")):
        for r in read(name):
            if key(r) in out:
                raise ValueError(f"{key(r)} is in {out[key(r)][0]} and {kind}")
            out[key(r)] = (kind, r)
    return out


LINK_PROPERTIES = {"isMeasureOf": DS.isMeasureOf, "informsProcess": DS.informsProcess}
OWNER_LABELS = {"DSBP-P-000738": "Manage Legal and Regulatory Proceedings"}


def prop(link: str) -> URIRef:
    if link not in LINK_PROPERTIES:
        raise ValueError(f"Unrecognized KPI process link: {link!r}")
    return LINK_PROPERTIES[link]


def check_target_label(decision: dict, core: rdflib.Graph, target: URIRef) -> None:
    if decision.get("basis") == "owner":
        expected = OWNER_LABELS.get(decision["new_process"])
    else:
        expected = decision["gap_process"]
    label = core.value(target, SKOS.prefLabel, any=False)
    if expected is None or str(label) != expected:
        raise ValueError(f"{key(decision)}: process {decision['new_process']} has label {label!r}, "
                         f"not the approved label {expected!r}")


def check_declined(decision: dict, process_names: set[str], graph: rdflib.Graph, processes: set) -> None:
    current = decision["current_process"]
    target = b35.p_iri(current)
    if not current or target not in processes or (b35.m_iri(decision["measure"]), prop(decision["link"]), target) not in graph:
        raise ValueError(f"{key(decision)}: a declined decision must keep its live process link")
    if decision["gap_process"].casefold() in process_names:
        raise ValueError(f"{key(decision)}: a declined decision now has a process with the awaited label")



def waiting_note(g: rdflib.Graph, m: URIRef, gap: str) -> Literal:
    """The one waiting note of the measure that names the missing process."""
    notes = [n for n in g.objects(m, SKOS.editorialNote)
             if str(n).startswith("Waiting link") and f'"{gap}"' in str(n)]
    if len(notes) != 1:
        raise ValueError(f"{m}: {len(notes)} waiting notes name {gap!r}")
    return notes[0]


def intended_note(r: dict) -> Literal:
    kind = "is a measure of" if r["link"] == "isMeasureOf" else "informs"
    return Literal(f"Intended link: it {kind} {r['current_process']}, the nearest existing process. The core has no "
                   f"process \"{r['gap_process']}\", and the owner chose to keep this link ({DECISION}).", lang="en")


def repoint_reason(d: dict) -> str:
    """The links table's reason for a re-pointed row: the research gave its reason against the stand-in, so it no
    longer fits."""
    if d.get("basis") == "owner":
        return (f"The owner chose {d['new_process']} for \"{d['gap_process']}\", the process this link waited for, "
                f"since its work covers it ({DECISION}).")
    return f"The core now holds \"{d['gap_process']}\" ({d['new_process']}), the process this link waited for ({DECISION})."


def declined_reason(d: dict) -> str:
    return (f"The core has no process \"{d['gap_process']}\", and the owner chose to keep this link at the nearest "
            f"existing process ({DECISION}).")


def still_waiting_note(gap: str, primary: str) -> Literal:
    """B35's note on a secondary link that waits with no current process, naming the measure's primary as it now is."""
    return Literal(f"Waiting link: it will also inform \"{gap}\" when the core adds it; until then its one link to "
                   f"{primary} is its is-measure-of link ({DECISION}).", lang="en")


def apply(module: rdflib.Graph, pending: list[dict], links: list[dict], core: rdflib.Graph):
    """Re-point the waiting links whose new process is a process of `core`; mark the declined ones. Returns the new
    module, the rows still pending, the new links rows and a report: one row per waiting link, with what happened."""
    table = decisions()
    pending_keys = set(map(key, pending))
    if len(pending_keys) != len(pending):
        raise ValueError("The waiting-link table repeats a decision key.")
    if missing := sorted(pending_keys - table.keys()):
        raise ValueError(f"waiting links with no decision: {missing}")
    procs = set(core.subjects(DS.taxonomyLevel, None))
    process_names = {str(label).casefold() for process in procs for label in core.objects(process, SKOS.prefLabel)}
    g = rdflib.Graph()
    for p, n in module.namespaces():
        g.bind(p, n)
    for t in module:
        g.add(t)
    links = [dict(x) for x in links]
    by_link = {}
    for row in links:
        prop(row["link"])
        if row["match"] != "gap":
            continue
        identifier = row["notation"], row["link"], row["waits_for"]
        if identifier in by_link:
            raise ValueError(f"{identifier}: duplicate waiting link in the links ledger")
        by_link[identifier] = row
    if set(by_link) != pending_keys:
        raise ValueError("The pending table and the links ledger disagree on waiting links")

    remaining, report = [], []
    for missing_key in sorted(table.keys() - pending_keys):
        kind, decision = table[missing_key]
        measure = b35.m_iri(decision["measure"])
        target = decision.get("new_process", decision["current_process"])
        relation = prop(decision["link"])
        target_iri = b35.p_iri(target)
        expected_match = "parent-rollup" if kind == "declined" else "exact"
        matching = [row for row in links
                    if (row["notation"], row["link"], row["process"]) == (decision["measure"], decision["link"], target)
                    and row["measure_key"] == decision["measure_key"] and row["match"] == expected_match
                    and not row["waits_for"]]
        folded = (
            kind != "declined" and relation == DS.informsProcess and (measure, relation, target_iri) not in g
            and (measure, DS.isMeasureOf, target_iri) in g
            and not any(row["notation"] == decision["measure"] and row["link"] == decision["link"]
                        and row["process"] == target for row in links)
            and sum(row["notation"] == decision["measure"] and row["measure_key"] == decision["measure_key"]
                    and row["link"] == "isMeasureOf" and row["process"] == target
                    and row["match"] == "exact" and not row["waits_for"] for row in links) == 1
        )
        direct_link = (measure, relation, target_iri) in g and len(matching) == 1
        if target_iri not in procs or not (direct_link or folded):
            raise ValueError(f"{missing_key}: a decision row is absent without its approved process link")
        if kind == "declined":
            check_declined(decision, process_names, g, procs)
            if (measure, SKOS.editorialNote, intended_note(decision)) not in g:
                raise ValueError(f"{missing_key}: a declined decision has no intended-link note")
        else:
            check_target_label(decision, core, target_iri)
            current = decision["current_process"]
            if current and current != target and (measure, relation, b35.p_iri(current)) in g:
                raise ValueError(f"{missing_key}: a completed decision still has its stand-in link")
        if any(str(note).startswith("Waiting link") and f'"{decision["gap_process"]}"' in str(note)
               for note in g.objects(measure, SKOS.editorialNote)):
            raise ValueError(f"{missing_key}: a completed decision still has a waiting note")
        outcome = "declined" if kind == "declined" else "already re-pointed"
        if folded:
            outcome = "folded into primary"
        report.append({**key_dict(decision), "outcome": outcome, "process": target})
    for r in pending:
        kind, d = table[key(r)]
        m = b35.m_iri(r["measure"])
        if d["current_process"] != r["current_process"]:
            raise ValueError(f"{key(r)}: the table's current process {d['current_process']!r} is not B35's "
                             f"{r['current_process']!r}")
        row = by_link[key(r)]
        if d["measure_key"] != r["measure_key"] or row["measure_key"] != r["measure_key"]:
            raise ValueError(f"{key(r)}: the measure keys disagree")
        if row["process"] != r["current_process"]:
            raise ValueError(f"{key(r)}: the links ledger has the wrong current process")
        if kind != "declined" and b35.p_iri(d["new_process"]) in procs:
            target = b35.p_iri(d["new_process"])
            check_target_label(d, core, target)
            if r["current_process"]:
                old = (m, prop(r["link"]), b35.p_iri(r["current_process"]))
                if old not in g:
                    raise ValueError(f"{key(r)}: the module has no link to {r['current_process']}")
                g.remove(old)
            g.add((m, prop(r["link"]), b35.p_iri(d["new_process"])))
            g.remove((m, SKOS.editorialNote, waiting_note(g, m, r["gap_process"])))
            row.update(process=d["new_process"], match="exact", waits_for="", reason=repoint_reason(d))
            report.append({**key_dict(r), "outcome": "re-pointed", "process": d["new_process"]})
        elif kind == "declined":
            check_declined(d, process_names, g, procs)
            g.remove((m, SKOS.editorialNote, waiting_note(g, m, r["gap_process"])))
            g.add((m, SKOS.editorialNote, intended_note(r)))
            row.update(match="parent-rollup", waits_for="", reason=declined_reason(d))
            report.append({**key_dict(r), "outcome": "declined", "process": r["current_process"]})
        else:
            remaining.append(r)
            report.append({**key_dict(r), "outcome": "waiting", "process": r["current_process"]})
    # A secondary link still waiting with no current process: its note names the primary, which may have moved.
    moved = {b35.m_iri(r["measure"]) for r in report if r["outcome"] == "re-pointed" and r["link"] == "isMeasureOf"}
    for r in remaining:
        m = b35.m_iri(r["measure"])
        if r["current_process"] or m not in moved:
            continue
        g.remove((m, SKOS.editorialNote, waiting_note(g, m, r["gap_process"])))
        primary = str(g.value(m, DS.isMeasureOf)).rsplit("/", 1)[-1]
        g.add((m, SKOS.editorialNote, still_waiting_note(r["gap_process"], primary)))
    # A secondary link that now lands on the measure's own process folds into the primary link (as B35 folds them).
    folded_links = set()
    for m, p in list(g.subject_objects(DS.isMeasureOf)):
        if (m, DS.informsProcess, p) in g:
            g.remove((m, DS.informsProcess, p))
            n = str(g.value(m, SKOS.notation))
            folded = n, "informsProcess", str(p).rsplit("/", 1)[-1]
            links = [x for x in links if (x["notation"], x["link"], x["process"]) != folded]
            folded_links.add(folded)
    for row in report:
        if row["outcome"] == "re-pointed" and (row["measure"], row["link"], row["process"]) in folded_links:
            row["outcome"] = "folded into primary"
    return g, remaining, links, report


def key_dict(r: dict) -> dict:
    return {"measure": r["measure"], "link": r["link"], "gap_process": r["gap_process"]}


def rows_of(text: str) -> list[dict]:
    return list(csv.DictReader(io.StringIO(text)))


def verify_grain_evidence(path: Path):
    rows = rows_of(path.read_text(encoding="utf-8"))
    paragraphs = {"B51-G1": "(1)", "B51-G2": "(2)"}
    if len(rows) != len(paragraphs) or {row["id"] for row in rows} != paragraphs.keys():
        raise ValueError("Benzene grain needs exactly the evidence rows for 40 CFR 63.658(f)(1) and (2).")
    for row in rows:
        if (row["url"] != str(BENZENE_SOURCE) or not b35.checked_passage(row)
                or not row["version"].strip() or not row["passage"].startswith(paragraphs[row["id"]])):
            raise ValueError(f"{row['id']}: expected a dated, verified passage from the measure's regulation.")


EIA_WORKBOOK = URIRef("https://www.eia.gov/survey/form/eia_819/form.xlsx")
EIA_INSTRUCTIONS = URIRef("https://www.eia.gov/survey/form/eia_819/instructions.pdf")
EIA_PRODUCT_CELLS = {
    "B35-EIA819p": ("A21 and C21", "Conventional fuel ethanol | 195"),
    "B35-EIA819q": ("A22 and C22", "Advanced fuel ethanol | 221"),
    "B35-EIA819r": ("A23 and C23", "Cellulosic fuel ethanol | 197"),
}
EIA_GRAINS = {
    "eia-819-fuel-ethanol-production-volume": (
        "Reporting plant × fuel ethanol product line × report month",
        {
            **EIA_PRODUCT_CELLS,
            "B35-EIA819n": ("F15", "Production from renewable feedstocks (also report feedstocks in part 9)"),
        },
    ),
    "eia-819-operable-fuel-ethanol-production-capacity": (
        "Reporting plant × first day of report month",
        {
            "B35-EIA819l": (
                "A11", "Operable fuel alcohol production capacity on the first day of the report month (gallons per year)",
            ),
        },
    ),
    "eia-819-fuel-ethanol-plant-shipments": (
        "Reporting plant × fuel ethanol product line × report month",
        {
            **EIA_PRODUCT_CELLS,
            "B35-EIA819s": ("A27 and C27", "Denatured fuel ethanol | 190"),
            "B35-EIA819o": ("I15", "Shipments"),
        },
    ),
}
EIA_QUERIES = {"77": "q77-fuel-ethanol-measures", "79": "q79-fuel-ethanol-shipments"}


def add_eia_grains(graph, adopted, ids, quotes):
    for row in adopted:
        key = row["key"]
        if key not in EIA_GRAINS:
            continue
        measure = b35.m_iri(ids[key])
        if (measure, RDF.type, DS.MeasureDefinition) not in graph:
            raise ValueError(f"{key}: the selected KPI graph is missing the EIA-819 measure.")
        if any((measure, DCTERMS.source, source) not in graph for source in (EIA_INSTRUCTIONS, EIA_WORKBOOK)):
            raise ValueError(f"{key}: the reporting grain requires the EIA-819 instructions and workbook citations.")
        grain, cells = EIA_GRAINS[key]
        cited = b35.evidence_ids(row["evidence"])
        for evidence_id, (coordinate, passage) in cells.items():
            evidence = quotes.get(evidence_id)
            if (not evidence or evidence_id not in cited or not b35.checked_passage(evidence)
                    or evidence["passage"] != passage or evidence["url"] != str(EIA_WORKBOOK)
                    or not evidence["version"].strip() or evidence["read_method"] != f"opened XLSX, Parts3-4 {coordinate}"):
                raise ValueError(f"{key}: the reporting grain requires verified EIA-819 workbook cell {coordinate}.")
        graph.set((measure, DS.grain, Literal(grain)))


def build(outputs: dict, core: rdflib.Graph, module: rdflib.Graph, *, rehearsal=False) -> dict:
    """Apply waiting links to the B35 graph without reassigning its blank-node identifiers."""
    module_new, remaining, links, report = apply(module, rows_of(outputs["pending"]), rows_of(outputs["links"]), core)
    module_new.add((DS.classificationValue, RDFS.range, SKOS.Concept))
    for property_iri, record, label, definition in RECORD_RANGES:
        content_source = module_new.value(property_iri, DCTERMS.source, any=False)
        if content_source is None:
            raise ValueError(f"{property_iri} must cite its public source.")
        module_new.add((property_iri, RDFS.range, record))
        module_new.add((record, RDF.type, OWL.Class))
        module_new.add((record, RDFS.isDefinedBy, b35.ONTOLOGY))
        module_new.add((record, RDFS.label, Literal(label, lang="en")))
        module_new.add((record, SKOS.definition, Literal(definition, lang="en")))
        module_new.add((record, DCTERMS.source, content_source))
        module_new.add((record, DCTERMS.source, QUALIFIED_RECORD_PATTERN))
    benzene = b35.m_iri("DSBP-M-000110")
    if (benzene, RDF.type, DS.MeasureDefinition) not in module_new or (
            benzene, DCTERMS.source, BENZENE_SOURCE) not in module_new:
        raise ValueError("The benzene calculation grain requires the measure and its cited regulation.")
    verify_grain_evidence(HERE / "grain-quotes.csv")
    module_new.set((benzene, DS.grain, Literal(BENZENE_GRAIN)))
    ids = b35.measure_ids()
    adopted_eia = [
        row for row in b35.adopted_measures()
        if row["key"] in EIA_GRAINS and row["status"] == "ready"
        and (b35.p_iri(row["process"]), RDF.type, SKOS.Concept) in core
    ]
    add_eia_grains(module_new, adopted_eia, ids, b35.read_quotes())
    register = b35.DSBP_ROOT / "registers/decision-register.md"
    party_path = b35.DSBP_ROOT / "ontology/party/party.ttl"
    graphs = {"kpi": module_new, "core": core, "party": rdflib.Graph().parse(party_path, format="turtle")}
    additions = apply_measure_additions(HERE / "measure-additions.json", DS, graphs, ids,
                                       decision_register=register, rehearsal=rehearsal)
    links.extend(added_links(additions))
    links, term_decisions = apply_term_changes(module_new, links, core, DS, HERE / "term-changes.json",
                                               register=register, party_path=party_path,
                                               rehearsal=rehearsal)
    if problems := b35.module_text_problems(module_new):
        raise ValueError("the module's own text: " + "; ".join(problems[:20]))
    module_text = (module_new.serialize(format="turtle").rstrip() + "\n").encode("utf-8")
    ready = [row for row in b35.ready_measures()
             if (b35.m_iri(ids[row["key"]]), RDF.type, DS.MeasureDefinition) in module_new]
    ready.extend({"key": row["key"], "nature": row["measure"]["nature"].rsplit("/", 1)[-1],
                  "roles": ["typical KPI"] if any(role["role"] == str(DS["measure-role/typical-kpi"])
                                                for role in row["measure"]["roles"]) else []}
                 for row in additions)
    c = b35.counts(ready, remaining)
    out = dict(outputs)
    out["module"] = module_text.decode("utf-8")
    out["shapes"] = outputs["shapes"] + GRAIN_SHAPE
    manifest = json.loads(b35.manifest(module_text, out["shapes"].encode("utf-8"), len(module_new), c, ready))
    manifest["decisions"] += [DECISION, "DSBP-DEC-0176", RECORD_DECISION, GRAIN_DECISION]
    for decision in [*(row["decision"] for row in additions), *term_decisions]:
        if decision not in manifest["decisions"]:
            manifest["decisions"].append(decision)
    manifest["quotations"] += " B51's grain-quotes.csv stays outside the package."
    manifest["questions"]["29"] = ["q29-grain"]
    eia_decisions = b35.eia_decisions(ready)
    if b35.FUEL_ETHANOL_DECISION in eia_decisions:
        manifest["questions"]["77"] = [EIA_QUERIES["77"]]
    if b35.FUEL_ETHANOL_SHIPMENT_DECISION in eia_decisions:
        manifest["questions"]["79"] = [EIA_QUERIES["79"]]
    manifest["questions"] = dict(sorted(manifest["questions"].items()))
    out["manifest"] = json.dumps(manifest, indent=2) + "\n"
    out["changelog"] = (b35.changelog(c, ready) + changelog_entry(report) + f"\n## KPI record ranges ({RECORD_DECISION})\n\n"
                        "Declare the range class of each classification, component, public formula and population link. "
                        "Structural validation still accepts linked records without asserted types.\n"
                        f"\n## Measure grain ({GRAIN_DECISION})\n\n"
                        "Record the refinery fenceline benzene calculation grain. "
                        "The shapes allow one nonblank string when a measure states a grain.\n")
    grain_decisions = [decision for decision in eia_decisions if decision != b35.DISPATCH_BOUNDARY_DECISION]
    if grain_decisions:
        out["changelog"] += (
            f"\n## EIA-819 reporting grain ({', '.join(grain_decisions)})\n\n"
            "Record the EIA-819 plant snapshot and product-line monthly reporting grains.\n")

    out["approved"] = "".join(f"{term}\n" for term in b35.approved(module_new))
    out["pending"] = b35.dict_csv(PENDING_COLUMNS, remaining)
    catalogue_answers(out, ids)
    if additions:
        out["ids"] = b35.csv_text(["key", "notation", "iri"], [
            *((row["key"], row["notation"], row["iri"]) for row in rows_of(out["ids"])),
            *((row["key"], row["notation"], str(b35.m_iri(row["notation"]))) for row in additions),
        ])
        extend_measure_answers(out, additions, graphs, links)
    out["links"] = b35.csv_text(LINK_COLUMNS, sorted(tuple(x[k] for k in LINK_COLUMNS) for x in links))
    out["answer:q33b-measure-of-process"] = b35.csv_text(
        b35.HEADERS["q33b-measure-of-process"],
        sorted((x["notation"], str(b35.p_iri(x["process"]))) for x in links if x["link"] == "isMeasureOf"))
    out["answer:q33c-waiting-links"] = b35.csv_text(
        b35.HEADERS["q33c-waiting-links"], sorted({(r["measure"],) for r in remaining}))
    header, rows = answer_rows(module_new, GRAIN_QUERY.read_text(encoding="utf-8"))
    out["answer:q29-grain"] = b35.csv_text(header, rows)
    if eia_decisions:
        graph = core + module_new
        for number, name in EIA_QUERIES.items():
            if number not in manifest["questions"]:
                continue
            query = GRAIN_QUERY.with_name(f"{name}.rq").read_text(encoding="utf-8")
            header, rows = answer_rows(graph, query)
            out[f"answer:{name}"] = b35.csv_text(header, rows)
    out["report"] = b35.dict_csv(["measure", "link", "gap_process", "outcome", "process"], report)
    return out


def catalogue_answers(out, base_ids):
    """Remove rows generated for additions before rebuilding them from current source."""
    base = {str(b35.m_iri(notation)) for notation in base_ids.values()}
    uri_prefix = f"{DS}measure/"

    def from_addition(iri):
        return iri.startswith(uri_prefix) and iri not in base

    generated_columns = {
        "q37a-typical-kpi-placement": "measure",
        "q44-sources": "term",
        "q44c-multiple-cited-sources": "term",
    }
    retired_citations = set()
    retained_citations = set()
    for name in CATALOGUE_ANSWERS:
        text = GRAIN_ANSWER.with_name(f"{name}.csv").read_text(encoding="utf-8")
        header, *rows = csv.reader(io.StringIO(text))
        retained = rows
        if name in generated_columns:
            column = header.index(generated_columns[name])
            retained = [row for row in rows if not from_addition(row[column])]
            if name == "q44-sources":
                source = header.index("source")
                retired_citations = {row[source] for row in rows if from_addition(row[column])}
                retained_citations = {row[source] for row in retained}
        elif name == "q39b-meaning-dependents":
            changed, relation, dependent = (header.index(label) for label in ("changed", "relation", "dependent"))
            forward = {str(DS.isMeasureOf), str(DS.componentMeasure)}
            retained = [
                row for row in rows
                if not (row[relation] in forward and from_addition(row[dependent])
                        or row[relation] == str(DS.informsProcess) and from_addition(row[changed]))
            ]
        elif name == "q44b-evidence-priority":
            source = header.index("source")
            retired = retired_citations - retained_citations
            if retired:
                case = json.loads((b35.DSBP_ROOT / "regression/cases.json").read_bytes())["integration"]
                fixtures = rdflib.Graph()
                for fixture in case["fixtures"]:
                    fixtures.parse(b35.DSBP_ROOT / fixture)
                retired.difference_update(map(str, fixtures.objects(None, DCTERMS.source)))
            retained = [row for row in rows if row[source] not in retired]
        out[f"answer:{name}"] = b35.csv_text(header, retained) if len(retained) != len(rows) else text


def extend_measure_answers(out, additions, graphs, links=None):
    """Extend the independent competency expectations from approved measure facts."""
    nature_query = "q13c-measure-natures"
    counts = {row["nature"]: int(row["measures"]) for row in rows_of(out[f"answer:{nature_query}"])}
    new_rows = {name: [] for name in (
        "q27b-typical-kpis", "q28-measure-population", "q34b-measure-components", *CATALOGUE_ANSWERS,
    )}
    priority_question = "q44b-evidence-priority"
    cited_sources = {row["source"] for row in rows_of(out[f"answer:{priority_question}"])}
    priorities = None
    for row in additions:
        notation, measure = row["notation"], row["measure"]
        iri = str(b35.m_iri(notation))
        nature = measure["nature"]
        counts[nature] = counts.get(nature, 0) + 1
        if links is None:
            primary = measure["measuredProcess"]
            informed = measure["informedProcesses"]
        else:
            primary, = [str(b35.p_iri(link["process"])) for link in links
                        if link["notation"] == notation and link["link"] == "isMeasureOf"]
            informed = [str(b35.p_iri(link["process"])) for link in links
                        if link["notation"] == notation and link["link"] == "informsProcess" and link["process"]]
        if any(role["role"] == str(DS["measure-role/typical-kpi"]) for role in measure["roles"]):
            new_rows["q27b-typical-kpis"].append((notation, measure["direction"]))
            new_rows["q37a-typical-kpi-placement"].append((iri, str(DS.isMeasureOf), primary))
            new_rows["q37a-typical-kpi-placement"].extend((iri, str(DS.informsProcess), process) for process in informed)
        dependents = new_rows["q39b-meaning-dependents"]
        dependents.append((primary, str(DS.isMeasureOf), iri, "definition"))
        dependents.extend((iri, str(DS.informsProcess), process, "use") for process in informed)
        new_rows["q28-measure-population"].append(
            (notation, measure["populationSource"], measure["includes"], measure["excludes"]))
        for part in measure["components"]:
            if "measure" in part:
                component = part["measure"]
                new_rows["q34b-measure-components"].append(
                    (notation, component.rsplit("/", 1)[-1], str(DS[f"component-role/{part['role']}"])))
                dependents.append((component, str(DS.componentMeasure), iri, "definition"))
        cited = (sorted(map(str, graphs["kpi"].objects(URIRef(iri), DCTERMS.source))) if links is not None
                 else [row["source"] for row in measure["definitionEvidence"]])
        if len(cited) > 1:
            new_rows["q44c-multiple-cited-sources"].append((iri, str(len(cited)), ""))
        for source in cited:
            titles = {str(title) for graph in graphs.values() for title in graph.objects(URIRef(source), DCTERMS.title)}
            if len(titles) != 1:
                raise ValueError(f"The cited source needs one title across the KPI dependencies: {source}.")
            title, = titles
            new_rows["q44-sources"].append((iri, str(DCTERMS.source), source, title))
            if source not in cited_sources:
                if priorities is None:
                    priorities = rdflib.Graph().parse(b35.DSBP_ROOT / "ontology/integration/integration.ttl")
                tier = priorities.value(URIRef(source), DS.evidenceTier, any=False)
                rank = priorities.value(tier, DS.rank, any=False) if tier is not None else None
                new_rows[priority_question].append((source, str(tier or ""), str(rank or "")))
                cited_sources.add(source)
            if source == measure["populationSource"]:
                new_rows["q44-sources"].append((iri, str(DS.measurePopulation), source, title))
    out[f"answer:{nature_query}"] = b35.csv_text(b35.HEADERS[nature_query], sorted(counts.items()))
    for name, new in new_rows.items():
        output = f"answer:{name}"
        if not new:
            continue
        header, *earlier = csv.reader(io.StringIO(out[output]))
        existing = [tuple(row) for row in earlier]
        if name in CATALOGUE_ANSWERS:
            values = [*existing, *sorted(set(new).difference(existing))]
        else:
            values = sorted(set(existing).union(new))
        out[output] = b35.csv_text(header, values)


def changelog_entry(report: list[dict]) -> str:
    n = {k: sum(1 for r in report if r["outcome"] == k) for k in ("re-pointed", "already re-pointed", "declined", "waiting")}
    folded = sum(r["outcome"] == "folded into primary" for r in report)
    fold_note = f" Secondary links folded into their measure's primary link: {folded}." if folded else ""
    return (f"\n## Waiting links ({DECISION})\n\n{n['re-pointed'] + n['already re-pointed']} approved links "
            f"point at their intended processes. {n['declined']} stay at the nearest existing process, which the owner "
            f"chose, and say so in a note. {n['waiting']} still wait for a process the core does not hold yet.{fold_note}\n")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--core", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--rehearsal-term-changes", action="store_true", help="Allow training records in a disposable build.")
    args = parser.parse_args()
    core = b35.d.load(args.core)
    predecessor, module = b35.build_with_graph(core)
    outputs = build(predecessor, core, module, rehearsal=args.rehearsal_term_changes)
    targets = {**b35.OUT, "report": HERE / "link-results.csv", "answer:q29-grain": GRAIN_ANSWER}
    for name in [*EIA_QUERIES.values(), *CATALOGUE_ANSWERS]:
        key = f"answer:{name}"
        if key in outputs:
            targets[key] = GRAIN_ANSWER.with_name(f"{name}.csv")
    paths = {name: args.out_dir / path.relative_to(HERE.parents[1]) for name, path in targets.items()}
    b35.write(outputs, paths)
