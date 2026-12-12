"""Bind a checked specialist draft and its independent design review to the signed form."""

from datetime import date
from hashlib import sha256
from pathlib import PurePosixPath
import json
import re
from unicodedata import normalize
from urllib.parse import urlsplit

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


def clean_endpoint(value):
    if not text(value) or not value.isprintable() or any(character.isspace() or character in "?#\\" for character in value):
        return False
    try:
        endpoint = urlsplit(value)
        return (endpoint.scheme == "https" and bool(endpoint.hostname) and endpoint.username is None
                and endpoint.port != 0)
    except ValueError:
        return False


def clean_skill_path(value):
    if not text(value) or not value.isprintable() or any(character in "\\:" for character in value):
        return False
    path = PurePosixPath(value)
    return (bool(path.parts) and not path.is_absolute() and not path.parts[0].startswith("~")
            and ".." not in path.parts and path.as_posix() == value)


def check_execution(record, reviewed_on):
    """Check the recorded provider approval and fingerprints for one model step."""
    if (not isinstance(record, dict) or set(record) != EXECUTION_FIELDS
            or any(not isinstance(record[key], str) for key in EXECUTION_FIELDS - {"skills"})):
        raise ValueError("Each model needs the specialist execution evidence fields.")
    if record["provider"] not in PROVIDERS or not text(record["approved_by"]):
        raise ValueError("Name a supported provider and who approved its use for each model.")
    approval.check_signer_name(record["approved_by"], "provider")
    for key in ("assistant", "model", "model_version"):
        value = record[key]
        if value and (not text(value) or not value.isprintable()):
            raise ValueError("Use a single line of text for each model identity field.")
    if record["provider"] == "by-hand":
        if not record["assistant"] or record["endpoint"]:
            raise ValueError("By-hand model evidence needs an assistant name and an empty endpoint.")
        if record["model_version"] and not record["model"]:
            raise ValueError("A model version needs a model name.")
    elif not record["model"] or record["assistant"] or not clean_endpoint(record["endpoint"]):
        raise ValueError("A provider call needs a model name and a clean HTTPS endpoint, with assistant empty.")
    approved_on = calendar_date(record["approved_on"])
    asked_on = calendar_date(record["asked_on"])
    if approved_on is None or asked_on is None or not approved_on <= asked_on <= reviewed_on:
        raise ValueError("Record provider approval and use in YYYY-MM-DD order up to the review date.")
    if not all(DIGEST.fullmatch(record[key]) for key in ("prompt_sha256", "output_sha256")):
        raise ValueError("Each model needs SHA-256 digests of the prompt and output.")
    skills = record["skills"]
    if (not isinstance(skills, list) or not skills or any(
            not isinstance(skill, dict) or set(skill) != {"path", "sha256"} or not clean_skill_path(skill["path"])
            or not isinstance(skill["sha256"], str) or not DIGEST.fullmatch(skill["sha256"])
            for skill in skills
    ) or len({skill["path"].casefold() for skill in skills}) != len(skills)):
        raise ValueError("Each model needs distinct relative skill paths with SHA-256 digests.")


def declared_model_names(execution):
    return {" ".join(normalize("NFKC", execution[key]).casefold().split())
            for key in ("assistant", "model") if execution[key]}



def require_distinct_models(drafter, reviewer):
    """Refuse shared identities before running or accepting a model review."""
    if (drafter["name"].casefold() == reviewer["name"].casefold()
            or drafter["family"].casefold() == reviewer["family"].casefold()
            or declared_model_names(drafter["execution"]) & declared_model_names(reviewer["execution"])):
        raise ValueError("Use distinct model executions and families for drafting and review.")


def answer_digest(answers):
    """Fingerprint the form answers without the signatures collected after the design review."""
    content = json.dumps(answers, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return sha256(content).hexdigest()


def check_review(raw, report_sha256, answers, *, allow_legacy_models=False):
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
    models = [actor for actor in actors if actor["kind"] == "model"]
    if record["format"] == 1 and models and not allow_legacy_models:
        raise ValueError("New specialist proposals with a model need a format 2 draft review.")
    if record["format"] == 2:
        for actor in models:
            check_execution(actor["execution"], reviewed_on)
        if len(models) == 2:
            first, second = (actor["execution"] for actor in actors)
            require_distinct_models(drafter, reviewer)
            if first["output_sha256"] == second["output_sha256"]:
                raise ValueError("Use distinct model executions and distinct outputs for drafting and review.")
            if first["asked_on"] > second["asked_on"]:
                raise ValueError("Run the specialist review after the draft is prepared.")
    return record


def build(source, index, cat, selection, intake, *, draft, report, review, verify=False):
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
    assessment = check_review(review_bytes, report_sha, intake.answers, allow_legacy_models=verify)
    if assessment["format"] == 2:
        for key in ("drafter", "reviewer"):
            assessment[key].pop("execution", None)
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
