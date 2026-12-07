"""Check completeness, routing and signatures for a 1.0 intake request."""

import dataclasses
import difflib
import re
from dataclasses import dataclass, field

from ds_business_process.intake import request_validation, rules
from ds_business_process.intake.catalogue import ADDED_MARK, CHOICE_TYPES, FORMS, HIDDEN_MARK, MANY_TYPES, SETTINGS_LISTS

CLOSE = 0.88        # two names at least this alike are shown to a person as a possible match
TERM_CHANGES = ("T2", "T3", "T4", "T5", "T6", "T7")   # the questions of the term change that each ask for a change


@dataclass
class Report:
    lines: list = field(default_factory=list)
    blocking: list = field(default_factory=list)     # each thing that keeps the intake from being complete

    @property
    def complete(self):
        return not self.blocking

    def say(self, text=""):
        self.lines.append(text)

    def block(self, text):
        self.blocking.append(text)

    def text(self):
        return "\n".join(self.lines) + "\n"


def _norm(name):
    """A name as the check compares it: lower case, with punctuation and doubled spaces removed."""
    return " ".join(re.sub(r"[^a-z0-9&]+", " ", name.lower()).split())


def _short(text, limit=70):
    return text if len(text) <= limit else text[:limit - 3].rstrip() + "..."


def _sections(cat, lists, intake, report):
    answers = intake.answers
    for section in cat.sections:
        if section["form"] != intake.form:
            continue
        questions = cat.questions_of(section=section["id"])
        asked = [q for q in questions if rules.is_asked(cat, answers, q)]
        skipped = [q for q in questions if q not in asked]
        missing, invalid, extra, notes = [], [], [], []
        for q in asked:
            if q["required"] == "required" and not rules.is_complete(cat, answers, q):
                if "per" in q and rules.values(answers, q["id"]):
                    missing.append(f'{q["id"]} needs one answer for each answer to {q["per"]}: {_short(q["text"])}')
                elif rules.values(answers, q["id"]) and rules.detail_required(q, answers):
                    missing.append(f'{q["id"]} also needs: {q["detail"]["label"]}')
                else:
                    missing.append(f'{q["id"]} {_short(q["text"])}')
            elif rules.detail_required(q, answers) and rules.values(answers, q["id"]) and not rules.values(answers, q["id"] + ".detail"):
                missing.append(f'{q["id"]} also needs: {q["detail"]["label"]}')
            invalid += _invalid(cat, lists, answers, q)
            notes += _hidden(cat, lists, answers, q)
        rightly_skipped = []
        for q in skipped:
            key = q["id"]
            fields = [key, key + ".detail"] if q.get("detail") else [key]
            supplied = [field for field in fields if rules.values(answers, field)]
            for field in supplied:
                extra.append(f'{field} has an answer, but its rule says it is not asked ({cat.requirement(q)}). Remove the answer or correct the earlier one.')
            if not supplied:
                rightly_skipped.append(f'{key} ({cat.requirement(q)})')
        done = sum(1 for q in asked if rules.values(answers, q["id"]))
        title = f'{section["id"]}. {section["name"]}' if intake.form == "kpi-intake" else section["name"]
        report.say(title)
        report.say(f"  Answered {done} of the {len(asked)} questions that apply.")
        if missing:
            report.say("  Missing:")
            for line in missing:
                report.say("    " + line)
                report.block(f"{line.split(' ', 1)[0]} is missing")
        for line in invalid:
            report.say("  Invalid answer: " + line)
            report.block(line)
        for line in extra:
            report.say("  " + line)
            report.block(line)
        for line in notes:
            report.say("  Note: " + line)
        if rightly_skipped:
            report.say("  Rightly skipped: " + "; ".join(rightly_skipped))
        if not (missing or invalid or extra):
            report.say("  Nothing is missing.")
        report.say()


def _invalid(cat, lists, answers, question):
    """Report invalid answer counts and choices."""
    held = rules.values(answers, question["id"])
    out = []
    if question["type"] not in MANY_TYPES and len(held) > 1:
        out.append(f'{question["id"]} takes one answer and has {len(held)}.')
    detail = question["id"] + ".detail"
    if question.get("detail") and len(rules.values(answers, detail)) > 1:
        out.append(f"{detail} takes one answer.")
    if question["type"] not in CHOICE_TYPES:
        return out
    offered = {o["id"]: o for o in rules.options(cat, lists, question, hidden=True)}
    # Area mismatch has its own explanation in _derived. Check ancestry here.
    ancestry_answers = answers
    if question.get("effective_area_only"):
        ancestry_answers = {key: value for key, value in answers.items() if key != question["narrow_by"]}
    under = {o["id"] for o in rules.options(cat, lists, question, ancestry_answers, hidden=True)} if question.get("under") else None
    for value in held:
        if value not in offered:
            out.append(f'{question["id"]}: "{_short(value)}" is not in the list of {question["source"].split(":")[-1].replace("-", " ")}.')
        elif under is not None and value not in under:
            out.append(f'{question["id"]}: "{offered[value]["label"]}" is not under the process chosen in {question["under"]}.')
        elif "(deprecated)" in offered[value]["label"]:
            out.append(f'{question["id"]}: "{offered[value]["label"]}" is deprecated in the ontology. Choose the term that replaced it.')
    return out


def _hidden(cat, lists, answers, question):
    """Each answer that names an entry the organization's settings now hide, as a sentence. The answer stands."""
    if question["type"] not in CHOICE_TYPES:
        return []
    offered = {o["id"]: o for o in rules.options(cat, lists, question, hidden=True)}
    return [f'{question["id"]}: "{offered[v]["label"].removesuffix(HIDDEN_MARK)}" is hidden in this organization\'s settings. '
            "The forms no longer offer it. The answer was given before, and it stands."
            for v in rules.values(answers, question["id"]) if offered.get(v, {}).get("hidden")]


def _to_add(cat, lists, intake, report):
    """The answers that name an entry the organization's settings added. The ontology does not hold it yet, so the
    Architect adds it before the KPI is applied. It does not stop the intake from being complete."""
    lines = []
    for question in cat.questions_of(intake.form):
        module = SETTINGS_LISTS.get(question.get("source"))
        if not module or not rules.is_asked(cat, intake.answers, question):
            continue
        offered = {o["id"]: o for o in rules.options(cat, lists, question, hidden=True)}
        for value in rules.values(intake.answers, question["id"]):
            if offered.get(value, {}).get("added"):
                name = offered[value]["label"].removesuffix(ADDED_MARK)
                next_step = f"Confirm the entry in the deployment's {module} module before authoring the change."
                lines.append(f'{question["id"]} names "{name}". The organization\'s settings added it, and the ontology does not hold it yet. '
                             + next_step)
    if lines:
        report.say("To add to the ontology first")
        for line in lines:
            report.say("  For the Architect: " + line)
        report.say()


def _routing(cat, lists, intake, report):
    taken = rules.routes(cat, lists, intake.answers, intake.form)
    report.say("Routing")
    if not taken:
        report.say("  No answer routes this request elsewhere.")
    needs = set()
    for question, route, label in taken:
        outcome = cat.outcomes[route["outcome"]]
        report.say(f'  {outcome["title"]}: {question["id"]} is "{label}". {route["notice"]}')
        if outcome.get("next"):
            report.say("    " + outcome["next"])
        if outcome["blocks"]:
            report.block(f'{question["id"]} routes the request: {outcome["title"].lower()}')
        if outcome.get("consult"):
            needs.add(outcome["consult"])
    report.say()
    return needs


def _example(lists, notation, name, definition):
    """The measure that a shipped example copies, while the file is still that example: its name and its definition
    still equal the measure's label and definition. Once either one changes, the file is a new request, and None
    comes back. A file that is still the example adds nothing new, so letting it pass does no harm."""
    for measure in lists["measures"]:
        if (notation and measure.get("notation") == notation and _norm(name) == _norm(measure.get("preferred_name", measure["label"]))
                and _norm(definition) and _norm(definition) == _norm(measure.get("definition", ""))):
            return measure
    return None


def _derived(cat, lists, terms, intake, report):
    """The checks of the KPI form against the ontology. Returns what they require of the sign-off:
    (the consultations to record, whether the Domain Owner must sign)."""
    answers = intake.answers
    report.say("Checks against the ontology")
    found = False
    name = "".join(rules.values(answers, "2.1")[:1])
    definition = "".join(rules.values(answers, "2.2")[:1])
    consult, conflict = set(), False
    example = _example(lists, intake.example_of, name, definition)
    if intake.example_of and not example:
        found = True
        copied = next((m["label"] for m in lists["measures"] if m.get("notation") == intake.example_of), None)
        if copied:
            report.say(f'  Example changed: this file started from the shipped example of "{copied}", and its name (2.1) '
                       "or its definition (2.2) has changed since. It is checked as a new request, like any other form.")
        else:
            report.say(f'  "Example of" holds "{intake.example_of}", which is not a measure in the ontology, so it is '
                       "ignored. The file is checked as a new request, like any other form.")
    if name:
        wanted = _norm(name)
        for measure in lists["measures"]:
            names = [measure.get("preferred_name", measure["label"])] + measure.get("other_names", [])
            exact = wanted in {_norm(n) for n in names}
            same_text = bool(definition) and _norm(definition) == _norm(measure.get("definition", ""))
            close = max(difflib.SequenceMatcher(None, wanted, _norm(n)).ratio() for n in names)
            if exact or same_text:
                found = True
                why = "has this name" if exact else "has this definition"
                if measure is example:
                    report.say(f'  Same measure: the ontology already holds "{measure["label"]}". This file is a shipped example '
                               "of that measure, filled in as if it were new, so the match is expected.")
                else:
                    report.say(f'  Same measure: the measure "{measure["label"]}" already {why}. '
                               "Stop the form. The request becomes a change to that measure.")
                    report.block(f'the measure "{measure["label"]}" already {why}')
            elif close >= CLOSE:
                found = True
                report.say(f'  Close match: the measure "{measure["label"]}" has a name close to "{name}". '
                           "Confirm with the Data Owner that the two are different measures.")
        for term in terms:
            if wanted in {_norm(n) for n in term["names"]}:
                found = True
                consult.add("enterprise-data-governance")
                report.say(f'  Same name in another module: the {term["module"]} module holds a term named "{name}" ({term["id"]}). '
                           "Consult Enterprise Data Governance and record the outcome in the sign-off block.")
                if term.get("definition") and definition and _norm(term["definition"]) != _norm(definition):
                    conflict = True
                    report.say(f'    Its definition differs: "{_short(term["definition"], 160)}" '
                               "The Domain Owner decides between the two and signs.")
    area = "".join(rules.real_values(answers, "1.1")[:1])
    selected_step = rules.values(answers, "1.3")
    question = "1.3" if selected_step else "1.2"
    process = "".join(rules.real_values(answers, question)[:1])
    by_id = {p["id"]: p for p in lists["processes"]}
    if area and process in by_id:
        entry = by_id[process]
        strict_area = cat.by_id.get(question, {}).get("effective_area_only")
        if strict_area:
            areas = [entry["area"]] if entry["area"] else []
        else:
            areas = [entry["area"]] if entry["area"] else entry["areas"]
        names = {a["id"]: a["label"] for a in lists["business-areas"]}
        if areas and area not in areas:
            found = True
            line = (f'the process "{entry["label"]}" belongs to {" and ".join(names.get(a, a) for a in areas)}, '
                    f'and the answer to 1.1 is {names.get(area, area)}')
            report.say(f"  Area and process: {line}. Return the form to the Business analyst.")
            report.block(line)
        elif not areas:
            found = True
            report.say(f'  Area and process: the process "{entry["label"]}" carries no business area in the ontology, '
                       "so the answer to 1.1 could not be compared.")
            if strict_area:
                report.block("The selected process has no effective business area for 1.1.")
    if not found and name:
        report.say("  The name did not match a term in the selected packages.")
    report.say()
    return consult, conflict


def _term_change(lists, intake, report):
    """The checks of a term change against the measure it names: it asks for at least one change, and each change
    fits the measure as the pick lists hold it."""
    answers = intake.answers
    measure = next((m for m in lists["measures"] if m["id"] in rules.values(answers, "T1")), None)
    lines = []
    if not any(rules.values(answers, q) for q in TERM_CHANGES):
        lines.append("the form asks for no change: answer at least one of T2 to T7")
    for key in ("T2", "T3", "T4", "T5"):
        for text in rules.values(answers, key):
            problem = request_validation.text_problem(text)
            if problem:
                lines.append(f'{key}: "{_short(text)}": {problem}')
    name, definition = "".join(rules.values(answers, "T2")[:1]), "".join(rules.values(answers, "T3")[:1])
    gained, lost = rules.values(answers, "T4"), rules.values(answers, "T5")
    processes = {row["id"]: row for row in lists["processes"]}
    added_processes = set(rules.real_values(answers, "T6"))
    removed_processes = set(rules.real_values(answers, "T7"))
    if removed_processes and rules.values(answers, "T8") == ["yes"]:
        lines.append("T8: removing an informed-process link changes an existing answer. Choose No or Not sure")
    if measure:
        others = measure.get("other_names", [])
        preferred = measure.get("preferred_name", measure["label"])
        if name == preferred:
            lines.append(f'T2: "{name}" is the measure\'s name already. Leave T2 empty to keep it')
        elif name in others and name not in lost:
            lines.append(f'T2: "{name}" is an other name of the measure. List it under T5 too, so it stops being one')
        if definition and definition == measure.get("definition", ""):
            lines.append("T3 is the measure's definition already. Leave T3 empty to keep it")
        for other in gained:
            if ";" in other:
                lines.append(f'T4: "{_short(other)}" holds a semicolon, which the ontology\'s tables use between other names')
            elif other in others:
                lines.append(f'T4: "{other}" is an other name of the measure already')
            elif other == (name or preferred):   # the old name may stay as an other name after a rename
                lines.append(f'T4: "{other}" is the measure\'s name, so it cannot be an other name too')
        for other in lost:
            if other not in others:
                held = "; ".join(f'"{o}"' for o in others) or "none"
                lines.append(f'T5: "{other}" is not an other name of the measure. Its other names are: {held}')
        informed = set(measure.get("informs", []))
        for process in sorted(added_processes & processes.keys()):
            label = processes[process]["label"]
            if process == measure.get("process"):
                lines.append(f'T6: "{label}" is the measured process. It cannot also be an informed process')
            elif processes[process].get("structural_anchor"):
                lines.append(f'T6: "{label}" is a structural anchor. Choose a business process')
            elif process in informed:
                lines.append(f'T6: the measure already informs "{label}"')
        for process in sorted((removed_processes & processes.keys()) - informed):
            lines.append(f'T7: the measure does not inform "{processes[process]["label"]}"')
    for other in sorted(set(gained) & set(lost)):
        lines.append(f'T4 and T5 both name "{other}"')
    for process in sorted(added_processes & removed_processes):
        label = processes.get(process, {}).get("label", process)
        lines.append(f'T6 and T7 both name the process "{label}"')
    report.say("Checks of the change")
    for line in lines:
        report.say("  " + line + ".")
        report.block(line)
    if not lines:
        report.say("  Each change fits the measure.")
    report.say()


def _reference_item(lists, terms, intake, report):
    """Check the proposed system or table against the pick lists."""
    answers = intake.answers
    kind = "".join(rules.values(answers, "R2")[:1])
    if kind not in ("system", "table"):
        return
    name = "".join(rules.values(answers, "R1")[:1])
    others = rules.values(answers, "R4") if kind == "system" else []
    lines = []
    for key, text in [("R1", name), *(("R4", o) for o in others), ("R3", "".join(rules.values(answers, "R3")[:1]))]:
        problem = text and request_validation.text_problem(text)
        if problem:
            lines.append(f'{key}: "{_short(text)}": {problem}')
    if kind == "system" and name:
        systems = {item["id"]: item for item in lists["systems"]}
        held = {}
        for term in terms:
            if term["id"] in systems:
                for n in term["names"]:
                    held.setdefault(n.casefold(), n)
        for system in systems.values():
            for alias in system.get("names", []):
                held.setdefault(alias.casefold(), alias)
        keys = {identifier.rsplit("/", 1)[-1] for identifier in systems}
        key = request_validation.slug(name)
        if not key:
            lines.append(f'R1: "{_short(name)}" has no letter or digit to make the short key of the system from')
        elif key in keys:
            lines.append(f'R1: the ontology has a system with the short key "{key}" already. Give the system a name of its own')
        for k, n in [("R1", name), *(("R4", o) for o in others)]:
            if n.casefold() in held:
                lines.append(f'{k}: "{n}" is a name of a system the ontology holds already')
        for o in others:
            if ";" in o:
                lines.append(f'R4: "{_short(o)}" holds a semicolon, which the ontology\'s tables use between other names')
            elif o.casefold() == name.casefold():
                lines.append(f'R4: "{o}" is the name of the system, so it cannot be an other name too')
        folded = [o.casefold() for o in others]
        first = {o.casefold(): o for o in reversed(others)}     # one line per name, in its first spelling
        for o in sorted(o for key, o in first.items() if folded.count(key) > 1):
            lines.append(f'R4 names "{o}" twice')
    if kind == "table" and name:
        if not request_validation.FULL_NAME.fullmatch(name):
            lines.append(f'R1: "{_short(name)}" is not a full name of the form catalog.schema.table')
        if name.casefold() in {i["label"].casefold() for i in lists["platform-tables"]}:
            lines.append(f'R1: the ontology holds the table {name} already')
        system = "".join(rules.real_values(answers, "R8")[:1])
        key = request_validation.replica_key(name, system.rsplit("/", 1)[-1]) if system else ""
        if system and request_validation.FULL_NAME.fullmatch(name) and not key:
            lines.append(f'R1: "{_short(name)}" has no letter or digit in its table name to make the short key from')
        elif key and key in {i["id"].rsplit("/", 1)[-1] for i in lists["platform-tables"]}:
            lines.append(f'R1: the ontology has a table with the short key "{key}" already')
    report.say("Checks of the new item")
    for line in lines:
        report.say("  " + line + ".")
        report.block(line)
    if not lines:
        report.say("  The new item fits the ontology.")
    report.say()


NEW_MODELLING = "new-modelling"


def _new_module(lists, intake, report):
    """The checks of a new module against the lists, without the release: the name gives a short key that no module
    has, that starts with a letter and that is no prefix the ontology keeps for itself; text has no unsupported control characters; a
    vocabulary's terms, other names and broader terms reconcile; and each item of a reference table has a short key of
    its own and one nonempty value for each property."""
    answers = intake.answers
    pattern = "".join(rules.values(answers, "N3")[:1])
    if pattern not in (request_validation.VOCABULARY, request_validation.REFERENCE_TABLE, NEW_MODELLING):
        return
    name = "".join(rules.values(answers, "N1")[:1])
    lines = []
    texts = [("N1", name), ("N2", "".join(rules.values(answers, "N2")[:1]))] + [("N12", t) for t in rules.values(answers, "N12")]
    requested_fields = {
        request_validation.VOCABULARY: ("N4", "N5", "N6", "N7"),
        request_validation.REFERENCE_TABLE: ("N10", "N11"),
    }
    asked = requested_fields.get(pattern, ())
    texts += [(q, t) for q in asked for t in rules.values(answers, q)]
    for key, text in texts:
        problem = text and request_validation.text_problem(text)
        if problem:
            lines.append(f'{key}: "{_short(text)}": {problem}')
    module = request_validation.slug(name)
    if name and not module:
        lines.append(f'N1: "{_short(name)}" has no letter or digit to make the module\'s short key from')
    elif module in {m["id"] for m in lists["modules"]}:
        lines.append(f'N1: the ontology has a module with the short key "{module}" already. Give the module a name of its own')
    elif len(module) > request_validation.NAME_LIMIT:
        lines.append(f'N1: the short key "{module}" is longer than {request_validation.NAME_LIMIT} characters. Give the module a shorter name')
    elif module and not request_validation.MODULE_KEY.fullmatch(module):
        lines.append(f'N1: the short key "{module}" must start with a letter. Give the module a name that starts with a letter')
    elif module.replace("-", "") in request_validation.RESERVED_PREFIXES:
        lines.append(f'N1: "{module}" is a prefix the ontology keeps for itself. Give the module another name')
    if not lines and pattern == request_validation.VOCABULARY:
        problem = request_validation.vocabulary_problem(answers)
        if problem:
            lines.append(problem)
    if pattern == request_validation.REFERENCE_TABLE:
        props = len(rules.real_values(answers, "N9"))
        values = rules.positions(answers, "N11")
        keys = {}
        for i, item in enumerate(rules.positions(answers, "N10")):
            cells = [c for c in values[i].split("|")] if i < len(values) and values[i].strip() else []
            if item and len(cells) != props:
                lines.append(f'N11: "{_short(item)}" has {len(cells)} value{"s" if len(cells) != 1 else ""}, and N9 picks '
                             f'{props}. Write one value for each property, with a vertical bar (|) between them')
            elif item and any(not c.strip() for c in cells):
                lines.append(f'N11: "{_short(item)}" has an empty value. Write one value for each property')
            key = request_validation.slug(item)
            if item and not key:
                lines.append(f'N10: "{_short(item)}" has no letter or digit to make the item\'s short key from')
            elif key in keys:
                lines.append(f'N10: "{_short(item)}" has the same short key, {key}, as "{_short(keys[key])}". '
                             "Give each item a name of its own")
            elif key:
                keys[key] = item
    report.say("Checks of the new module")
    for line in lines:
        report.say("  " + line + ".")
        report.block(line)
    if not lines:
        report.say("  Give the completed request to the Architect to review the proposed model.")
    report.say()


def _sign_off(cat, intake, report, consult, conflict):
    report.say("Sign-off")
    for signer in cat.signers(intake.form):
        needed = cat.is_needed(signer, intake.form, intake.answers, conflict)
        given = intake.sign_offs.get(signer["id"], {})
        signed = bool(given.get("name", "").strip() and given.get("date", "").strip())
        meaning = cat.meaning(signer, intake.form)
        role = f'{cat.roles[signer["role"]]["short"]} ("{meaning}")'
        if signed:
            report.say(f'  {role}: signed on {given["date"].strip()}.')
        elif needed:
            report.say(f"  {role}: not signed. A signature needs a name and a date.")
            report.block(f'the {cat.roles[signer["role"]]["short"]} has not signed: "{meaning}"')
        else:
            report.say(f"  {role}: not needed. {signer['required'].split('.')[0]}.")
    for item in cat.sign_off["consulted"]:
        if intake.form != "kpi-intake" or item["id"] not in consult:
            continue
        given = intake.consulted.get(item["id"], {})
        if given.get("date", "").strip() and given.get("outcome", "").strip():
            report.say(f'  {item["who"]}: consulted on {given["date"].strip()}. Outcome: {given["outcome"].strip()}')
        else:
            report.say(f'  {item["who"]}: to consult. Record the date and the outcome.')
            report.block(f'{item["who"]} must be consulted, and the form records no date and outcome')
    report.say()


def _resolve(cat, lists, intake):
    """The intake with each answer on a list the settings can change read as its entry's id of today, by the one
    rule of rules.py, and a sentence for each answer stored under an addition the ontology has since gained. The
    file itself is not changed."""
    answers, notes = dict(intake.answers), []
    positional_parents = {question["per"] for question in cat.questions if "per" in question}
    for question in cat.questions_of(intake.form):
        if question["type"] not in CHOICE_TYPES or question.get("source") not in SETTINGS_LISTS or question["id"] not in answers:
            continue
        key = question["id"]
        held = rules.values(answers, key) if question["type"] == "choice" else rules.positions(answers, key)
        if question["type"] == "choice" and len(held) > 1:
            continue
        known = rules.resolver(cat, lists, question)
        labels = {item["id"]: item["label"] for item in lists[question["source"]]}
        read = []
        for value in held:
            if value in known and not value.startswith("@"):
                value, gained = known[value]
                if gained:
                    notes.append(f'{question["id"]}: "{labels[value]}" is now in the ontology; the answer was read as that entry.')
            if value not in read or "per" in question or question["id"] in positional_parents:
                read.append(value)
        answers[question["id"]] = rules.as_answer(question, read)
    return dataclasses.replace(intake, answers=answers), notes


def check(cat, data, intake):
    """Check a filled form against the catalogue and verified pick lists."""
    lists, terms = data["lists"], data.get("terms", [])
    report = Report()
    intake, renamed = _resolve(cat, lists, intake)
    first = "2.1" if intake.form == "kpi-intake" else cat.questions_of(intake.form)[0]["id"]
    name = intake.kpi_name or "; ".join(rules.values(intake.answers, first)[:2])
    if intake.form == "term-change":   # the name of the measure, not its IRI
        name = next((m["label"] for m in lists["measures"] if m["id"] == name), name)
    report.say(f'{FORMS[intake.form]} check: {name or "(no name yet)"}')
    report.say(f'Catalogue {cat.version}. Pick lists of {data.get("release", cat.release)}.')
    if intake.catalogue_version and intake.catalogue_version != cat.version:
        report.say(f"Note: the form was filled with catalogue {intake.catalogue_version}. This check uses {cat.version}.")
    questions = cat.questions_of(intake.form)
    keys = {q["id"] for q in questions} | {q["id"] + ".detail" for q in questions if "detail" in q}
    unexpected = {key for key in intake.answers if key not in keys and rules.values(intake.answers, key)}
    for key in sorted(set(intake.unknown_keys) | unexpected):
        report.block(f"{key} is not an answer field for this form. Use the current form and review the answer.")
    for line in renamed:
        report.say("Note: " + line)
    report.say()
    _sections(cat, lists, intake, report)
    for question in questions:
        if "per" in question:
            for index in rules.unpaired_positions(intake.answers, question):
                report.block(f'{question["id"]}: answer {index} has no matching choice in {question["per"]}.')
    if intake.form == "kpi-intake" and cat.kind_rules:
        rule = rules.kind(cat, intake.answers)
        if rule:
            report.say(f'Kind of measure: {rule["kind"]} (decided by {rule["question"]}, test {rule["test"]}).'
                       + (" " + rule["note"] if rule.get("note") else ""))
        else:
            report.say("Kind of measure: not decided yet. Answer section 4.")
        report.say()
    consult = _routing(cat, lists, intake, report)
    _to_add(cat, lists, intake, report)
    conflict = False
    if intake.form == "kpi-intake":
        more, conflict = _derived(cat, lists, terms, intake, report)
        consult |= more
        if cat.measure_answer_errors is not None:
            for error in cat.measure_answer_errors(intake.answers, lists["processes"]):
                report.block(error)
    if intake.form == "term-change":
        _term_change(lists, intake, report)
    if intake.form == "reference-item":
        _reference_item(lists, terms, intake, report)
    if intake.form == "new-module":
        _new_module(lists, intake, report)
    _sign_off(cat, intake, report, consult, conflict)
    if report.complete:
        report.say("Result: the intake is complete and signed.")
    else:
        count = len(report.blocking)
        report.say(f"Result: not complete. {count} {'thing' if count == 1 else 'things'} to settle:")
        for line in report.blocking:
            report.say("  - " + line)
    report.say("This check records the intake disposition. It makes no changes to the ontology.")
    return report
