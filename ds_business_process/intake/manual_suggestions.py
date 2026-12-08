"""Prepare a local suggestion prompt or record an operator's choices before sign-off."""

from argparse import ArgumentParser
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ds_business_process.intake import (
    answers, build_picklists, check_answers, suggestion_evidence,
)


PROJECT = check_answers.HERE.parent
SKILLS = ("skills/ontology/SKILL.md", "skills/clear-writing/SKILL.md")
TEXT_TYPES = {"text", "long_text"}
LISTS = {
    "kpi-intake": {"measures", "processes"},
    "term-change": {"measures", "processes"},
    "reference-item": {"systems"},
    "domain-activation": {"measures", "processes"},
    "process-map-request": {"processes", "roles"},
    "new-module": {"terms"},
}
AUTH_FIELDS = {"assistant", "approved_by", "approved_on", "asked_on"}
RESPONSE_FIELDS = {"question", "current", "suggested", "reason"}


def json_bytes(value):
    return (json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True) + "\n").encode("utf-8")


def instructions(source, verifier, *, preview):
    """Read the two staged skills after verifying their receipt and bytes."""
    builder = PROJECT / "batches/B71-skill-bundle/stage_skills.py"
    spec = importlib.util.spec_from_file_location("intake_skill_receipt", builder)
    skills = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(skills)
    receipt_bytes = verifier.read_regular(PROJECT / "migration/skills-source.json")
    skills.verify_receipt(source, receipt_bytes, allow_preview=preview)
    receipt = {record["path"]: record["sha256"] for record in json.loads(receipt_bytes)["files"]}
    texts, fingerprints = [], []
    for path in SKILLS:
        raw = verifier.read_package_file(source, path)
        digest = sha256(raw).hexdigest()
        if receipt.get(path) != digest:
            raise ValueError("A selected instruction file differs from its verified skill receipt.")
        texts.append(raw.decode("utf-8"))
        fingerprints.append({"path": path, "sha256": digest})
    return texts, fingerprints


def get_questions(cat, data, intake):
    questions = {}
    for item in cat.questions_of(intake.form):
        question, kind = item["id"], item["type"]
        source = item.get("source")
        value = intake.answers.get(question)
        prompt_item = {"question": question, "type": kind, "asks": item["text"]}
        if kind in TEXT_TYPES:
            prompt_item["current"] = value if isinstance(value, str) else "\n".join(value or [])
        elif kind == "list":
            prompt_item["current"] = ([value] if value else []) if isinstance(value, str) else value or []
        elif kind == "choice" and source in {"measures", "processes"} & LISTS[intake.form]:
            prompt_item["current"] = value if isinstance(value, str) else ""
            prompt_item["choices"] = [
                {"id": entry["id"], "label": entry["label"]} for entry in data["lists"].get(source, [])
                if not entry.get("hidden") and not entry["id"].startswith("@")
            ]
        else:
            continue
        questions[question] = prompt_item
    return questions


def create_prompt(form_bytes, intake, data, selection, questions, skill_texts, authorization_bytes):
    references = {
        source: [{"id": item["id"], "label": item["label"]} for item in items if not item.get("hidden")]
        for source, items in data["lists"].items() if source in LISTS[intake.form]
    }
    context = {
        "form": intake.form, "formSha256": sha256(form_bytes).hexdigest(),
        "authorizationSha256": sha256(authorization_bytes).hexdigest(),
        "selection": selection, "questions": list(questions.values()), "references": references,
    }
    task = (
        "Suggest changes only to the listed intake questions. Use the supplied definitions and choice IDs. "
        "Add no unsupported facts. Return one JSON object with a suggestions array. "
        "Each suggestion must contain question, current, suggested and reason. "
        "Repeat current exactly. Return a string for text or choice and a list of strings for list. "
        "Give a complete proposed answer and a reason. Omit questions that need no change.\n\n"
    )
    return "\n\n".join(skill_texts).encode("utf-8") + b"\n\n" + task.encode("utf-8") + json_bytes(context)


def reviewed_answers(intake, questions, response_bytes, choice_bytes):
    response = suggestion_evidence.read_json(response_bytes, "The suggestion response")
    choices = suggestion_evidence.read_json(choice_bytes, "The operator choices")
    if (not isinstance(response, dict) or set(response) != {"suggestions"}
            or not isinstance(response["suggestions"], list)):
        raise ValueError("The response needs exactly a suggestions list.")
    if not isinstance(choices, dict) or any(type(value) is not bool for value in choices.values()):
        raise ValueError("Record the operator's choices as true or false by question ID.")
    updated = intake.as_dict()
    decisions = []
    remaining = set(choices)
    for item in response["suggestions"]:
        if (not isinstance(item, dict) or set(item) != RESPONSE_FIELDS
                or not isinstance(item["question"], str) or item["question"] not in questions
                or item["question"] not in remaining
                or not suggestion_evidence.nonblank(item["reason"])):
            raise ValueError("Each suggestion needs a distinct eligible question, reason and operator choice.")
        question = item["question"]
        remaining.remove(question)
        expected = questions[question]
        new = item["suggested"]
        if expected["type"] == "list":
            valid = isinstance(new, list) and all(suggestion_evidence.nonblank(value) for value in new)
        else:
            valid = suggestion_evidence.nonblank(new)
        if valid and expected["type"] == "choice":
            valid = new in {option["id"] for option in expected["choices"]}
        if item["current"] != expected["current"] or not valid or new == expected["current"]:
            raise ValueError("A suggestion must match the current answer and offer a valid changed answer.")
        accepted = choices[question]
        if accepted:
            updated["answers"][question] = new
        decisions.append({**item, "answer": new if accepted else expected["current"], "accepted": accepted})
    if remaining:
        raise ValueError("Record choices for exactly the suggestions returned.")
    return answers.dumps(answers.from_dict(updated)).encode("utf-8"), decisions


def run(args):
    verifier = build_picklists.package_index()
    form_bytes = verifier.read_operator_file(args.form)
    intake = suggestion_evidence.read_form(form_bytes)
    if any(entry.get("name", "").strip() or entry.get("date", "").strip() for entry in intake.sign_offs.values()):
        raise ValueError("Use an unsigned form. Review suggestions before collecting signatures.")
    authorization_bytes = verifier.read_operator_file(args.authorization)
    authorization = suggestion_evidence.read_json(authorization_bytes, "The manual provider authorization")
    if not isinstance(authorization, dict) or set(authorization) != AUTH_FIELDS:
        raise ValueError("Supply the assistant, provider approver, approval date and suggestion date.")
    cat, data, digests = check_answers.verified_pack(
        args.source, args.index, args.pack, preview=args.preview, settings=args.settings, deployment=args.deployment,
    )
    if intake.catalogue_version != cat.version:
        raise ValueError("The intake form uses a different catalogue version.")
    selection = check_answers.selected_inputs(data, digests)
    texts, fingerprints = instructions(verifier.operator_directory(args.source), verifier, preview=args.preview)
    questions = get_questions(cat, data, intake)
    prompt = create_prompt(form_bytes, intake, data, selection, questions, texts, authorization_bytes)
    evidence = {"format": 1, "form": intake.form, "provider": "by-hand", **authorization,
                "model": "", "model_version": "", "endpoint": "", "skills": fingerprints,
                "prompt_sha256": sha256(prompt).hexdigest(), "output_sha256": sha256(b"").hexdigest(),
                "suggestions": []}
    suggestion_evidence.audit(form_bytes, json_bytes(evidence), cat)

    protected = [path for path in (args.form, args.authorization, args.index, args.settings, args.deployment,
                                   args.prompt, args.response, args.choices) if path is not None]
    for root in (args.source, args.pack, PROJECT.parent):
        verifier.protect_output_paths([args.out], protected, root)
    if args.action == "prepare":
        check_answers.write_new_file(verifier, args.out, prompt, "private suggestion prompt")
        return
    if verifier.read_operator_file(args.prompt) != prompt:
        raise ValueError("The saved prompt differs from the current form, authorization or package.")
    response = verifier.read_operator_file(args.response)
    updated, decisions = reviewed_answers(intake, questions, response, verifier.read_operator_file(args.choices))
    evidence.update(output_sha256=sha256(response).hexdigest(), suggestions=decisions)
    evidence_bytes = json_bytes(evidence)
    suggestion_evidence.audit(updated, evidence_bytes, cat)
    output = verifier.operator_directory(args.out.parent) / args.out.name
    with TemporaryDirectory(prefix="suggestion-review-", dir=output.parent) as workspace:
        stage = Path(workspace) / "review"
        stage.mkdir(mode=0o700)
        check_answers.write_new_file(verifier, stage / "form.json", updated, "reviewed form")
        check_answers.write_new_file(verifier, stage / "evidence.json", evidence_bytes, "suggestion evidence")
        if output.exists() or output.is_symlink():
            raise ValueError("Choose a new output directory for the reviewed form and evidence.")
        stage.rename(output)


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("action", choices=("prepare", "record"))
    for name in ("form", "authorization", "source", "index", "pack", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    for name in ("prompt", "response", "choices", "settings", "deployment"):
        parser.add_argument(f"--{name}", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)
    review_inputs = (args.prompt, args.response, args.choices)
    if ((args.action == "prepare" and any(review_inputs))
            or (args.action == "record" and not all(review_inputs))):
        parser.error("Supply --prompt, --response and --choices together for record only.")
    try:
        run(args)
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    return 0
