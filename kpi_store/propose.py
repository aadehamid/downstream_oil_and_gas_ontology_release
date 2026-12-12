"""The propose command: turns signed KPI intake, term-change, reference-item, domain activation, process map request
and new-module forms into proposals, and changes nothing in the ontology.

    python -m kpi_store.propose <answers file> [<answers file> ...] [--out <folder>] [--release <folder>]
    python -m kpi_store.propose --ai <answers file> [--stores <file>] [--ai-answer <file>] [--ai-choices <file>]
    python -m kpi_store.propose --ai-draft <new-module form> [--stores <file>] [--ai-answer <file>] [--review-answer <file>]

Each answers file is a form of the KPI intake pack (kpi-intake/README.md, "The term change", "The reference item",
"Turning a filled KPI form into a proposal", "The domain activation" and "The process map request"), saved from the
HTML form as JSON or filled in the workbook. For each file the command:

1. runs the form's completeness check (python -m kpi_store.intake check) and refuses a form that is not complete
   and signed;
2. turns the answers into KGCL lines (kpi_store/change/kgcl.py), and checks them against the release's tables as
   the apply command will apply them, without writing anything: the kpi tables for a term change or a new KPI
   (kpi_store/change/new_measures.py), the system or the data-product tables for a new item
   (kpi_store/change/reference_items.py), the list of domains of kpi-intake/settings.toml for a domain activation
   (kpi_store/change/domains.py), and the organization tables and the process map's RACI lists for a process map
   request (kpi_store/change/process_map.py);
3. suggests the route from the kinds of change, raised by the compatibility answer of a term change
   (kpi_store/change/proposal.py); a new item, a new KPI, a domain activation and a process map request are a minor;
4. writes one proposal folder: change.kgcl, approval.json (written from the form's sign-off) and summary.txt, and
   facts.csv, the facts KGCL cannot write (KPI-DEC-0004, item 1), when there are some.

A new-module form asks for a module of one of two patterns, a vocabulary or a reference table
(kpi_store/change/new_module.py): its proposal holds the terms or items as KGCL lines, and the module itself and the
values KGCL cannot write as facts. propose builds the module in memory and runs every shape of the release over it.
Its route is major: a module's first release is 1.0.0, and the Ontology Owner signs it.

A domain activation makes a domain of settings.toml active, or adds it: the ontology holds no list of domains, so
its proposal holds facts and no KGCL line. A process map request adds new business areas, processes and steps to core
(kpi_store/change/core_release.py), and new roles and RACI entries to organization; the apply command releases core
at its next minor when the request adds to it.

A new KPI's proposal holds every module it changes (kpi_store/change/other_modules.py): the measure and what it counts
and leaves out (kpi), the value stream steps that use it (value-stream), the view that gives its values and the
assistant that answers from it (data-product), and a sentence back in the scope note of each measure it is mistaken
for. A new step, view or assistant is refused: the step goes to the process map request, and a view or an assistant
needs a specialist. The answers the ontology has no place for stay in the form's file, and summary.txt names what
the Architect must still do outside the form.

It checks every file before it writes any proposal, so a refused file leaves no proposal at all. One form gives
one proposal (KPI-DEC-0002, Q6).

A KPI form that names a domain that is not active or not in the list (1.5), or a business area, a process or a step
that is not in the list (1.1 to 1.3), is routed to a domain activation or a process map request, and is not
complete on its own. Given together with the signed forms it waits on, in one run, it is proposed too: the command
applies those domain activations and then those process map requests, each in a run of its own, to a temporary copy
of the release, with the apply command; reads each "Not in the list" answer as the one entry that the copy offers
and the release did not offer, or offered as not active, whose name is the name the form gives for the missing
entry; and checks the KPI form against that copy. The release does not change. The KPI's approval record names the
proposals to apply before it, under "after", its summary.txt says so, and the command prints the order to apply
them in. A new role or a new value stream step still needs a specialist: the kpi module records the planning
personas only, and a process map request adds no value stream step.

Where the proposals go: --out names the folder; without it, a folder named "proposals" beside the first answers
file. That folder must be outside the release folder, as the filled forms are (the intake's shared folder is
outside it too): the apply command commits the release, and refuses a release with files that are not committed.
Each proposal is a folder named by the form's request number, such as TC-2026-001, or <date>-<the short key of the
measure or the new item> when the form has none; with -2, -3 and so on when the name is taken.

With --ai, the command asks the AI provider that the local settings name for suggestions on one form that is not
signed yet, and writes no proposal (kpi_store/ai/suggest.py says the order). The person accepts or rejects each
suggestion; the accepted ones go into the form, and the record of the AI step goes beside it as <form>.ai.json. Once
the form is signed, the plain command finds that record and keeps it in the proposal's approval.json, under "ai", and
in summary.txt. AI is off by default, and a form with no such record gives exactly the proposal it gave before.

A new-module form whose N3 is "Something else" asks for new modelling: new classes, properties or rules. With
--ai-draft, before anyone signs, the command asks the AI provider of [ai] to draft the module and the provider of
[ai_reviewer], of another model family, to review the draft (kpi_store/ai/draft.py says the order and the gates).
Once the form is signed, the plain command refuses it unless the draft beside it passed every gate, and the
proposal holds the draft's files under draft/ and the record of the draft in approval.json, under "draft"
(kpi_store/change/drafted.py).

What it reads: the answers files, the release's KPI intake pack (kpi-intake/) and the tables of the module it changes. What it
writes: the proposal folders, and nothing else. Needs Python 3.11 or later with rdflib, and openpyxl for a workbook.
"""
import argparse
import dataclasses
import datetime as dt
import re
import shutil
import sys
import tempfile
from pathlib import Path

from kpi_store.change import (ChangeRefused, approval, core_release, domains, drafted, kgcl, kpi_tables, new_measures,
                              new_module, other_modules, process_map, proposal, reference_items)
from kpi_store.change.kgcl import Change

FORM, ITEM, KPI, DOMAIN, PROCESS_MAP = "term-change", "reference-item", "kpi-intake", "domain-activation", "process-map-request"
NEW_MODULE = "new-module"
FORMS = (FORM, ITEM, DOMAIN, PROCESS_MAP, NEW_MODULE)
SIGNERS = {"data-owner": "Data Owner", "ontology-owner": "Ontology Owner", "architect": "Architect",
           "domain-confirmation": "Domain Owner", "domain-owner": "Domain Owner",
           "global-process-owner": "Global Process Owner"}
ROUTE_WHY = {"patch": "a patch: the changes correct or reword, and the old meaning still holds",
             "minor": "a minor: the changes add content, and the old meaning still holds",
             "major": "a major: the form says a report or an answer that used the old meaning may now be wrong"}
NEW_MODULE_WHY = "a major: a new module's first release is 1.0.0, and the Ontology Owner approves it"
# The routing outcomes of the KPI form that another form settles, and that form.
SETTLED_BY = {"domain-activation": DOMAIN, "process-map-request": PROCESS_MAP}
# The KPI form's questions whose missing entry another form of the run can add: the business area, the process, the
# step and the domain. A new role or value stream step still needs a specialist.
SETTLED_QUESTIONS = ("1.1", "1.2", "1.3", "1.5")
NOT_IN_LIST = "@not-in-list"

class ProposeRefused(Exception):
    """A file is not a complete, signed KPI intake, term change or reference item, or the proposals cannot be
    written. No proposal was written."""


def _pack(root, pack):
    from kpi_store.intake import catalogue, picklists
    pack = Path(pack) if pack else root / "kpi-intake"
    return catalogue.load(pack), picklists.load(pack)


def read_form(path, cat, data, root, stale_check=True, forms=()):
    """The intake of one answers file, refused unless it is a complete and signed form of the pack, and the
    routing outcomes it waits on. A workbook gives the form of whichever of its Term change, Reference item, Domain
    activation, Process map request and New module sheets is filled, and its KPI form when none is. `forms` are the
    forms of the run: a KPI form that only routes to forms of the run keep from being complete is not refused, and
    gives the outcomes it waits on; any other form gives an empty set."""
    from kpi_store.intake import check, picklists
    intake = _read(path, cat, data)
    stale = picklists.stale_modules(data, root) if stale_check else None
    report = check.check(cat, data, intake, stale)
    waiting = _waits_on(cat, data["lists"], intake, report) or set()
    if not report.complete and not (waiting and {SETTLED_BY[o] for o in waiting} <= set(forms)):
        _refuse_incomplete(path, intake, report)
    return intake, waiting


def _refuse_incomplete(path, intake, report):
    path = Path(path)
    things = "; ".join(report.blocking)
    flag = f" --form {intake.form}" if path.suffix.lower() in (".xlsx", ".xlsm") else ""
    raise ProposeRefused(f"{path.name} is not complete and signed. Run python -m kpi_store.intake check "
                         f"{path.as_posix()}{flag} for the whole report. To settle: {things}")


def _waits_on(cat, lists, intake, report):
    """The routing outcomes, of those another form settles, that alone keep a KPI form from being complete; None
    when something else keeps it too."""
    from kpi_store.intake import rules
    if intake.form != KPI or report.complete:
        return None
    routed = {}
    for question, route, _ in rules.routes(cat, lists, intake.answers, intake.form):
        outcome = cat.outcomes[route["outcome"]]
        if outcome["blocks"] and question["id"] in SETTLED_QUESTIONS:
            routed[f'{question["id"]} routes the request: {outcome["title"].lower()}'] = route["outcome"]
    if not set(report.blocking) <= set(routed) or not set(routed.values()) <= set(SETTLED_BY):
        return None
    return {routed[line] for line in report.blocking}


def _read(path, cat, data):
    """The intake of one answers file, unchecked."""
    from kpi_store.intake import answers
    path = Path(path)
    if not path.is_file():
        raise ProposeRefused(f"{path} is not a file")
    workbook = path.suffix.lower() in (".xlsx", ".xlsm")
    try:
        if workbook:
            filled = [i for i in (answers.read(path, cat, data["lists"], f) for f in FORMS) if i.answers]
            filled = filled or [i for i in [answers.read(path, cat, data["lists"], KPI)] if i.answers]
        else:
            filled = [answers.read(path, cat, data["lists"])]
    except answers.AnswersError as err:
        raise ProposeRefused(f"{path.name} cannot be read: {err}") from None
    if workbook and not filled:
        raise ProposeRefused(f"{path.name}: the workbook holds no filled form: its KPI form, Term change, Reference item, "
                             "Domain activation, Process map request and New module sheets are empty")
    if len(filled) > 1:
        names = " and ".join(cat_form(i.form) for i in filled)
        raise ProposeRefused(f"{path.name}: the workbook holds a {names}. One form gives one proposal: fill one of those "
                             "sheets in each workbook")
    return filled[0]


def cat_form(form):
    from kpi_store.intake.catalogue import FORMS
    return FORMS.get(form, form).lower()


def changes_of(intake, lists):
    """The KGCL changes a term change asks for, in an order the apply can replay: removed other names, the rename,
    new other names, the definition, then the process links."""
    from kpi_store.intake import rules
    answers = intake.answers
    measure = next(m for m in lists["measures"] if m["id"] == rules.values(answers, "T1")[0])
    subject = f"measure:{measure['notation']}"
    changes = [Change("remove synonym", subject, text=t) for t in rules.values(answers, "T5")]
    changes += [Change("rename", subject, old=measure["label"], text=t) for t in rules.values(answers, "T2")[:1]]
    changes += [Change("create synonym", subject, text=t) for t in rules.values(answers, "T4")]
    changes += [Change("change definition", subject, text=t) for t in rules.values(answers, "T3")[:1]]
    for key, kind in (("T6", "create edge"), ("T7", "delete edge")):
        for iri in rules.real_values(answers, key):
            if not iri.startswith(kpi_tables.PREFIXES["proc"]):
                raise ProposeRefused(f"{iri} is not a process of the process map")
            changes.append(Change(kind, subject, predicate=kpi_tables.INFORMS,
                                  target="proc:" + iri[len(kpi_tables.PREFIXES["proc"]):]))
    return measure, changes


def item_changes(intake, lists):
    """The short key of the new item and the KGCL changes a reference item asks for, in the order the apply reads
    them: the new node, its definition and other names, then its links."""
    from kpi_store.intake import rules
    answers = intake.answers
    name, kind = rules.values(answers, "R1")[0], rules.values(answers, "R2")[0]
    if kind not in reference_items.KINDS:
        raise ProposeRefused(f"a {kind} needs a specialist; the form check says why")

    def linked(iri):
        found = reference_items.curie(iri)
        if not found:
            raise ProposeRefused(f"{iri} is not an item the reference-item form can link to")
        return found
    if kind == "system":
        key = reference_items.slug_of("system", name)
        subject = f"system:{key}"
        changes = [Change("create node", subject, text=name),
                   Change("add definition", subject, text=rules.values(answers, "R3")[0])]
        changes += [Change("create synonym", subject, text=t) for t in rules.values(answers, "R4")]
        named = rules.values(answers, "R6")[0]
        changes += [Change("create edge", subject, predicate="sys:systemKind", target=linked(rules.values(answers, "R5")[0])),
                    Change("create edge", subject, predicate="sys:namedBy", target=linked(named))]
        sources = list(dict.fromkeys([named, *rules.real_values(answers, "R7")]))
        changes += [Change("create edge", subject, predicate="dcterms:source", target=linked(s)) for s in sources]
    else:
        system = linked(rules.values(answers, "R8")[0])
        key = reference_items.slug_of("table", name, system.split(":", 1)[1])
        subject = f"table:{key}"
        changes = [Change("create node", subject, text=name),
                   Change("create edge", subject, predicate="dp:layer", target="layer:replica"),
                   Change("create edge", subject, predicate="dp:copiesSystem", target=system),
                   Change("create edge", subject, predicate="dcterms:source", target=linked(rules.values(answers, "R9")[0]))]
    return key, changes


def kpi_changes(cat, intake, lists, root):
    """The short key of a new measure, the KGCL changes and the facts a KPI intake asks for, and the questions it
    answers that feed another module: (key, changes, facts, [(question, module)]). The facts are those KGCL cannot
    write (kpi_store/change/new_measures.py)."""
    from kpi_store.intake import check, rules
    answers = check._resolve(cat, lists, intake)[0].answers
    one = lambda key: "".join(rules.real_values(answers, key)[:1])
    name = one("2.1")
    key = reference_items.slug(name)
    if not key:
        raise ProposeRefused(f'2.1: "{name}" has no letter or digit to make the short key of the measure from')
    subject = f"measure:{key}"

    def linked(question, value, prefix, what):
        found = other_modules.curie(value)
        if not found or found.split(":", 1)[0] != prefix:
            label = next((i["label"] for items in lists.values() if isinstance(items, list) for i in items
                          if isinstance(i, dict) and i.get("id") == value), value)
            raise ProposeRefused(f'{question} names "{label}", which is not {what}')
        return found
    rule = rules.kind(cat, answers)
    kind = rule["kind"].lower().replace(" ", "-")
    sources = rules.real_values(answers, "3.5")
    if len(sources) != 1:
        raise ProposeRefused(f"3.5 names {len(sources)} documents, and the kpi module records one source for each measure. "
                             "Name the document that defines the measure")
    offered = {i["id"] for i in lists["sources"] if not i.get("hidden")}
    held = {new_measures.PREFIXES["src"] + r["slug"]
            for r in new_measures._read(root, (new_measures.SOURCES,)).rows[new_measures.SOURCES]}
    if sources[0] not in offered | held:
        raise ProposeRefused("3.5 names a document that the form does not offer. The kpi module takes a document of its "
                             "own sources or one that 3.5 offers")
    changes = [Change("create node", subject, text=name), Change("add definition", subject, text=one("2.2"))]
    changes += [Change("create synonym", subject, text=t) for t in rules.values(answers, "5.1")]
    edge = lambda predicate, target: Change("create edge", subject, predicate=predicate, target=target)
    changes += [edge("kpi:measureKind", f"kind:{kind}"),
                edge("dcterms:source", linked("3.5", sources[0], "src", "a document of the ontology"))]
    changes += [edge("kpi:usedBy", linked("6.1", r, "persona", "one of the planning personas, the only roles the kpi "
                                          "module records today. Another role needs a specialist to extend the kpi builder"))
                for r in rules.real_values(answers, "6.1")]
    processes = list(dict.fromkeys([one("1.3") or one("1.2"), *rules.real_values(answers, "6.2")]))
    changes += [edge("kpi:informsProcess", linked("1.2, 1.3 or 6.2", p, "proc", "a process of the process map")) for p in processes if p]
    changes += [edge("kpi:notToBeConfusedWith", linked("5.2", m, "measure", "a measure of the kpi module"))
                for m in rules.real_values(answers, "5.2")]
    candidate = kind == "operational-metric" and one("4.7") == "yes"
    basis, unit = one("3.1"), one("3.2")
    facts = [("kpi:kpiCandidate", "true" if candidate else "false"), ("kpi:classificationTest", str(rule["test"])),
             ("kpi:classificationReason", one("4.8")), ("kpi:comparedAgainst", one("3.4")),
             ("kpi:publicCounterpart", one("5.4")), ("dcterms:bibliographicCitation", "; ".join(v for v in (one("3.5.detail"), one("4.6.detail")) if v)),
             ("kpi:grain", one("3.3")), ("kpi:basis", f"{basis}; unit: {unit}" if basis and unit else basis),
             ("skos:scopeNote", one("5.3"))]
    if one("3.6").lower() not in ("", "no", "none"):
        facts.append(("skos:note", one("3.6")))
    facts = [(subject, prop, value) for prop, value in facts if value]
    # What it counts and leaves out (2.3, 2.4): the populations, which ship in the kpi package.
    if one("2.4") and not one("2.3"):
        raise ProposeRefused("2.4 says what the KPI leaves out, and 2.3 does not say what it counts. Answer 2.3 too, "
                             "or leave 2.4 empty")
    if one("2.3"):
        facts += [(subject, "pop:includes", one("2.3"))] + ([(subject, "pop:excludes", one("2.4"))] if one("2.4") else [])
        facts.append((subject, "pop:populationEvidence", one("3.5.detail")))
    # The value stream steps that use it (6.3 to 6.5): one measure link each.
    steps, relationships, bases = (rules.positions(answers, q) for q in ("6.3", "6.4", "6.5"))
    seen = set()
    for i, step in enumerate(steps):
        if step == "@not-in-list":
            raise ProposeRefused("6.3 names a step that the ontology does not hold. A new value stream step goes to the "
                                 "process map request")
        if not step or step.startswith("@"):
            continue
        step = linked("6.3", step, "vsprocess", "a step of a value stream")
        if step in seen:
            raise ProposeRefused(f"6.3 names the step {step} twice. A step takes one link to a measure")
        seen.add(step)
        relationship = linked("6.4", relationships[i] if i < len(relationships) else "", "rel", "a way a step uses a measure")
        link = f"mlink:{step.split(':', 1)[1]}--{key}"
        changes += [Change("create edge", step, predicate="vs:measureLink", target=link),
                    Change("create edge", link, predicate="vs:measure", target=subject),
                    Change("create edge", link, predicate="vs:relationship", target=relationship)]
        facts.append((link, "dcterms:bibliographicCitation", bases[i] if i < len(bases) else ""))
    # The view that gives its values (7.1), the data product it is part of (6.6) and the assistant (7.8).
    if "@not-in-list" in rules.values(answers, "7.1"):
        raise ProposeRefused("7.1 names a view that the ontology does not hold. A new view is a data product, and needs a "
                             "specialist, as the reference-item form says of a table built from other tables")
    pricing = other_modules._pricing(root, ("tables", "agents"))
    if one("7.1"):
        view = linked("7.1", one("7.1"), "table", "a table of the data-product module")
        row = next((t for t in pricing.rows["tables"] if t["slug"] == view.split(":", 1)[1]), {})
        if row.get("layer") != "metric-view":
            raise ProposeRefused(f"7.1 names {view}, which is not a metric view. Only a metric view serves a measure")
        if "@not-in-list" in rules.values(answers, "6.6"):
            raise ProposeRefused(f"6.6 names a data product that the ontology does not hold, and the view of 7.1 is part "
                                 f"of {other_modules.WHOLE}")
        product = linked("6.6", one("6.6"), "product", "a data product") if one("6.6") else other_modules.WHOLE
        if product != other_modules.WHOLE:
            raise ProposeRefused(f"6.6 names {product}, and the view of 7.1 is part of {other_modules.WHOLE}")
        changes.append(Change("create edge", view, predicate="dp:servesMeasure", target=subject))
        if one("7.8"):
            agent = next((a for a in pricing.rows["agents"] if a["label"].casefold() == one("7.8").casefold()), None)
            if agent is None:
                raise ProposeRefused(f'7.8 names "{one("7.8")}", which is not an assistant of the data-product module. '
                                     "A new assistant needs a specialist")
            if view.split(":", 1)[1] not in agent["uses"].split(";"):
                changes.append(Change("create edge", f"agent:{agent['slug']}", predicate="prov:used", target=view))
    elif one("7.8"):
        raise ProposeRefused("7.8 names an assistant, and 7.1 names no view for it to answer from")
    # A sentence back in the scope note of each measure it is mistaken for (5.2).
    for m in rules.real_values(answers, "5.2"):
        facts.append((linked("5.2", m, "measure", "a measure of the kpi module"), "skos:scopeNote",
                      f"Not {name}: the scope note of {name} says how the two differ."))
    notes = []
    if one("6.7") == "yes":
        notes.append("6.7 is yes. The market-data module needs the KPI's named series, which this form does not "
                     "collect. Model them in market-data, as the check's routing says.")
    if one("7.7"):
        notes.append("7.7 stays in the form's file: the ontology has no property for the measure or column of a view yet.")
    return key, changes, facts, notes


def domain_facts(intake, root):
    """The short key of the domain and the facts a domain activation asks for (kpi_store/change/domains.py)."""
    from kpi_store.intake import rules
    one = lambda key: "".join(rules.values(intake.answers, key)[:1])
    _, held = domains.read(root)
    try:
        facts = domains.facts_of(one("D1"), one("D2"), held, reference_items.slug)
    except ChangeRefused as err:
        raise ProposeRefused(str(err)) from None
    return facts[0][0].split(":", 1)[1], facts


def _role_names(t):
    """Each name that names one role of the organization tables, by its folded form: (the name as the map holds it,
    the role it is registered to). A role's own name, and the name the organization gives it, find it too."""
    roles = {r["slug"]: r for r in t.rows["roles"]}
    single = [(row["source_text"], row["roles"]) for row in t.rows["role-register"] if ";" not in row["roles"]]
    out = {text.casefold(): (text, slug) for text, slug in single}
    for text, slug in single:
        for label in (roles.get(slug, {}).get("label"), roles.get(slug, {}).get("preferred_label")):
            if label:
                out.setdefault(label.casefold(), (text, slug))
    return out


RACI_PROCESS = re.compile(r"[A-Z]+ \d+(?:\.\d+)*")


def _new_items(answers, lists, roles, slug_of, data, rows):
    """The P1 entries that are new business areas, processes and steps (core_release.py), from P2, P3 and P8: (the
    KGCL changes, the facts, {name: number} of the new processes). A P1 entry without an answer to P2 must be a role."""
    from kpi_store.intake import rules
    straight = lambda values: [v.replace(kgcl.TYPOGRAPHIC, "'") for v in values]   # as process_map_changes does
    names, parents, purposes = (rules.positions(answers, q) for q in ("P1", "P2", "P3"))
    names, purposes = straight(names), straight(purposes)
    at = lambda values, i: values[i] if i < len(values) else ""
    processes = {i["id"]: i for i in lists.get("processes", [])}
    nodes = process_map.processes(data)
    area_ids = {i["id"]: i for i in lists.get("business-areas", [])}
    changes, facts, numbered, areas, pending = [], [], {}, {}, []
    for i, name in enumerate(names):
        if not name:
            continue
        where, purpose = at(parents, i), core_release.split_description(" ".join(at(purposes, i).split()))
        if where == "@role" or (not where and name.casefold() in roles):
            if name.casefold() not in roles:
                raise ProposeRefused(f'P2 says "{name}" is a new role, and P5 does not describe it')
            continue
        if not where:
            raise ProposeRefused(f'P1 names "{name}", which is neither a role of the organization module nor a new role '
                                 "of P5. Say in P2 where it goes: under a process of the map, or as a new business area")
        if not purpose[0]:
            raise ProposeRefused(f'P3 gives no purpose for "{name}". Its first sentence becomes its definition')
        if where == "@business-area":
            slug = reference_items.slug(name)
            if not slug:
                raise ProposeRefused(f'P1: "{name}" has no letter or digit to make its short key from')
            if area_ids.get(core_release.PREFIXES["area"] + slug) or slug in areas:
                raise ProposeRefused(f'P1 names "{name}" as a new business area, and core holds that business area already')
            areas[slug] = name
            changes += core_release.area_changes(slug, name, " ".join(purpose).strip())
            continue
        if where not in processes or not where.startswith(core_release.PREFIXES["proc"]):
            raise ProposeRefused(f'P2: the place of "{name}" is not a process of the process map')
        if any(n.casefold() == name.casefold() for n, _, _ in pending):
            raise ProposeRefused(f'P1 names "{name}" twice as a new process. Give each new process its own name, or send '
                                 "each in a request of its own")
        pending.append((name, where, " ".join(p for p in purpose if p)))
    chosen = "".join(rules.values(answers, "P8")[:1])
    for name, where, description in pending:
        parent = processes[where]
        if chosen == "@new-area":
            if len(areas) != 1:
                raise ProposeRefused(f"P8 names the new business area of this request, and the request adds {len(areas)}")
            area = next(iter(areas))
        elif chosen:
            area = chosen[len(core_release.PREFIXES["area"]):]
        elif len(parent.get("areas", [])) == 1:
            area = parent["areas"][0][len(core_release.PREFIXES["area"]):]
        else:
            raise ProposeRefused(f'"{name}" goes under {parent["label"]}, whose processes belong to '
                                 f"{len(parent.get('areas', []))} business areas. Say in P8 which one it belongs to")
        node = nodes.get(next((n for n, s in slug_of.items() if s == where[len(core_release.PREFIXES["proc"]):]), ""))
        if node is None:
            raise ProposeRefused(f'P2: {parent["label"]} has no number in the process map, so "{name}" cannot go under it')
        number = core_release.next_number(node, data, rows, taken=set(numbered.values()))
        lines, more = core_release.node_changes(number, node["level"] + 1, name, description, slug_of[node["id"]], area)
        changes += lines
        facts += more
        numbered[name] = number
    return changes, facts, numbered


def process_map_changes(intake, root, lists):
    """The short key of the proposal, the KGCL changes, the facts and the notes for the Architect of a process map
    request: its new roles (P5), its new business areas, processes and steps (P1 with P2, P3 and P8), and its RACI
    lines (P6)."""
    from kpi_store.intake import rules
    answers = intake.answers
    t = process_map.tables(root)
    known = _role_names(t)
    new = {}
    # A KGCL line writes a straight apostrophe as the typographic one and reads it back as straight, so the names
    # and the definitions take the straight one: the facts, the ids and the lines then agree.
    straight = lambda text: text.replace(kgcl.TYPOGRAPHIC, "'")
    for line in (straight(l).strip() for l in "\n".join(rules.values(answers, "P5.detail")).splitlines()):
        if not line:
            continue
        name, sep, definition = (part.strip() for part in line.partition(":"))
        if not sep or not name or not definition:
            raise ProposeRefused(f'P5: "{line}" is not a new role written as "<its name>: <what it does>". Write one line '
                                 "for each new role")
        if name.casefold() in known:
            raise ProposeRefused(f'P5 names "{name}" as a new role, and the organization module holds that role already')
        key = reference_items.slug(name)
        if not key or name.casefold() in {n.casefold() for n in new}:
            raise ProposeRefused(f'P5: "{name}" is named twice, or has no letter or digit to make its short key from')
        other = next((n for n, (k, _) in new.items() if k == key), None)
        if other:
            raise ProposeRefused(f'P5: "{name}" has the short key {key}, as "{other}" has. Give each new role a name of '
                                 "its own")
        new[name] = (key, definition)
    names = {n.casefold(): (n, key) for n, (key, _) in new.items()} | known
    slug_of = process_map.slugs(root)
    data = process_map.read_map(root)[1]
    nodes = process_map.processes(data)
    changes, facts, numbered = _new_items(answers, lists, names, slug_of, data, core_release.read_identity(root))
    sources = "; ".join(rules.values(answers, "P7"))
    for name, (key, definition) in new.items():
        changes += [Change("create node", f"role:{key}", text=name), Change("add definition", f"role:{key}", text=definition)]
        facts.append((f"role:{key}", process_map.NOTE, f"Added from a process map request. Its sources: {sources}."))
    replaced = {r["slug"]: r["replaced_by"] for r in t.rows["roles"] if r["replaced_by"]}
    new_slugs = {number: core_release.slug_of(number) for number in numbered.values()}
    for n, line in enumerate(map(straight, rules.values(answers, "P6")), 1):
        parts = [part.strip() for part in line.split(",")]
        if len(parts) < 3:
            raise ProposeRefused(f'P6, line {n}: "{line}" is not written as "<the process>, <the role>, <responsible, '
                                 'accountable, consulted or informed>"')
        level, role, place = parts[-1].lower(), ", ".join(parts[1:-1]), parts[0]
        if level not in process_map.LEVELS:
            raise ProposeRefused(f'P6, line {n}: "{parts[-1]}" is not one of responsible, accountable, consulted or informed')
        found = RACI_PROCESS.fullmatch(place)
        number = numbered.get(next((k for k in numbered if k.casefold() == place.casefold()), ""), "")
        if not number and found and found.group(0) in nodes and found.group(0) in slug_of:
            number = found.group(0)
        if not number:
            raise ProposeRefused(f'P6, line {n}: "{place}" is neither a process of the process map, named by its number '
                                 "such as CM 1.1.2, nor a new process of P1, named as P1 names it")
        if role.casefold() not in names:
            raise ProposeRefused(f'P6, line {n}: "{role}" is neither a role of the organization module nor a new role of P5')
        text, registered = names[role.casefold()]
        lines, fact = process_map.entry_changes(new_slugs.get(number) or slug_of[number], level, registered,
                                                replaced.get(registered, registered), text)
        changes += lines
        facts.append(fact)
    if not changes:
        raise ProposeRefused("the request asks for no new role, process, step, business area or RACI entry")
    notes = []
    if rules.real_values(answers, "P5"):
        notes.append("P5 names roles the organization module holds. A role changes only through the RACI lines of P6; "
                     "the rest of P5 stays in the form's file.")
    if rules.values(answers, "P4"):
        notes.append("P4 stays in the form's file. Each step of a new process goes in as an entry of P1 of a request of "
                     "its own, once the process is in the map, with its parent in P2 and its purpose in P3.")
    key = next((c.subject.split(":", 1)[1] for c in changes if c.kind == "create node"), "raci")
    return key, changes, facts, notes


def check_process_map(changes, facts, root):
    """The propose command's check of a process map request: its core part, then its roles and RACI entries on the
    map as the core part leaves it."""
    core = [c for c in changes if core_release.is_core(c)]
    core_facts = [f for f in facts if f[0].startswith("proc:")]
    others = [c for c in changes if not core_release.is_core(c)]
    after = None
    if core:
        _, _, text, rows = core_release._edit(core, core_facts, root)
        after = (text, rows)
    if others:
        process_map.check_changes(others, [f for f in facts if not f[0].startswith("proc:")], root, after)


def domain_summary(change_id, source, facts, route, record, root):
    """summary.txt of a domain activation."""
    subject = facts[0][0]
    _, held = domains.read(root)
    entry = next((d for d in held if d["id"] == subject.split(":", 1)[1]), None)
    said = {prop: value for _, prop, value in facts}
    name = said.get("label") or entry["label"]
    text = [f"Proposal {change_id}", "", f"From the form: {source}",
            f'The domain: "{name}" ({subject}), in {domains.SETTINGS.as_posix()}', "", "What changes:"]
    text.append("  - The domain is added to the list of domains." if entry is None else
                "  - The domain is in the list of domains, and is not active.")
    if "description" in said:
        text.append(f'  - Its description becomes: "{said["description"]}"')
    text += ["  - It becomes active, so the KPI form offers it in question 1.5.", "",
             "The ontology holds no list of domains, so no module of the ontology changes. The proposal holds facts and "
             f"no KGCL line: each row of {proposal.FACTS_FILE} is one field of the domain's entry.", "",
             f"The route: {route}. This is {ROUTE_WHY[route]}.", "", "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The facts, in {proposal.FACTS_FILE}:"] + [f"  {row}" for row in proposal.facts_text(facts).splitlines()]
    text += ["", "Nothing has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


def process_map_summary(change_id, source, changes, facts, notes, lines, route, record, lists):
    """summary.txt of a process map request: its new business areas, processes, steps and roles, and its RACI
    entries, in plain words."""
    label = {"proc:" + i["id"][len(kpi_tables.PREFIXES["proc"]):]: i["label"] for i in lists.get("processes", [])}
    label.update({"area:" + i["id"][len(core_release.PREFIXES["area"]):]: i["label"] for i in lists.get("business-areas", [])})
    fact = {(s, p): v for s, p, v in facts}
    label.update({c.subject: f'{fact.get((c.subject, core_release.NOTATION), "")} {c.text}'.strip() if c.subject.startswith("proc:")
                  else c.text for c in changes if c.kind == "create node"})
    core = any(core_release.is_core(c) for c in changes)
    modules = " and ".join(m for m, on in (("core", core), ("organization", any(not core_release.is_core(c) for c in changes)))
                           if on)
    text = [f"Proposal {change_id}", "", f"From the form: {source}",
            f"The change: the process map{' and its roles' if 'organization' in modules else ''}, in the {modules} "
            f"module{'s' if ' and ' in modules else ''}", "",
            "What it adds:"]
    edges = {}
    for c in changes:
        if c.kind == "create edge":
            edges.setdefault(c.subject, {})[c.predicate] = c.target
    for c in changes:
        if c.kind == "create node" and c.subject.startswith("area:"):
            text.append(f'  - A new business area named "{c.text}" ({c.subject}).')
        elif c.kind == "create node" and c.subject.startswith("proc:"):
            level = int(fact[(c.subject, core_release.LEVEL)])
            what = "process" if level <= 3 else "step"
            parent, area = edges[c.subject]["skos:broader"], edges[c.subject]["core:businessDomain"]
            text.append(f'  - A new {what}, {label[c.subject]} ({c.subject}), at level {level}, under '
                        f'{label.get(parent, parent)}, in the business area {label.get(area, area)}.')
        elif c.kind == "create node":
            text.append(f'  - A new role named "{c.text}" ({c.subject}), a position.')
        elif c.kind == "add definition":
            text.append(f'    Its definition: "{c.text}"')
            if (c.subject, core_release.SCOPE) in fact:
                text.append(f'    Its scope note: "{fact[(c.subject, core_release.SCOPE)]}"')
    names = {s: v for s, p, v in facts if p == process_map.TEXT}
    for a, parts in edges.items():
        if a.startswith("asg:"):
            text.append(f'  - A RACI entry: "{names[a]}" is {parts["orgm:raciLevel"].split(":", 1)[1]} for the process '
                        f'{label.get(parts["orgm:forProcess"], parts["orgm:forProcess"])}.')
    if core:
        text += ["", "core is released at its next minor version. The apply command writes the new processes into the "
                 "process map, freezes the map, writes the core builder and its changelog, and releases every module "
                 "that depends on core."]
    text += [""] + [f"For the Architect: {note}" for note in notes] if notes else []
    text += ["", f"The route: {route}. This is {ROUTE_WHY[route]}.", "", "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The KGCL lines, in {proposal.CHANGE_FILE}:"] + [f"  {line}" for line in lines]
    text += ["", f"The facts, in {proposal.FACTS_FILE}:"] + [f"  {row}" for row in proposal.facts_text(facts).splitlines()]
    text += ["", "Nothing in the ontology has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


def new_module_summary(change_id, source, key, spec, rows, lines, facts, route, record):
    """summary.txt of a new module: the module and what it holds, in plain words."""
    text = [f"Proposal {change_id}", "", f"From the form: {source}",
            f'The new module: "{spec["title"]}" ({key}), of the {spec["pattern"]} pattern, at {new_module.VERSION}', "",
            f'What it covers: "{spec["description"]}"', f'The documents it rests on: "{spec["citation"]}"', "",
            "What it adds:"] + new_module.summary_lines(spec, rows)
    text += ["", "The apply command writes the module's folder (its table, builder, shapes, test and README), registers the "
             "module in every place the release lists its modules, releases it at 1.0.0, and rebuilds the catalog, the "
             "projection manifest, the competency questions, the KPI intake pack and the pages."]
    text += ["", f"The route: {route}. This is {NEW_MODULE_WHY}.", "", "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The KGCL lines, in {proposal.CHANGE_FILE}:"] + [f"  {line}" for line in lines]
    text += ["", f"The facts, in {proposal.FACTS_FILE}:"] + [f"  {row}" for row in proposal.facts_text(facts).splitlines()]
    text += ["", "Nothing in the ontology has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


RELATIONSHIP_WORDS = {"informs": "as an input", "benchmarks": "as a benchmark", "measures-performance": "as a result it tracks"}
FACT_WORDS = {"pop:includes": 'What it counts: "{}"', "pop:excludes": 'What it leaves out: "{}"',
              "pop:populationEvidence": 'Where its population is written down: "{}"',
              "kpi:kpiCandidate": "A strong candidate to become a KPI: {}.", "kpi:classificationTest": "The test that decided its kind: {}.",
              "kpi:classificationReason": 'Why it has that kind: "{}"', "kpi:comparedAgainst": 'What it is compared against: "{}"',
              "kpi:publicCounterpart": 'Its closest published measure: "{}"', "dcterms:bibliographicCitation": 'Where the source says it: "{}"',
              "kpi:grain": 'How often it is stated, and its breakdowns: "{}"', "kpi:basis": 'How it is worked out: "{}"',
              "skos:scopeNote": 'How it differs from the measures it is mistaken for: "{}"',
              "skos:note": 'An ID another asset gives it: "{}"'}


def kpi_summary(change_id, source, changes, facts, notes, lines, route, record, lists):
    """summary.txt of a new KPI: the new measure, and what it changes in the other modules, in plain words."""
    label = {i["id"]: i["label"] for name in ("sources", "roles", "processes", "measures", "value-stream-steps", "platform-tables")
             for i in lists.get(name, [])}

    def named(target):
        return label.get(other_modules.iri(target), target)
    step_of = {c.target: c.subject for c in changes if c.predicate == "vs:measureLink"}
    edge = {"kpi:measureKind": lambda t: f"Its kind: {new_measures.tail(t).replace('-', ' ')}.",
            "dcterms:source": lambda t: f"The document it comes from: {named(t)}.",
            "kpi:usedBy": lambda t: f"A role that uses it: {named(t)}.",
            "kpi:informsProcess": lambda t: f"A process it informs: {named(t)}.",
            "kpi:notToBeConfusedWith": lambda t: f"A measure it is mistaken for: {named(t)}."}

    def said(c):
        if c.kind == "add definition":
            return f'Its definition: "{c.text}"'
        if c.kind == "create synonym":
            return f'The other name "{c.text}".'
        if c.predicate == "vs:relationship":
            return (f"A value stream step that uses it: {named(step_of[c.subject])}, "
                    f"{RELATIONSHIP_WORDS[new_measures.tail(c.target)]}.")
        if c.predicate == "dp:servesMeasure":
            return f"The view that gives its values: {named(c.subject)}."
        if c.predicate == "prov:used":
            return f"An assistant that now answers from that view: {c.subject}."
        return edge[c.predicate](c.target) if c.predicate in edge else None
    first = changes[0]
    text = [f"Proposal {change_id}", "", f"From the form: {source}",
            f'The new measure: "{first.text}" ({first.subject}), in the kpi module', "",
            f"What it adds, as KGCL lines in {proposal.CHANGE_FILE}:", f'  - A measure named "{first.text}".']
    text += [f"  - {said(c)}" for c in changes[1:] if said(c)]
    text += ["", f"What it adds, as facts in {proposal.FACTS_FILE} (KGCL cannot write them):"]
    for subject, prop, value in facts:
        if subject.startswith("mlink:"):
            text.append(f'  - What says the step {named(step_of[subject])} uses it: "{value}"')
        elif subject != first.subject:
            text.append(f'  - A sentence for the scope note of {named(subject)}: "{value}"')
        else:
            text.append(f"  - {FACT_WORDS[prop].format(value)}")
    kind = new_measures.tail(next(c.target for c in changes if c.predicate == "kpi:measureKind"))
    prefix = new_measures.PREFIX.get(kind)
    text += ["", f"Its identifier: the apply gives it the next free {prefix}- number." if prefix else
             f"Its identifier: none, because a {kind.replace('-', ' ')} takes none."]
    reached = other_modules.modules_of(changes)
    text += ["", "The changes reach these modules: " + ", ".join(f"{m} ({r})" for m, r in reached.items()) + "."]
    text += [""] + [f"For the Architect: {note}" for note in notes] if notes else []
    text += ["", f"The route: {route}. This is {ROUTE_WHY[route]}.", "", "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The KGCL lines, in {proposal.CHANGE_FILE}:"] + [f"  {line}" for line in lines]
    text += ["", f"The facts, in {proposal.FACTS_FILE}:"] + [f"  {row}" for row in proposal.facts_text(facts).splitlines()]
    text += ["", "Nothing in the ontology has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


def signatures(cat, intake):
    """The approval record's signatures from the form's sign-off: each needed signer's role, name and date, and the
    words the signature means on the form."""
    out = []
    for signer in cat.signers(intake.form):
        given = intake.sign_offs.get(signer["id"], {})
        signed = given.get("name", "").strip() and given.get("date", "").strip()
        if not cat.is_needed(signer, intake.form, intake.answers) and not signed:
            continue   # a signature the change does not need, and that nobody gave
        out.append({"role": SIGNERS[signer["id"]], "name": given.get("name", "").strip(),
                    "date": given.get("date", "").strip(), "words": cat.meaning(signer, intake.form)})
    return out


def summary(change_id, source, measure, changes, lines, route, compatible, record, processes=None):
    """summary.txt: the proposal in plain words. `processes` gives a process's label by its id (proc:<id>)."""
    label = {"proc:" + p["id"][len(kpi_tables.PREFIXES["proc"]):]: p["label"] for p in processes or []
             if p["id"].startswith(kpi_tables.PREFIXES["proc"])}
    said = {"rename": lambda c: f'Rename it from "{c.old}" to "{c.text}".',
            "change definition": lambda c: f'Change its definition to: "{c.text}"',
            "create synonym": lambda c: f'Add the other name "{c.text}".',
            "remove synonym": lambda c: f'Remove the other name "{c.text}".',
            "create edge": lambda c: f"Link it to the process {label.get(c.target, c.target)}.",
            "delete edge": lambda c: f"Remove its link to the process {label.get(c.target, c.target)}."}
    answer = {"yes": "yes", "no": "no", "not-sure": "not sure"}.get(compatible, compatible)
    text = [f"Proposal {change_id}", "",
            f"From the form: {source}",
            f'The measure: {measure["label"]} (measure:{measure["notation"]})', "",
            "What changes:"]
    text += [f"  - {said[c.kind](c)}" for c in changes]
    text += ["", f'Would every report and answer that used the old meaning still be correct? The form says: {answer}.',
             f"The route: {route}. This is {ROUTE_WHY[route]}.", "",
             "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The KGCL lines, in {proposal.CHANGE_FILE}:"] + [f"  {line}" for line in lines]
    text += ["", "Nothing in the ontology has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


def item_summary(change_id, source, key, changes, lines, route, record, lists):
    """summary.txt of a reference item: the new item in plain words."""
    label = {i["id"]: i["label"] for name in ("systems", "system-kinds", "system-sources", "table-sources")
             for i in lists.get(name, [])}

    def named(target):
        return label.get(str(reference_items.iri(target)), target)
    kind = reference_items.BY_PREFIX[changes[0].subject.split(":", 1)[0]]
    said = {"add definition": lambda c: f'Its definition: "{c.text}"',
            "create synonym": lambda c: f'The other name "{c.text}".'}
    edge = {"sys:systemKind": "Its kind: {}.", "sys:namedBy": "The document that names it: {}.",
            "dcterms:source": "A source it rests on: {}.", "dp:layer": "Its layer: replica, a copy of a system's table.",
            "dp:copiesSystem": "The system whose table it copies: {}."}
    text = [f"Proposal {change_id}", "", f"From the form: {source}",
            f'The new item: {kind.what}, "{changes[0].text}" ({changes[0].subject}), in the {kind.module} module', "",
            "What it adds:", f'  - {kind.what[0].upper() + kind.what[1:]} named "{changes[0].text}".']
    for c in changes[1:]:
        text.append("  - " + (said[c.kind](c) if c.kind in said else edge[c.predicate].format(named(c.target))))
    text += ["", f"The route: {route}. This is {ROUTE_WHY[route]}.", "", "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The KGCL lines, in {proposal.CHANGE_FILE}:"] + [f"  {line}" for line in lines]
    text += ["", "Nothing in the ontology has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


def _change_id(out, root, number, notation, today, taken):
    """The proposal's name: the form's request number when it has the form of a change id, else <date>-<the measure's
    short key>; with -2, -3 and so on when a proposal or an approval record of that name exists already."""
    base = number if approval.CHANGE_ID.fullmatch(number or "") else f"{today}-{notation}"
    change, n = base, 1
    while change.lower() in taken or (out / change).exists() or approval.record_path(root, change).exists():
        n += 1
        change = f"{base}-{n}"
    return change


def drafted_summary(change_id, source, key, draft, files, lines, facts, route, record, root):
    """summary.txt of a module an AI drafted: what the new things mean, the gates, and who signed."""
    spec = draft["module"]
    text = [f"Proposal {change_id}", "", f"From the form: {source}",
            f'The new module: "{spec["title"]}" ({key}), of new modelling that an AI drafted, at {new_module.VERSION}', "",
            f'What it covers: "{spec["description"]}"', f'The documents it rests on: "{spec["citation"]}"', ""]
    text += drafted.summary_lines(spec, files, draft, root)
    text += ["", f"The draft's files, in {drafted.DRAFT_FOLDER}/: " + ", ".join(sorted(files)) + ". The apply command "
             "writes them as the module's folder, with a builder, a test file and a README, registers the module in every "
             "place the release lists its modules, releases it at 1.0.0, and rebuilds the catalog, the projection "
             "manifest, the competency questions, the KPI intake pack and the pages."]
    text += ["", f"The route: {route}. This is {NEW_MODULE_WHY}.", "", "Who signed:"]
    text += [f"  - {s['role']}, on {s['date']}" for s in record["signatures"]]
    text += ["", f"The KGCL lines, in {proposal.CHANGE_FILE}:"] + [f"  {line}" for line in lines]
    text += ["", f"The facts, in {proposal.FACTS_FILE}:"] + [f"  {row}" for row in proposal.facts_text(facts).splitlines()]
    text += ["", "Nothing in the ontology has changed yet. To apply this proposal, run in the release folder:",
             "  python -m kpi_store.apply <the path of this folder>", ""]
    return "\n".join(text)


def _with_ai(text, record):
    """summary.txt with the lines of the form's AI step before its closing lines."""
    from kpi_store.ai import suggest
    lines = text.split("\n")
    at = max(i for i, line in enumerate(lines) if line.startswith("Nothing"))
    return "\n".join(lines[:at] + suggest.summary_lines(record) + [""] + lines[at:])


def propose(files, out=None, release_root=".", pack=None, now=None, say=print):
    """Checks every answers file, then writes one proposal folder for each and returns their paths. Raises
    ProposeRefused, with no proposal written, when any file is refused. `pack` is a KPI intake pack folder other
    than the release's own; the check then does not compare its pick lists with the release's packages.

    A KPI form that names a domain or a process the release lacks waits on the run's domain activations and process
    map requests: they are applied first in a temporary copy of the release, and the KPI form is read and checked
    against that copy (_settle)."""
    root = Path(release_root).resolve()
    files = [Path(f) for f in files]
    if not files:
        raise ProposeRefused("name at least one answers file")
    out = Path(out) if out else files[0].parent / "proposals"
    if out.resolve() == root or out.resolve().is_relative_to(root):
        raise ProposeRefused(f"{out} is inside the release folder. Keep proposals outside it, as the filled forms are: the "
                             "apply command commits the release and refuses one with files that are not committed. "
                             "Name another folder with --out")
    try:
        cat, data = _pack(root, pack)
    except Exception as err:   # the catalogue's and the pick lists' own errors say what is wrong
        raise ProposeRefused(f"the KPI intake pack cannot be read: {err}") from None
    today = (now or dt.datetime.now(dt.timezone.utc)).strftime("%Y-%m-%d")
    forms = {_read(path, cat, data).form for path in files}   # so that a KPI form may wait on a form of the run
    read = [(path, *read_form(path, cat, data, root, stale_check=pack is None, forms=forms)) for path in files]
    planned, taken, settling = [], set(), {}
    for path, intake, waiting in read:
        if not waiting:
            planned.append(_plan(path, intake, cat, data, root, out, today, taken))
            settling.setdefault(intake.form, []).append(planned[-1])
    waiting = [(path, intake, {SETTLED_BY[o] for o in w}) for path, intake, w in read if w]
    first, followed = [], set()
    if waiting and pack is not None:
        raise ProposeRefused("a KPI form that waits on other forms of the run is checked against the release's own KPI "
                             "intake pack, and a pack was named")
    if waiting:
        # The forms the KPI forms wait on: the domain activations first, then the process map requests, each
        # applied in a run of its own.
        needed = set().union(*(w for _, _, w in waiting))
        first = [p for form in (DOMAIN, PROCESS_MAP) if form in needed for p in settling.get(form, [])]
        with tempfile.TemporaryDirectory(prefix="kpi-store-propose-") as tmp:
            staging, added = _settle(Path(tmp), first, root, cat)
            cat2, data2 = _pack(staging, None)   # _settle read it after the last apply
            for path, intake, needs in waiting:
                intake = _settled_form(path, intake, cat, data, cat2, data2, staging, [p[0].name for p in first])
                # The proposals that add an entry the form now names, in the order they are applied.
                from kpi_store.intake import rules
                used = {(cat.by_id[q]["source"], v) for q in SETTLED_QUESTIONS for v in rules.values(intake.answers, q)}
                after = [p[0].name for p, ids in zip(first, added) if ids & used]
                followed.update(after)
                planned.append(_plan(path, intake, cat2, data2, staging, out, today, taken, after))
    written = []
    for folder, changes, record, text, lines, facts, extra in planned:
        proposal.write(folder, changes, record, text, facts, extra)
        written.append(folder)
        counted = ([f"{len(lines)} change{'s' if len(lines) != 1 else ''}"] if lines else []) + \
            ([f"{len(facts)} fact{'s' if len(facts) != 1 else ''}"] if facts else [])
        say(f"wrote the proposal {folder.as_posix()}: {' and '.join(counted)}, "
            f"route {record['route']}")
    if followed:
        order = [p[0] for p in first if p[0].name in followed] + written[-len(waiting):]
        say("Apply these in this order, one run each, as each KPI form names what the forms before it add:")
        for folder in order:
            say(f"  python -m kpi_store.apply {folder.as_posix()}")
    say("Nothing in the ontology has changed. Read each summary.txt, then apply with: python -m kpi_store.apply <proposal folder>")
    return written


def _settle(tmp, settling, root, cat):
    """A copy of the release, in `tmp`, with the domain activations and process map requests applied, each in a run of
    its own, as the apply command will apply them. Returns its folder and, for each proposal, the ids of the entries
    the copy's forms offer after it that they did not offer before it, as (the list, the id), for the questions in
    SETTLED_QUESTIONS (`cat` names their lists)."""
    from kpi_store import apply as apply_cmd, cut
    staging, folders = tmp / "release", tmp / "proposals"
    shutil.copytree(root, staging, ignore=shutil.ignore_patterns(*cut.IGNORED))
    try:
        offered = _offered(cat, *_pack(staging, None))
    except Exception as err:
        raise ProposeRefused(f"the KPI intake pack of the release cannot be read: {err}") from None
    added = []
    for folder, changes, record, text, lines, facts, extra in settling:
        copy = proposal.write(folders / folder.name, changes, record, text, facts, extra)
        try:
            apply_cmd.apply([copy], staging, say=lambda *_: None)
            now = _offered(cat, *_pack(staging, None))
        except (ChangeRefused, cut.CutFailed, cut.CutRefused) as err:
            raise ProposeRefused(f"{folder.name} could not be applied to a copy of the release, so the KPI forms that "
                                 f"wait on it cannot be checked: {err}") from None
        except Exception as err:   # the catalogue's and the pick lists' own errors say what is wrong
            raise ProposeRefused(f"the KPI intake pack cannot be read after {folder.name}: {err}") from None
        added.append(now - offered)
        offered = now
    return staging, added


def _offered(cat, now_cat, data):
    """Each entry the forms offer for a question of SETTLED_QUESTIONS, as (its list, its id): one list's id never
    stands for another's, such as a domain and a module that share a short key. `cat` names each question's list,
    and `now_cat` and `data` are the pack that offers them; a domain counts only when it is active."""
    out = set()
    for source in {cat.by_id[q]["source"] for q in SETTLED_QUESTIONS}:
        fixed = now_cat.fixed_list(source)
        items = fixed if fixed is not None else data["lists"].get(source, [])
        out |= {(source, i["id"]) for i in items if i.get("active") is not False and not i.get("hidden")}
    return out


def _settled_form(path, intake, cat, data, cat2, data2, staging, after):
    """The KPI form, read against the copy of the release that the run's other proposals changed: each "not in the
    list" answer is read as the one entry that the copy offers and the release did not offer, or offered as not
    active, whose name is the name the form gives for the missing entry, in any case, and without a process's
    number. Refused unless the form is then complete and signed."""
    from kpi_store.intake import check, picklists, rules
    from kpi_store.intake.catalogue import CHOICE_TYPES
    answers = dict(intake.answers)
    for question in cat2.questions_of(intake.form):
        held = rules.positions(answers, question["id"])
        if question["type"] not in CHOICE_TYPES or NOT_IN_LIST not in held:
            continue
        name = _fold("".join(rules.values(answers, f'{question["id"]}.detail')[:1]))
        before = {o["id"] for o in rules.options(cat, data["lists"], question) if o.get("active") is not False}
        new = [o for o in rules.options(cat2, data2["lists"], question, answers)
               if o["id"] not in before and o.get("active") is not False]
        hits = [o for o in new if name and _fold(_plain(o)) == name]
        if len(hits) != 1:
            continue   # the check below says that the entry is still missing
        answers[question["id"]] = rules.as_answer(question, [hits[0]["id"] if v == NOT_IN_LIST else v for v in held])
        answers.pop(f'{question["id"]}.detail', None)
    intake = dataclasses.replace(intake, answers=answers)
    report = check.check(cat2, data2, intake, picklists.stale_modules(data2, staging))
    if not report.complete:
        raise ProposeRefused(f"{Path(path).name} is not complete and signed even after {_names(after)}, read against "
                             f"the release as {'it leaves' if len(after) == 1 else 'they leave'} it. The name the form "
                             f"gives for a missing entry must be the name the other form gives it. To settle: "
                             f"{'; '.join(report.blocking)}")
    return intake


def _fold(text):
    """A name with its case, its spaces and its apostrophes folded, as the forms' names are compared."""
    return " ".join(str(text).replace(kgcl.TYPOGRAPHIC, "'").casefold().split())


def _plain(option):
    """An option's name without the number a process's label starts with, such as CM 1.1.8."""
    label = option["label"]
    if option.get("level") is not None:
        number, _, rest = label.partition(" ")
        number2, _, rest2 = rest.partition(" ")
        if RACI_PROCESS.fullmatch(f"{number} {number2}"):
            return rest2
    return label


def _names(proposals_or_ids):
    names = [p[0].name if isinstance(p, tuple) else p for p in proposals_or_ids]
    return names[0] if len(names) == 1 else f"{', '.join(names[:-1])} and {names[-1]}"


def _after_text(after):
    one = len(after) == 1
    return (f"\nApply this proposal after {_names(after)}{'' if one else ', each in a run of its own and in that order'}"
            f": the KPI form names what {'it adds' if one else 'they add'}, and this proposal was checked against the "
            f"release as {'it leaves' if one else 'they leave'} it. The apply command refuses it until then.\n")


def _plan(path, intake, cat, data, root, out, today, taken, after=()):
    """One proposal, planned and checked against the release at `root`, and not written: (folder, changes, record,
    summary, lines, facts, extra). `after` names the proposals of the run that must be applied before it."""
    ai = _ai_record(path, intake)
    facts, draft, draft_files = [], None, {}
    if intake.form == KPI:
        key, changes, facts, notes = kpi_changes(cat, intake, data["lists"], root)
        module, compatible = "kpi", "yes"
        checks = lambda changes, root: other_modules.check_changes(changes, facts, root)
    elif intake.form == DOMAIN:
        try:
            key, facts = domain_facts(intake, root)
        except ChangeRefused as err:   # the release's settings.toml cannot be read
            raise ProposeRefused(str(err)) from None
        changes, module, compatible = [], "settings", "yes"
        checks = lambda changes, root: domains.check_changes(facts, root)
    elif intake.form == PROCESS_MAP:
        try:
            key, changes, facts, notes = process_map_changes(intake, root, data["lists"])
        except ChangeRefused as err:   # the release's map or organization tables cannot be read
            raise ProposeRefused(str(err)) from None
        module, compatible = "organization", "yes"
        checks = lambda changes, root: check_process_map(changes, facts, root)
    elif intake.form == NEW_MODULE and new_module._one(intake.answers, "N3") == drafted.NEW_MODELLING:
        try:
            key, changes, facts, draft_files, draft = drafted.from_signed_form(path, intake, root,
                                                                                signatures(cat, intake))
        except ChangeRefused as err:
            raise ProposeRefused(f"{path.name}: {err}") from None
        module, compatible = "new", "yes"
        checks = lambda changes, root: None   # from_signed_form ran the draft's checks and gates
    elif intake.form == NEW_MODULE:
        try:
            key, changes, facts, notes = new_module.from_form(intake.answers, root)
        except ChangeRefused as err:
            raise ProposeRefused(f"{path.name}: {err}") from None
        module, compatible = "new", "yes"
        checked = {}
        checks = lambda changes, root: checked.update(result=new_module.check_changes(changes, facts, root))
    elif intake.form == ITEM:
        key, changes = item_changes(intake, data["lists"])
        module, checks, compatible = "new item's", reference_items.check_changes, "yes"
    else:
        measure, changes = changes_of(intake, data["lists"])
        key, module, checks = measure["notation"], "kpi", kpi_tables.check_changes
        compatible = "".join(intake.answers.get("T8", "") or "")
    try:
        checks(changes, root)
    except ChangeRefused as err:
        where = {"settings": domains.SETTINGS.as_posix(), "new": "the release"}.get(module, f"the {module} module")
        raise ProposeRefused(f"{path.name} asks for a change {where} cannot take: {err}") from None
    route = "major" if intake.form == NEW_MODULE else proposal.route_of(changes, compatible)
    change = _change_id(out, root, intake.request.get("number", "").strip(), key, today, taken)
    taken.add(change.lower())   # case does not count: on Windows and macOS TC-1 and tc-1 are one folder
    record = {"change": change, "route": route, "new_module": intake.form == NEW_MODULE,
              "signatures": signatures(cat, intake), **({"ai": ai} if ai else {}),
              **({"draft": draft} if draft else {}), **({"after": list(after)} if after else {})}
    try:
        approval.check(record, proposal.owner_of(changes, facts))
    except ChangeRefused as err:
        raise ProposeRefused(f"{path.name}: the sign-off cannot become an approval record: {err}") from None
    lines = [kgcl.write_line(c) for c in changes]
    if intake.form == KPI:
        text = kpi_summary(change, path.name, changes, facts, notes, lines, route, record, data["lists"])
    elif intake.form == DOMAIN:
        text = domain_summary(change, path.name, facts, route, record, root)
    elif intake.form == PROCESS_MAP:
        text = process_map_summary(change, path.name, changes, facts, notes, lines, route, record, data["lists"])
    elif draft:
        text = drafted_summary(change, path.name, key, draft, draft_files, lines, facts, route, record, root)
    elif intake.form == NEW_MODULE:
        text = new_module_summary(change, path.name, key, *checked["result"], lines, facts, route, record)
    elif intake.form == ITEM:
        text = item_summary(change, path.name, key, changes, lines, route, record, data["lists"])
    else:
        text = summary(change, path.name, measure, changes, lines, route, compatible, record, data["lists"]["processes"])
    if ai:
        text = _with_ai(text, ai)
    extra = {f"{drafted.DRAFT_FOLDER}/{name}": content for name, content in draft_files.items()}
    if after:
        text += _after_text(after)
    return out / change, changes, record, text, lines, facts, extra


def _ai_record(path, intake):
    """The record of the form's AI step, when one is beside it (kpi_store/ai/suggest.py), else None."""
    from kpi_store.ai import AIRefused, suggest
    try:
        return suggest.audit(path, intake)
    except AIRefused as err:
        raise ProposeRefused(str(err)) from None


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m kpi_store.propose",
                                 description="Turn signed forms of the KPI intake pack into proposals. "
                                             "Changes nothing in the ontology.")
    ap.add_argument("files", nargs="+", help="answers files of the KPI intake pack's forms (.json, or a filled workbook)")
    ap.add_argument("--out", help="the folder the proposals go in (default: a folder named proposals beside the first file); "
                                  "it must be outside the release folder")
    ap.add_argument("--release", default=".", help="the release's top folder (default: this folder)")
    ap.add_argument("--ai", action="store_true",
                    help="ask the approved AI provider for suggestions on one form that is not signed yet; writes no proposal")
    ap.add_argument("--stores", help="with --ai: the local settings file that names the AI provider (default: the file "
                                     "that ONTOLOGY_LOCAL_SETTINGS names)")
    ap.add_argument("--ai-answer", help="with --ai and the by-hand provider: the file that holds the assistant's answer")
    ap.add_argument("--ai-choices", help='with --ai: a JSON file of yes or no for each suggestion, as {"T3": "yes"}, in '
                                         "place of typing them")
    ap.add_argument("--ai-draft", action="store_true",
                    help="ask the approved AI providers to draft and review a new module of new modelling, for one "
                         "new-module form that is not signed yet; writes no proposal")
    ap.add_argument("--review-answer", help="with --ai-draft and a by-hand reviewer: the file that holds the reviewer's answer")
    a = ap.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    if a.ai_draft:
        from kpi_store.ai import AIRefused, draft
        if a.ai or a.ai_choices or len(a.files) != 1 or a.out:
            print("No AI draft: --ai-draft takes one form, and no --ai, --ai-choices or --out. The form is as it was.",
                  file=sys.stderr)
            return 1
        try:
            draft.run(a.files[0], a.release, a.stores, a.ai_answer, a.review_answer)
        except (AIRefused, OSError) as err:
            print(f"No AI draft: {err}. The form is as it was.", file=sys.stderr)
            return 1
        return 0
    if a.review_answer:
        print("Not proposed: --review-answer goes with --ai-draft. No proposal was written.", file=sys.stderr)
        return 1
    if not a.ai and (a.ai_answer or a.ai_choices or a.stores):
        print("Not proposed: --stores, --ai-answer and --ai-choices go with --ai or --ai-draft. No proposal was written.",
              file=sys.stderr)
        return 1
    if a.ai:
        from kpi_store.ai import AIRefused, suggest
        if len(a.files) != 1 or a.out:
            print("No AI suggestions: --ai takes one form, and writes no proposal, so it takes no --out. The form is as "
                  "it was.", file=sys.stderr)
            return 1
        try:
            suggest.run(a.files[0], a.release, a.stores, a.ai_answer, a.ai_choices)
        except (AIRefused, OSError) as err:
            print(f"No AI suggestions: {err}. The form is as it was.", file=sys.stderr)
            return 1
        return 0
    try:
        propose(a.files, a.out, a.release)
    except (ProposeRefused, ChangeRefused, OSError) as err:
        print(f"Not proposed: {err}. No proposal was written.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
