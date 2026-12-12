"""Check a private suggestion record against the current answers in an intake form."""

from argparse import ArgumentParser
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import re

from ds_business_process.intake import answers, approval, build_picklists, catalogue


FIELDS = {
    "format", "form", "provider", "assistant", "model", "model_version", "endpoint", "approved_by",
    "approved_on", "asked_on", "skills", "prompt_sha256", "output_sha256", "suggestions",
}
SUGGESTION_FIELDS = {"question", "current", "suggested", "reason", "answer", "accepted"}
PROVIDERS = {"databricks", "anthropic", "openai", "by-hand"}
DIGEST = re.compile(r"[0-9a-f]{64}")


def nonblank(value):
    return isinstance(value, str) and bool(value.strip())


def answer_value(value):
    return isinstance(value, str) or isinstance(value, list) and all(isinstance(item, str) for item in value)


def read_json(raw, label):
    try:
        return json.loads(raw, object_pairs_hook=approval.unique_fields)
    except (ValueError, RecursionError):
        raise ValueError(f"{label} needs valid JSON with unique fields.") from None


def read_form(form_bytes):
    try:
        return answers.from_dict(read_json(form_bytes, "The intake form"))
    except answers.AnswersError:
        raise ValueError("Use the intake form JSON format.") from None


def audit(form_bytes, evidence_bytes, cat, *, expected_intake=None):
    """Validate format 1 evidence and return a summary without answer text."""
    intake = read_form(form_bytes)
    if intake.catalogue_version != cat.version:
        raise ValueError("The intake form uses a different catalogue version.")
    if expected_intake is not None and intake != expected_intake:
        raise ValueError("The intake form changed during suggestion evidence review.")
    record = read_json(evidence_bytes, "The suggestion evidence")
    if not isinstance(record, dict) or set(record) != FIELDS or type(record["format"]) is not int or record["format"] != 1:
        raise ValueError("The suggestion evidence needs exactly the format 1 fields.")
    if record["form"] != intake.form:
        raise ValueError("The suggestion evidence identifies a different intake form.")
    if any(not isinstance(record[key], str) for key in FIELDS - {"format", "skills", "suggestions"}):
        raise ValueError("The suggestion evidence metadata needs text values.")
    if record["provider"] not in PROVIDERS:
        raise ValueError("Use a format 1 provider: anthropic, by-hand, databricks or openai.")
    if not nonblank(record["approved_by"]):
        raise ValueError("Record who approved the provider.")
    if record["provider"] == "by-hand":
        if not nonblank(record["assistant"]) or record["endpoint"]:
            raise ValueError("By-hand suggestion evidence needs an assistant name and an empty endpoint.")
    elif not nonblank(record["model"]) or not nonblank(record["endpoint"]):
        raise ValueError("A provider call needs its model and endpoint.")

    try:
        approved_on, asked_on = (date.fromisoformat(record[key]) for key in ("approved_on", "asked_on"))
    except ValueError:
        raise ValueError("Provider approval and call dates must use YYYY-MM-DD.") from None
    if approved_on.isoformat() != record["approved_on"] or asked_on.isoformat() != record["asked_on"]:
        raise ValueError("Provider approval and call dates must use YYYY-MM-DD.")
    if approved_on > asked_on:
        raise ValueError("The provider approval must precede or coincide with the suggestion date.")
    if not all(DIGEST.fullmatch(record[key]) for key in ("prompt_sha256", "output_sha256")):
        raise ValueError("Record SHA-256 digests for the prompt and the output.")

    skills = record["skills"]
    if not isinstance(skills, list) or not skills or any(
        not isinstance(skill, dict) or set(skill) != {"path", "sha256"} or not nonblank(skill["path"])
        or not isinstance(skill["sha256"], str) or not DIGEST.fullmatch(skill["sha256"]) for skill in skills
    ):
        raise ValueError("Record each skill path and its SHA-256 digest.")
    if len({skill["path"] for skill in skills}) != len(skills):
        raise ValueError("The suggestion evidence repeats a skill path.")

    suggestions = record["suggestions"]
    if not isinstance(suggestions, list):
        raise ValueError("The suggestion evidence needs a list of suggestions.")
    allowed = {question["id"] for question in cat.questions_of(intake.form)}
    seen = set()
    results = []
    for item in suggestions:
        if (not isinstance(item, dict) or set(item) != SUGGESTION_FIELDS
                or not nonblank(item["question"]) or not nonblank(item["reason"])
                or not all(answer_value(item[key]) for key in ("current", "suggested", "answer"))
                or type(item["accepted"]) is not bool):
            raise ValueError("Each suggestion needs a question, answer values, a reason and a Boolean choice.")
        question = item["question"]
        if question not in allowed or question in seen:
            raise ValueError("Each suggestion must name a distinct question on this form.")
        seen.add(question)
        permitted = [item["suggested"]]
        if not item["accepted"]:
            # The predecessor saved the proposed answer even when the reviewer declined it.
            permitted.append(item["current"])
        if item["answer"] not in permitted:
            raise ValueError("The suggestion choice does not support the recorded answer.")
        default = [] if isinstance(item["answer"], list) else ""
        kept = intake.answers.get(question, default) == item["answer"]
        results.append({"question": question, "accepted": item["accepted"], "kept": kept})

    return {
        "format": 1, "form": intake.form, "formSha256": sha256(form_bytes).hexdigest(),
        "evidenceSha256": sha256(evidence_bytes).hexdigest(), "suggestions": results,
    }


def require_summary(summary, intake, cat):
    """Check the summary carried by an already signed prerequisite plan."""
    fields = {"format", "form", "formSha256", "evidenceSha256", "suggestions"}
    if (not isinstance(summary, dict) or set(summary) != fields or type(summary["format"]) is not int
            or summary["format"] != 1 or summary["form"] != intake.form
            or not all(isinstance(summary[key], str) and DIGEST.fullmatch(summary[key])
                       for key in ("formSha256", "evidenceSha256"))
            or not isinstance(summary["suggestions"], list)):
        raise ValueError("The signed plan has an invalid suggestion evidence summary.")
    remaining = {question["id"] for question in cat.questions_of(intake.form)}
    for item in summary["suggestions"]:
        if (not isinstance(item, dict) or set(item) != {"question", "accepted", "kept"}
                or not isinstance(item["question"], str) or item["question"] not in remaining
                or type(item["accepted"]) is not bool or type(item["kept"]) is not bool):
            raise ValueError("The signed plan has an invalid suggestion evidence summary.")
        remaining.remove(item["question"])


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("form", type=Path, help="Filled intake form as JSON.")
    parser.add_argument("evidence", type=Path, help="Private format 1 suggestion record.")
    args = parser.parse_args(argv)
    try:
        verifier = build_picklists.package_index()
        result = audit(verifier.read_operator_file(args.form), verifier.read_operator_file(args.evidence),
                       catalogue.load(Path(__file__).resolve().parent))
    except (OSError, ValueError, answers.AnswersError, catalogue.CatalogueError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0
