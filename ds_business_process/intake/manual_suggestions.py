"""Prepare a local suggestion prompt or record an operator's choices before sign-off."""

from argparse import ArgumentParser
from contextlib import ExitStack
from hashlib import sha256
import importlib.util
import json
from pathlib import Path

from ds_business_process.intake import (
    answers, build_picklists, catalogue, check_answers, suggestion_evidence,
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


def visible_entries(items):
    return [item for item in items if not item.get("hidden") and not item["id"].startswith("@")]


def get_questions(cat, data, intake):
    questions = {}
    for item in cat.questions_of(intake.form):
        question, kind = item["id"], item["type"]
        source = item.get("source")
        value = intake.answers.get(question)
        prompt_item = {"question": question, "type": kind, "asks": item["text"]}
        if kind in TEXT_TYPES:
            prompt_item["current"] = value if isinstance(value, str) else "\n".join(value or [])
        elif kind == "list" and not source:
            prompt_item["current"] = ([value] if value else []) if isinstance(value, str) else value or []
        elif kind == "choice" and source in {"measures", "processes"} & LISTS[intake.form]:
            if value is not None and not isinstance(value, str):
                continue
            entries = visible_entries(data["lists"].get(source, []))
            current = value or ""
            if current and current not in {entry["id"] for entry in entries}:
                continue
            prompt_item["current"] = current
            prompt_item["choices"] = [{"id": entry["id"], "label": entry["label"]} for entry in entries]
        else:
            continue
        questions[question] = prompt_item
    return questions


def create_prompt(form_bytes, intake, data, selection, questions, skill_texts, authorization_bytes):
    references = {}
    for source in sorted(LISTS[intake.form]):
        if source == "terms":
            references[source] = [
                {"id": item["id"], "names": item["names"], "definition": item["definition"]}
                for item in visible_entries(data.get("terms", []))
            ]
        else:
            references[source] = [
                {key: item[key] for key in ("id", "label", "definition") if key in item}
                for item in visible_entries(data["lists"].get(source, []))
            ]
    context = {
        "form": intake.form, "formSha256": sha256(form_bytes).hexdigest(),
        "authorizationSha256": sha256(authorization_bytes).hexdigest(),
        "selection": selection, "questions": list(questions.values()), "references": references,
    }
    task = (
        "Suggest changes only to the listed intake questions. Use the supplied labels, definitions where present, and choice IDs. "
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
        if not isinstance(item, dict) or set(item) != RESPONSE_FIELDS:
            raise ValueError("Each response entry needs question, current, suggested and reason.")
        question = item["question"]
        if not isinstance(question, str) or question not in questions:
            raise ValueError("The response names a question outside the saved prompt.")
        if question not in choices:
            raise ValueError(f"Record an operator choice for {question}.")
        if question not in remaining:
            raise ValueError(f"The response repeats question {question}.")
        if not suggestion_evidence.nonblank(item["reason"]):
            raise ValueError(f"Give a reason for the suggestion on {question}.")
        remaining.remove(question)
        expected = questions[question]
        new = item["suggested"]
        if expected["type"] == "list":
            valid = isinstance(new, list) and all(suggestion_evidence.nonblank(value) for value in new)
        else:
            valid = suggestion_evidence.nonblank(new)
        if valid and expected["type"] == "choice":
            valid = new in {option["id"] for option in expected["choices"]}
        if item["current"] != expected["current"]:
            raise ValueError(f"The suggestion for {question} quotes a different current answer.")
        if not valid:
            raise ValueError(f"The suggested answer for {question} has the wrong type or is outside the choices.")
        if new == expected["current"]:
            raise ValueError(f"The suggestion for {question} leaves the answer unchanged.")
        accepted = choices[question]
        if accepted:
            updated["answers"][question] = new
        original = intake.answers.get(question, expected["current"])
        answer = updated["answers"].get(question, original)
        decisions.append({**item, "current": original, "answer": answer, "accepted": accepted})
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
    try:
        output.mkdir(mode=0o700)
    except FileExistsError:
        raise ValueError("Choose a new output directory for the reviewed form and evidence.") from None
    with ExitStack() as cleanup:
        cleanup.callback(output.rmdir)
        for name, data in (("form.json", updated), ("evidence.json", evidence_bytes)):
            path = output / name
            check_answers.write_new_file(verifier, path, data, "suggestion review output")
            cleanup.callback(path.unlink)
        cleanup.pop_all()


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
    except (OSError, ValueError, answers.AnswersError, catalogue.CatalogueError) as error:
        parser.exit(2, f"{error}\n")
    return 0
