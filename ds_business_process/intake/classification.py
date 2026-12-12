"""Apply the release's measure classification to the shared intake form."""

from copy import deepcopy

from ds_business_process.intake import catalogue, rules

VERSION = "dsbp-1.0"
MEASURE_NATURE = "4.10"
MEASURE_ROLES = "4.11"
MEASURED_PROCESS = "4.12"
MARKET = "https://w3id.org/ds-bp/ontology/measure-nature/market"
TYPICAL_KPI = "https://w3id.org/ds-bp/ontology/measure-role/typical-kpi"
ROLE_REASONS = "4.13"
DIRECTION = "4.14"
DIRECTION_FACT = "F30"
NATURE_REASON = "4.8"


def apply(base):
    cat = deepcopy(base)
    cat.version = VERSION
    cat.release = "Downstream Oil and Gas Business Process Ontology 1.0"
    cat.ontology_lists += ("measure-natures", "measure-roles")
    cat.kind_rules = []
    cat.measure_answer_errors = answer_errors
    cat.choices["measure-directions"] = [
        {"id": "https://w3id.org/ds-bp/ontology/direction/" + name, "label": label}
        for name, label in (
            ("higher-is-better", "Higher is better"),
            ("lower-is-better", "Lower is better"),
            ("within-range", "Within range"),
        )
    ]
    cat.outcomes["needs-specialist"]["next"] = "Record the disposition in the intake before closing the request."
    cat.section("4").update(
        name="Measure classification",
        technical_name="measure nature, roles and measured process",
        about="Choose what kind of number it is, how people use it and which process it evaluates.",
        who="The Data Owner confirms the nature and roles. The process owner confirms the measured process.",
        done_when="We have one nature, at least one role, one measured process and a reason for the classification.",
        typical="5",
    )
    choices = [
        {
            "id": MEASURE_NATURE,
            "text": "What kind of number is it?",
            "asked_of": ["data-owner"],
            "type": "choice",
            "source": "measure-natures",
            "why": "The nature describes the number itself.",
            "feeds": "`dsbp:measureNature`.",
            "fact": ["F5"],
        },
        {
            "id": MEASURE_ROLES,
            "text": "What is the measure used for?",
            "asked_of": ["data-owner"],
            "type": "multi_choice",
            "source": "measure-roles",
            "why": "A measure can serve more than one purpose. Select every role supported by evidence.",
            "feeds": "`dsbp:measureRole`, one link for each selected role.",
            "fact": ["F6"],
        },
        {
            "id": MEASURED_PROCESS,
            "text": "Which process does the measure count or evaluate?",
            "asked_of": ["global-process-owner"],
            "type": "choice",
            "source": "processes",
            "operational_process": True,
            "option": [{"id": "@not-in-list", "label": "Process not in the ontology"}],
            "route": [{"when": "@not-in-list", "outcome": "process-map-request",
                       "notice": "Fill in the process map request for the missing measured process."}],
            "why": "Choose the work the number evaluates. It may be outside the area that uses the measure.",
            "feeds": "`dsbp:isMeasureOf`. Use the narrowest process the evidence supports.",
            "fact": ["F8"],
        },
    ]
    for question in choices:
        question.update(section="4", required="required", ask_when=[{"question": "4.1", "is": "yes"}])
    choices.extend([
        {
            "id": ROLE_REASONS,
            "section": "4",
            "text": "What evidence supports each use you selected?",
            "asked_of": ["data-owner"],
            "type": "list",
            "per": MEASURE_ROLES,
            "required": "required",
            "ask_when": [{"question": MEASURE_ROLES, "answered": True}],
            "why": "Give a separate reason for each selected role.",
            "feeds": "One classification record and reason for each role.",
            "fact": ["F7"],
        },
        {
            "id": DIRECTION,
            "section": "4",
            "text": "Which direction indicates better performance?",
            "asked_of": ["data-owner"],
            "type": "choice",
            "source": "choices:measure-directions",
            "required": "required",
            "ask_when": [{"question": MEASURE_ROLES, "is": TYPICAL_KPI}],
            "why": "A typical KPI states its direction of better.",
            "feeds": "`dsbp:directionOfBetter`.",
            "fact": [DIRECTION_FACT],
        },
    ])
    old = cat.by_id
    old["4.1"].update(
        text="Does the request define a measure?",
        why="The measure intake collects definitions. A request for a report or a tool goes to the Architect.",
        feeds="Determines whether this intake can proceed.",
        fact=[],
        route=[{"when": "no", "outcome": "needs-specialist",
                "notice": "Ask the Architect to review this request for a report, tool or other item."}],
    )
    old[NATURE_REASON].update(
        text="What evidence supports the nature you chose?",
        asked_of=["data-owner"],
        asked_of_text="Data Owner",
        why="Give the reason for the selected nature.",
        feeds="Evidence for `dsbp:hasClassification` and its `dsbp:classificationReason`.",
        ask_when=[{"question": "4.1", "is": "yes"}],
    )
    old["6.7"].update(
        ask_when=[{"question": MEASURE_NATURE, "is": MARKET}],
        ask_when_text="Asked for a measure with Market nature.",
    )
    old["2.5"]["feeds"] = "The objective stays with the intake record."
    old["1.1"]["text"] = "Which business area uses the measure in this request?"
    old["1.1"]["why"] = "The area narrows the processes that use the measure."
    old["1.2"]["text"] = "Which process in that area uses the measure?"
    old["1.2"]["why"] = "Name the use described in the request."
    old["1.3"].update(narrow_by="1.1", effective_area_only=True)
    old["1.2"]["feeds"] = "Identifies the context. If no step is supplied, use `dsbp:informsProcess` for a distinct process that uses the measure."
    for key in ("1.3", "6.2"):
        old[key]["feeds"] = "`dsbp:informsProcess` when this process uses the measure and differs from the measured process."
    for key in ("1.2", "1.3", "6.2"):
        old[key]["operational_process"] = True
    for key in ("T6", "D8"):
        old[key]["operational_process"] = True

    questions = []
    for question in cat.questions:
        if question["id"] in {"4.2", "4.3", "4.4", "4.5", "4.6", "4.7"}:
            continue
        questions.append(question)
        if question["id"] == "4.1":
            questions.extend(choices)
    cat.questions = questions

    facts = {fact["id"]: fact for fact in cat.facts}
    for key, name, property_name, supplied_by in (
        ("F5", "Measure nature", "`dsbp:measureNature`, exactly one", [MEASURE_NATURE]),
        ("F6", "Measure roles", "`dsbp:measureRole`, one or more", [MEASURE_ROLES]),
        ("F7", "Reasons for the classification",
         "`dsbp:hasClassification`, `dsbp:classificationValue` and `dsbp:classificationReason`",
         [NATURE_REASON, ROLE_REASONS]),
        ("F8", "Measured process", "`dsbp:isMeasureOf`, exactly one", [MEASURED_PROCESS]),
    ):
        facts[key].pop("note", None)
        facts[key].update(name=name, property=property_name, supplied_by=supplied_by)
    facts["F10"].update(property="`skos:notation`", note="Assign the next approved DSBP-M identifier.")
    facts["F11"]["supplied_by"] = ["3.5"]
    facts["F12"]["property"] = "`dsbp:informsProcess`, any number"
    cat.facts.append({
        "id": DIRECTION_FACT, "name": "Direction of better", "property": "`dsbp:directionOfBetter`, at most one",
        "module": "kpi", "status": "required for a typical KPI", "supplied_by": [DIRECTION],
    })
    cat.gaps = [gap for gap in cat.gaps if gap["fact"] != "The direction of a good value"]
    cat.gaps.append({"question": "4.1", "fact": "Whether the request defines a measure",
                     "note": "The intake keeps this routing answer."})
    for gap in cat.gaps:
        if gap["question"] in {"2.5", "3.12", "6.8"}:
            gap["note"] = "The answer stays with the intake record."
    for block in cat.explainer["block"]:
        if "ol" in block:
            block["ol"][3] = "What kind of number it is, what it is used for and which process it evaluates."
    return catalogue.validate(cat)



def answer_errors(answers, _processes):
    """Check release-specific constraints on a submitted measure definition."""
    if rules.real_values(answers, "4.1") != ["yes"]:
        return []
    errors = []
    roles = rules.real_values(answers, MEASURE_ROLES)
    if TYPICAL_KPI in roles and MARKET in rules.real_values(answers, MEASURE_NATURE):
        errors.append("A market measure cannot have the typical KPI role.")
    if rules.real_values(answers, MEASURE_NATURE) and not any(
            len(reason) >= 10 for reason in rules.positions(answers, NATURE_REASON)):
        errors.append("Give a nature reason of at least 10 characters.")
    reasons = rules.positions(answers, ROLE_REASONS)
    for index, role in enumerate(rules.positions(answers, MEASURE_ROLES)):
        if role and not role.startswith("@") and (index >= len(reasons) or len(reasons[index]) < 10):
            errors.append(f"Give a reason of at least 10 characters for role {index + 1}.")
    measured = set(rules.real_values(answers, MEASURED_PROCESS))
    context_field = "1.3" if rules.values(answers, "1.3") else "1.2"
    step_or_process = rules.real_values(answers, context_field)
    context = set(step_or_process + rules.real_values(answers, "6.2"))
    if measured & context:
        errors.append("The measured process cannot also be an explicit process the measure informs.")
    return errors
