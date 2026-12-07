"""Bind a checked specialist draft and its independent design review to the signed form."""

from datetime import date
from hashlib import sha256
import json

from ds_business_process.intake import approval, build_picklists, check_module_draft, module_proposal, rules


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
            or type(record["format"]) is not int or record["format"] != 1):
        raise ValueError("Use a format 1 specialist draft review record.")
    if record["answerSha256"] != answer_digest(answers):
        raise ValueError("The draft review records different answers from the current form.")
    if record["checkSha256"] != report_sha256:
        raise ValueError("The draft review records a different mechanical check.")
    if record["verdict"] != "PASS":
        raise ValueError("The specialist draft needs a passing independent design review.")

    def text(value):
        return isinstance(value, str) and bool(value.strip()) and value == value.strip()

    actors = [record["drafter"], record["reviewer"]]
    for actor in actors:
        if (not isinstance(actor, dict) or set(actor) != {"name", "kind", "family"}
                or not text(actor["name"]) or actor["kind"] not in ("human", "model")
                or (actor["kind"] == "human" and actor["family"] != "")
                or (actor["kind"] == "model" and not text(actor["family"]))):
            raise ValueError("Identify each drafter and reviewer and name the family for each model.")
    drafter, reviewer = actors
    if (drafter["name"].casefold() == reviewer["name"].casefold()
            or (drafter["kind"] == reviewer["kind"] == "model"
                and drafter["family"].casefold() == reviewer["family"].casefold())):
        raise ValueError("Use a distinct reviewer. If both are models, use a different model family.")
    day = record["reviewedOn"]
    try:
        valid_date = text(day) and date.fromisoformat(day).isoformat() == day
    except ValueError:
        valid_date = False
    findings = record["findings"]
    if (not valid_date or not text(record["recordedIn"]) or not isinstance(findings, list)
            or any(not isinstance(row, dict) or set(row) != {"finding", "resolution"}
                   or not all(text(value) for value in row.values()) for row in findings)):
        raise ValueError("Give the review date, its recorded location and the resolution of each finding.")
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
