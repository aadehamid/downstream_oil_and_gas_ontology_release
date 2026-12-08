"""Bind a checked specialist draft and its independent design review to the signed form."""

from datetime import date
from hashlib import sha256
import json
import re

from ds_business_process.intake import approval, build_picklists, check_module_draft, module_proposal, rules


EXECUTION_FIELDS = {
    "provider", "assistant", "model", "model_version", "endpoint", "approved_by", "approved_on",
    "asked_on", "skills", "prompt_sha256", "output_sha256",
}
PROVIDERS = {"anthropic", "by-hand", "databricks", "openai"}
DIGEST = re.compile(r"[0-9a-f]{64}")


def text(value):
    return isinstance(value, str) and bool(value.strip()) and value == value.strip()


def calendar_date(value):
    if not isinstance(value, str):
        return None
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return None
    return day if day.isoformat() == value else None


def check_execution(record, reviewed_on):
    """Check the recorded provider approval and fingerprints for one model step."""
    if (not isinstance(record, dict) or set(record) != EXECUTION_FIELDS
            or any(not isinstance(record[key], str) for key in EXECUTION_FIELDS - {"skills"})):
        raise ValueError("Each model needs the specialist execution evidence fields.")
    if record["provider"] not in PROVIDERS or not text(record["approved_by"]):
        raise ValueError("Name a supported provider and who approved its use for each model.")
    if record["provider"] == "by-hand":
        if not text(record["assistant"]) or record["endpoint"]:
            raise ValueError("By-hand model evidence needs an assistant name and an empty endpoint.")
    elif not text(record["model"]) or not text(record["endpoint"]):
        raise ValueError("A provider call needs a model name and endpoint.")
    approved_on = calendar_date(record["approved_on"])
    asked_on = calendar_date(record["asked_on"])
    if approved_on is None or asked_on is None or not approved_on <= asked_on <= reviewed_on:
        raise ValueError("Record provider approval and use in YYYY-MM-DD order up to the review date.")
    if not all(DIGEST.fullmatch(record[key]) for key in ("prompt_sha256", "output_sha256")):
        raise ValueError("Each model needs SHA-256 digests of the prompt and output.")
    skills = record["skills"]
    if (not isinstance(skills, list) or not skills or any(
            not isinstance(skill, dict) or set(skill) != {"path", "sha256"} or not text(skill["path"])
            or not isinstance(skill["sha256"], str) or not DIGEST.fullmatch(skill["sha256"])
            for skill in skills
    ) or len({skill["path"] for skill in skills}) != len(skills)):
        raise ValueError("Each model needs distinct skill paths with SHA-256 digests.")


def answer_digest(answers):
    """Fingerprint the form answers without the signatures collected after the design review."""
    content = json.dumps(answers, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(content).hexdigest()


def check_review(raw, report_sha256, answers):
    """Check an operator's record of a distinct, passing design review."""
    record = json.loads(raw, object_pairs_hook=approval.unique_fields)
    fields = {"format", "answerSha256", "checkSha256", "drafter", "reviewer", "reviewedOn",
              "recordedIn", "verdict", "findings"}
    if (not isinstance(record, dict) or set(record) != fields
            or type(record["format"]) is not int or record["format"] not in (1, 2)):
        raise ValueError("Use a format 1 or 2 specialist draft review record.")
    if record["answerSha256"] != answer_digest(answers):
        raise ValueError("The draft review records different answers from the current form.")
    if record["checkSha256"] != report_sha256:
        raise ValueError("The draft review records a different mechanical check.")
    if record["verdict"] != "PASS":
        raise ValueError("The specialist draft needs a passing independent design review.")

    actors = [record["drafter"], record["reviewer"]]
    for actor in actors:
        fields = {"name", "kind", "family"}
        if record["format"] == 2 and isinstance(actor, dict) and actor.get("kind") == "model":
            fields.add("execution")
        if (not isinstance(actor, dict) or set(actor) != fields
                or not text(actor["name"]) or actor["kind"] not in ("human", "model")
                or (actor["kind"] == "human" and actor["family"] != "")
                or (actor["kind"] == "model" and not text(actor["family"]))):
            raise ValueError("Identify each drafter and reviewer and name the family for each model.")
    drafter, reviewer = actors
    if (drafter["name"].casefold() == reviewer["name"].casefold()
            or (drafter["kind"] == reviewer["kind"] == "model"
                and drafter["family"].casefold() == reviewer["family"].casefold())):
        raise ValueError("Use a distinct reviewer. If both are models, use a different model family.")
    reviewed_on = calendar_date(record["reviewedOn"])
    findings = record["findings"]
    if (reviewed_on is None or not text(record["recordedIn"]) or not isinstance(findings, list)
            or any(not isinstance(row, dict) or set(row) != {"finding", "resolution"}
                   or not all(text(value) for value in row.values()) for row in findings)):
        raise ValueError("Give the review date, its recorded location and the resolution of each finding.")
    if record["format"] == 2:
        for actor in actors:
            if actor["kind"] == "model":
                check_execution(actor["execution"], reviewed_on)
    return record


def build(source, index, cat, selection, intake, *, draft, report, review):
    """Recheck the five exact files and bind the recorded design review to the form."""
    if intake.form != "new-module" or rules.values(intake.answers, "N3") != ["new-modelling"]:
        raise ValueError("A specialist draft proposal needs a new-module form with the new-modelling pattern.")
    if len(rules.values(intake.answers, "N13")) != 1:
        raise ValueError("Describe the requested modelling in N13.")
    proposal = module_proposal.common_fields(cat, selection, intake, kind="new-drafted-module")
    verifier = build_picklists.package_index()
    report_bytes = verifier.read_operator_file(report)
    recorded = json.loads(report_bytes, object_pairs_hook=approval.unique_fields)
    requires = recorded.get("requires") if isinstance(recorded, dict) else None
    if not isinstance(requires, dict):
        raise ValueError("Use the saved mechanical check report for the specialist draft.")
    report_sha = sha256(report_bytes).hexdigest()
    review_bytes = verifier.read_operator_file(review)
    assessment = check_review(review_bytes, report_sha, intake.answers)
    actual = check_module_draft.inspect_draft(source, index, draft, proposal["module"], sorted(requires),
                                              preview=bool(selection.get("preview")))
    if check_module_draft.report_bytes(actual) != report_bytes:
        raise ValueError("The specialist draft, checker or package selection differs from the saved mechanical check.")
    if (actual["packageIndexSha256"] != selection["packageIndexSha256"] or actual["commit"] != selection["commit"]):
        raise ValueError("The mechanical check identifies a different package selection from the form.")
    return {
        **proposal, "requires": actual["requires"], "draftFiles": actual["files"],
        "mechanicalCheck": actual, "mechanicalCheckSha256": report_sha,
        "designReview": assessment, "designReviewSha256": sha256(review_bytes).hexdigest(),
    }
