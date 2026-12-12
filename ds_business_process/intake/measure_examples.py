"""Build the illustrated KPI answers from the selected reference measures."""

import re
import tomllib

from ds_business_process.intake import classification, rules
from ds_business_process.intake.catalogue import MANY_TYPES
from ds_business_process.intake.answers import Intake

SPEC = "examples/examples.toml"
DATE = "2026-11-11"


def example_specs(specification, questions):
    entries = tomllib.loads(specification.decode("utf-8")).get("example")
    if not isinstance(entries, list) or not entries:
        raise ValueError("examples.toml needs at least one [[example]] entry.")
    for position, spec in enumerate(entries, 1):
        if not isinstance(spec, dict) or set(spec) != {"file", "measure", "answers", "role_reasons"}:
            raise ValueError(f"examples.toml entry {position} needs file, measure, answers and role_reasons.")
        filename = spec["file"]
        if not isinstance(filename, str) or not re.fullmatch(r"[a-z][a-z0-9-]*", filename):
            raise ValueError(f"Invalid measure example filename: {filename}")
        if not isinstance(spec["measure"], str) or not spec["measure"].strip():
            raise ValueError(f"Example {filename} needs a measure ID.")
        if not isinstance(spec["answers"], dict):
            raise ValueError(f"Example {filename} needs an answers table.")
        for key, answer in spec["answers"].items():
            base = key.removesuffix(".detail")
            question = questions.get(base)
            if question is None or (base != key and "detail" not in question):
                raise ValueError(f"Example {filename} gives an answer to unknown KPI field {key}.")
            many = base == key and question["type"] in MANY_TYPES
            valid = (isinstance(answer, list) and all(isinstance(value, str) for value in answer)
                     if many else isinstance(answer, str))
            if not valid:
                raise ValueError(f"Example {filename} has the wrong answer type for {key}.")
        if not spec["answers"].get("1.2", "").strip():
            raise ValueError(f"Example {filename} needs a process in 1.2.")
        reasons = spec["role_reasons"]
        if not isinstance(reasons, dict) or any(not isinstance(v, str) or not v.strip() for v in reasons.values()):
            raise ValueError(f"Example {filename} needs a role_reasons table of nonempty answers.")
        yield spec


def omit_hidden_choices(fields, questions, lists):
    """Remove hidden choices and their paired answers from an illustrative response."""
    for key, question in questions.items():
        if key not in fields or "per" in question:
            continue
        hidden = {row["id"] for row in lists.get(question.get("source"), ()) if row.get("hidden")}
        positions = rules.positions(fields, key)
        kept = [i for i, value in enumerate(positions) if value not in hidden]
        if len(kept) == len(positions):
            continue
        fields[key] = rules.as_answer(question, [positions[i] for i in kept])
        for dependent in questions.values():
            if dependent.get("per") == key and dependent["id"] in fields:
                paired = rules.positions(fields, dependent["id"])
                fields[dependent["id"]] = [paired[i] if i < len(paired) else "" for i in kept]
        if not kept:
            fields.pop(key + ".detail", None)
    return {key: value for key, value in fields.items() if value not in ("", [])}


def incompatible_settings(fields, questions, cat):
    for key in fields:
        source = questions.get(key, {}).get("source", "")
        if source.startswith("settings:"):
            choices = {item["id"] for item in cat.fixed_list(source)}
            choices.update(item["id"] for item in questions[key].get("option", []))
            if not set(rules.values(fields, key)) <= choices:
                yield source


def build(specification, cat, built, *, allow_inapplicable=False):
    if "kpi" not in built["versions"]:
        return {}
    measures = {row["notation"]: row for row in built["lists"]["measures"]}
    examples = {}
    questions = {q["id"]: q for q in cat.questions_of("kpi-intake")}
    for spec in example_specs(specification, questions):
        filename, notation = spec["file"], spec["measure"]
        if filename in examples:
            raise ValueError(f"Duplicate measure example filename: {filename}")
        measure = measures.get(notation)
        if not measure:
            raise ValueError(f"Measure illustration needs {notation} in the selected KPI package.")
        fields = {
            "3.7": "anyone", "3.9": "draft", "4.1": "yes", "7.1": "@no-data-yet",
            **spec["answers"],
        }
        unavailable = set(incompatible_settings(fields, questions, cat))
        if unavailable:
            if allow_inapplicable:
                continue
            raise ValueError(f"Example {filename} needs choices in {', '.join(sorted(unavailable))}.")
        main_use = fields.get("1.3") or fields["1.2"]
        if main_use not in measure["informs"]:
            raise ValueError(f"{notation} does not inform the configured example process: {main_use}")
        role_keys = [role.rsplit("/", 1)[-1] for role in measure["roles"]]
        missing = [role for role in role_keys if role not in spec["role_reasons"]]
        if missing:
            raise ValueError(f"Example {filename} needs reasons for these measure roles: {', '.join(missing)}.")
        fields.update({
            "2.1": measure["preferred_name"],
            "2.2": measure["definition"],
            classification.MEASURE_NATURE: measure["nature"],
            classification.MEASURE_ROLES: measure["roles"],
            classification.MEASURED_PROCESS: measure["process"],
            classification.ROLE_REASONS: [spec["role_reasons"][role] for role in role_keys],
        })
        other_uses = [process for process in measure["informs"] if process != main_use]
        if other_uses:
            fields["6.2"] = other_uses
        examples[filename] = Intake(
            catalogue_version=cat.version, kpi_name=measure["preferred_name"], example_of=notation,
            request={"number": f"EXAMPLE-{notation}", "date": DATE, "requester_role": "", "invited": ""},
            answers=omit_hidden_choices(fields, questions, built["lists"]),
            sign_offs={signer: {"name": f"Example {signer.replace('-', ' ')}", "date": DATE}
                       for signer in ("data-owner", "domain-confirmation", "architect")},
            comment="The selected measure supplies the definition and classification. The deployment and signatures are fictional.",
        )
    return examples
