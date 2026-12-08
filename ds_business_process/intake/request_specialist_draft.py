"""Prepare or request a specialist draft or its independent model review."""

from argparse import ArgumentParser
from datetime import date
from hashlib import sha256
import json
from pathlib import Path

from rdflib import RDF, RDFS, SKOS
from rdflib.namespace import DCTERMS

from ds_business_process.intake import (
    approval, build_picklists, check_answers, check_module_draft, draft_proposal,
    module_registration, providers, request_validation, rules, suggestion_evidence,
)
from ds_business_process.intake.manual_suggestions import PROJECT, instructions, json_bytes, private_outputs

AUTH_FIELDS = {"name", "family", "provider", "model", "endpoint", "approved_by", "approved_on", "asked_on",
               "key_env", "profile"}


def spec(raw, selection, requires):
    intake = suggestion_evidence.read_form(raw)
    if (intake.form != "new-module" or intake.example_of
            or rules.values(intake.answers, "N3") != ["new-modelling"]):
        raise ValueError("Use a new-modelling request from a new-module form.")
    if any(item.get("name") or item.get("date") for item in intake.sign_offs.values()):
        raise ValueError("Request the specialist draft before collecting signatures.")
    answers = intake.answers
    titles = rules.values(answers, "N1")
    if (len(titles) != 1 or len(rules.values(answers, "N2")) != 1
            or len(rules.values(answers, "N13")) != 1 or not rules.values(answers, "N12")):
        raise ValueError("Give one title, description and modelling request and at least one source.")
    key = request_validation.slug(titles[0])
    if (not request_validation.MODULE_KEY.fullmatch(key) or len(key) > request_validation.NAME_LIMIT
            or key.replace("-", "") in request_validation.RESERVED_PREFIXES):
        raise ValueError("Use a title that gives a valid, available module key.")
    modules = set(selection["packageRecords"])
    if key in modules or set(requires) - modules or len(set(requires)) != len(requires):
        raise ValueError("Choose a new module and distinct dependencies from the selected packages.")
    return key, answers


def dependency_context(source, verifier, selection, module, requires):
    inputs = {row["module"]: row for row in selection["inputs"]}
    dependencies = {}
    for name, item in selection["packageRecords"].items():
        entry = item["manifest"]
        raw = verifier.read_package_file(source, entry["path"])
        if sha256(raw).hexdigest() != entry["sha256"]:
            raise ValueError(f"The selected manifest changed for {name}.")
        dependencies[name] = set(json.loads(raw)["depends_on"])
    dependencies[module] = set(requires)
    context = {}
    for name in sorted(module_registration.dependency_closure(module, dependencies)):
        graph = build_picklists.read_graph(source, inputs[name])
        items = set()
        for kind in check_module_draft.KINDS | {DCTERMS.BibliographicResource}:
            for node in graph.subjects(RDF.type, kind):
                labels = {str(value) for key in (SKOS.prefLabel, RDFS.label, DCTERMS.title)
                          for value in graph.objects(node, key) if getattr(value, "language", None) in (None, "en")}
                items.add((str(node), str(kind), tuple(sorted(labels))))
        context[name] = {"version": inputs[name]["version"], "vocabulary": sorted(items)}
    return context


def execution_record(raw, skills, prompt):
    authorization = suggestion_evidence.read_json(raw, "The specialist provider authorization")
    if (not isinstance(authorization, dict) or set(authorization) != AUTH_FIELDS
            or any(not isinstance(value, str) for value in authorization.values())
            or authorization["provider"] not in providers.PROVIDERS
            or not all(draft_proposal.text(authorization[key]) for key in ("name", "family"))):
        raise ValueError("Supply the approved provider and specialist model identity.")
    execution = {key: authorization[key] for key in ("provider", "model", "endpoint", "approved_by", "approved_on", "asked_on")}
    execution.update(assistant="", model_version="", skills=skills, prompt_sha256=sha256(prompt).hexdigest(),
                     output_sha256=sha256(b"").hexdigest())
    draft_proposal.check_execution(execution, date.today())
    actor = {"name": authorization["name"], "kind": "model", "family": authorization["family"], "execution": execution}
    return authorization, actor


def draft_files(raw):
    result = suggestion_evidence.read_json(raw, "The specialist draft response")
    if not isinstance(result, dict) or set(result) != set(check_module_draft.FILES):
        raise ValueError("The response must contain exactly the five draft files.")
    files = {}
    for name in check_module_draft.FILES:
        content = result[name]
        if name.endswith(".ttl"):
            if not isinstance(content, str) or not content.strip():
                raise ValueError(f"Supply Turtle text for {name}.")
            files[name] = content.encode("utf-8")
        else:
            files[name] = json_bytes(content)
    return files



def checked_review_inputs(args, verifier, source, context):
    folder = verifier.operator_directory(args.review_draft)
    read = {name: verifier.read_regular(folder / name) for name in (
        "drafter.json", "response.json", "mechanical-check.json", *check_module_draft.FILES)}
    drafter = suggestion_evidence.read_json(read["drafter.json"], "The specialist drafter record")
    if (not isinstance(drafter, dict) or set(drafter) != {"name", "kind", "family", "execution"}
            or drafter["kind"] != "model" or not draft_proposal.text(drafter["name"])
            or not draft_proposal.text(drafter["family"])):
        raise ValueError("Use the model drafter record from the checked request.")
    execution = drafter["execution"]
    draft_proposal.check_execution(execution, date.today())
    prepared = verifier.read_operator_file(args.drafter_prompt)
    if (sha256(prepared).hexdigest() != execution["prompt_sha256"]
            or sha256(read["response.json"]).hexdigest() != execution["output_sha256"]):
        raise ValueError("The saved drafting prompt or response differs from its execution record.")
    drafted = suggestion_evidence.read_json(prepared.rpartition(b"\n\n")[2], "The drafting prompt context")
    if not isinstance(drafted, dict) or any(drafted.get(key) != context[key]
                                          for key in ("module", "answers", "packageIndexSha256", "requires")):
        raise ValueError("The approved drafting prompt identifies a different form or package selection.")
    files = draft_files(read["response.json"])
    if any(read[name] != content for name, content in files.items()):
        raise ValueError("The submitted draft differs from the saved provider response.")
    checked = check_module_draft.inspect_draft(source, args.index, folder, context["module"],
                                               context["requires"], preview=args.preview)
    report_bytes = read["mechanical-check.json"]
    if (check_module_draft.report_bytes(checked) != report_bytes
            or checked["packageIndexSha256"] != context["packageIndexSha256"]):
        raise ValueError("The draft or package no longer matches the saved mechanical check.")
    context.update(drafter=drafter, report=checked, checkSha256=sha256(report_bytes).hexdigest(),
                   draft={name: content.decode("utf-8") for name, content in files.items()})


def response_review(raw, context, reviewer):
    assessment = suggestion_evidence.read_json(raw, "The independent specialist response")
    if (not isinstance(assessment, dict) or set(assessment) != {"verdict", "findings"}
            or assessment["verdict"] not in ("PASS", "HOLD") or not isinstance(assessment["findings"], list)
            or any(not isinstance(row, dict) or set(row) != {"finding", "resolution"}
                   or not all(draft_proposal.text(value) for value in row.values()) for row in assessment["findings"])):
        raise ValueError("Use PASS or HOLD and give the finding and resolution for each issue.")
    record = {"format": 2, "answerSha256": draft_proposal.answer_digest(context["answers"]),
              "checkSha256": context["checkSha256"], "drafter": context["drafter"],
              "reviewer": reviewer, "reviewedOn": date.today().isoformat(), "recordedIn": "response.json",
              **assessment}
    if record["verdict"] == "PASS":
        draft_proposal.check_review(json_bytes(record), context["checkSha256"], context["answers"])
    return record


def run(args):
    verifier = build_picklists.package_index()
    form = verifier.read_operator_file(args.form)
    index = verifier.read_operator_file(args.index)
    authorization_bytes = verifier.read_operator_file(args.authorization)
    source = verifier.operator_directory(args.source)
    selected = verifier.verify_index_bytes(source, index, allow_preview=args.preview)
    module, answers = spec(form, selected, args.requires)
    texts, skills = instructions(source, verifier, preview=args.preview)
    system = "\n\n".join(texts)
    context = {"module": module, "answers": answers, "packageIndexSha256": sha256(index).hexdigest(),
               "authorizationSha256": sha256(authorization_bytes).hexdigest(),
               "requires": sorted(args.requires), "dependencies": dependency_context(
                   source, verifier, selected, module, args.requires)}
    task = (
        "Draft the new module described by the answers. Reuse dependencies and cite their public source IRIs. "
        f"Keep new terms under https://w3id.org/ds-bp/ontology/modules/{module}/ and examples under "
        f"https://example.org/ds-bp/draft/{module}/. Name shapes under the module's shapes/ namespace. "
        "Return one JSON object keyed by model.ttl and shapes.ttl (Turtle strings), "
        "questions.json (list of id, question, sparql, expected records), examples.json (pass Turtle and "
        "fail entries with id, breaks, shape, add, remove) and summary.json (list of term, meaning and example). "
        "Use English labels and definitions. Include a positive example and named negative cases for the shapes. "
        "Use local ASK or SELECT competency questions with boolean or named expected string results.\n\n"
    )
    if args.review_draft:
        checked_review_inputs(args, verifier, source, context)
        task = (
            "Independently review the proposed module against the request and selected dependencies. "
            "Check scope, meaning, reuse, cited evidence, questions, positive and negative examples, and shapes. "
            "Use the supplied mechanical result to inform your review. Return one JSON object with verdict "
            "PASS or HOLD and a findings list. Each finding needs finding and resolution text. Use HOLD "
            "if a blocking issue remains. Do not revise the draft.\n\n"
        )
    user = task + json_bytes(context).decode("utf-8")
    prompt = (system + "\n\n" + user).encode("utf-8")
    authorization, actor = execution_record(authorization_bytes, skills, prompt)
    protected = [path for path in (args.form, args.index, args.authorization, args.prompt, args.drafter_prompt)
                 if path is not None]
    roots = [source, PROJECT.parent]
    if args.review_draft:
        draft_proposal.require_distinct_models(context["drafter"], actor)
        if context["drafter"]["execution"]["asked_on"] > actor["execution"]["asked_on"]:
            raise ValueError("Run the specialist review after the draft is prepared.")
        roots.append(args.review_draft)
    for root in roots:
        verifier.protect_output_paths([args.out], protected, root)
    if args.action == "prepare":
        check_answers.write_new_file(verifier, args.out, prompt, "private specialist prompt")
        return
    if actor["execution"]["asked_on"] != date.today().isoformat():
        raise ValueError("The specialist request date must be today's date.")
    if verifier.read_operator_file(args.prompt) != prompt:
        raise ValueError("The saved specialist prompt differs from the current form, authorization or package.")
    with private_outputs(verifier, args.out) as save:
        reply = providers.ask(authorization["provider"], authorization["model"], authorization["endpoint"],
                              system, user, key_env=authorization["key_env"], profile=authorization["profile"],
                              max_tokens=16384)
        raw = reply.text.encode("utf-8")
        actor["execution"].update(model_version=reply.model_version, output_sha256=sha256(raw).hexdigest())
        draft_proposal.check_execution(actor["execution"], date.today())
        if args.review_draft:
            record = response_review(raw, context, actor)
            passed = record["verdict"] == "PASS"
            save("response.json", raw)
            save("review.json" if passed else "hold.json", json_bytes(record))
            return 0 if passed else 1
        for name, content in draft_files(raw).items():
            save(name, content)
        report = check_module_draft.inspect_draft(source, args.index, args.out, module, args.requires, preview=args.preview)
        if report["packageIndexSha256"] != context["packageIndexSha256"] or report["commit"] != selected["commit"]:
            raise ValueError("The checked draft identifies a different package selection from the approved prompt.")
        save("mechanical-check.json", check_module_draft.report_bytes(report))
        save("drafter.json", json_bytes(actor))
        save("response.json", raw)


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("action", choices=("prepare", "request"))
    for name in ("form", "source", "index", "authorization", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--prompt", type=Path)
    parser.add_argument("--review-draft", type=Path)
    parser.add_argument("--drafter-prompt", type=Path)
    parser.add_argument("--requires", action="append", default=[])
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)
    if (args.action == "request") != bool(args.prompt):
        parser.error("Supply the saved prompt for request only.")
    if bool(args.review_draft) != bool(args.drafter_prompt):
        parser.error("Supply the checked draft and its saved drafting prompt for independent review.")
    try:
        return run(args) or 0
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
