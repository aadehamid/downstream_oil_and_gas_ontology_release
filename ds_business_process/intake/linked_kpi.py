"""Review KPI choices that become available after prerequisite changes."""

from argparse import ArgumentParser
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from rdflib.exceptions import UniquenessError

from ds_business_process.intake import (
    approval, answers, build_picklists, check_answers, checker, domain_activation, linked_core, render_pack, rules,
)

QUESTIONS = ("1.1", "1.2", "1.3", "1.5")
MISSING = "@not-in-list"


def normalized_name(value):
    return " ".join(value.replace("’", "'").replace("‘", "'").casefold().split())


def option_name(option):
    notation = option.get("notation")
    label = option["label"]
    return label.removeprefix(f"{notation} ") if notation else label


def active_options(cat, data, question, proposed=None):
    return {
        item["id"]: item for item in rules.options(cat, data["lists"], question, proposed)
        if not item["id"].startswith("@") and not item.get("hidden") and not item.get("added")
        and item.get("active") is not False
    }


def resolve(before_cat, before, after_cat, after, intake):
    """Resolve newly offered choices without changing any other answer."""
    if intake.form != "kpi-intake":
        raise ValueError("Link resolution requires a KPI intake form.")
    updated = dict(intake.answers)
    links = []
    for key in QUESTIONS:
        question = after_cat.by_id[key]
        old_question = before_cat.by_id[key]
        if question["source"] != old_question["source"]:
            raise ValueError(f"The choice list changed for question {key}.")
        held = rules.positions(intake.answers, key)
        if not held:
            continue
        if len(held) != 1:
            raise ValueError(f"Give one answer for question {key}.")
        original = held[0]
        choices = rules.resolver(before_cat, before["lists"], old_question)
        prior_id, _ = choices.get(original, (original, False))
        domain_id = None
        if key == "1.5" and prior_id != MISSING and any(
            item["id"] == prior_id and item.get("active") is False
            for item in rules.options(before_cat, before["lists"], old_question)
        ):
            domain_id = prior_id
        if prior_id != MISSING and domain_id is None:
            current_choices = rules.resolver(after_cat, after["lists"], question)
            current_id, _ = current_choices.get(original, (original, False))
            if (current_id in active_options(after_cat, after, question, updated)
                    and prior_id not in active_options(before_cat, before, old_question)):
                raise ValueError(f"Question {key} names a choice that was not available on the original form.")
            continue
        old = active_options(before_cat, before, old_question)
        offered = active_options(after_cat, after, question, updated)
        new = {item_id: item for item_id, item in offered.items() if item_id not in old}
        detail = key + ".detail"
        name = domain_id if domain_id is not None else next(iter(rules.values(intake.answers, detail)), "")
        if domain_id is not None:
            matches = [new[domain_id]] if domain_id in new else []
        else:
            folded = normalized_name(name)
            matches = [item for item in new.values() if folded and normalized_name(option_name(item)) == folded]
        if len(matches) != 1:
            raise ValueError(f"Question {key} needs one newly available choice for {name!r}; found {len(matches)}.")
        (item,) = matches
        updated[key] = item["id"]
        if domain_id is None:
            updated.pop(detail, None)
        links.append({"question": key, "list": question["source"], "original": original,
                      "requested": name, "selected": item["id"]})
    if not links:
        raise ValueError("The KPI form has no domain or process choice to resolve.")
    return replace(intake, answers=updated), links


def read_intake(file, raw, cat, data, *, form="kpi-intake"):
    if file.suffix.lower() == ".json":
        return answers.from_dict(json.loads(raw, object_pairs_hook=approval.unique_fields))
    with TemporaryDirectory(prefix="linked-kpi-form-") as folder:
        snapshot = Path(folder) / file.name
        snapshot.write_bytes(raw)
        return answers.read(snapshot, cat, data["lists"], form=form)


def prove_domain_activation(file, raw, cat, data, links, before, after):
    """Reproduce the signed activation and bind it to the selected domain."""
    request = read_intake(file, raw, cat, data, form="domain-activation")
    if request.form != "domain-activation":
        raise ValueError("Domain activation evidence requires a domain activation form.")
    document = request.as_dict()
    approval.require_signed_form(document, ("domain-owner", "architect"))
    report = checker.check(cat, data, request)
    if not report.complete:
        raise ValueError("The domain activation form is incomplete. " + " ".join(report.blocking))
    reproduced = domain_activation.stage(before, document)
    if reproduced != after:
        raise ValueError("The verified settings do not match the signed domain activation.")
    selected = [link["selected"] for link in links if link["question"] == "1.5"]
    activated = [row["id"] for row in domain_activation.compare(before, reproduced)]
    if len(activated) != 1 or activated != selected:
        raise ValueError("The signed activation must introduce the domain used by the KPI.")
    return {"domain": activated[0], "formSha256": sha256(raw).hexdigest()}


def add_prerequisite_arguments(parser, *, required=False):
    for label in ("source", "index", "pack"):
        parser.add_argument(f"--prior-{label}", required=required, type=Path)
    parser.add_argument("--prior-settings", type=Path)
    parser.add_argument("--prior-preview", action="store_true")
    parser.add_argument("--domain-activation-form", action="append", type=Path,
                        help="Verify a signed domain activation in JSON or Excel.")
    parser.add_argument("--core-prerequisite", action="append", nargs=2, type=Path, metavar=("PLAN", "APPROVAL"),
                        help="Verify an applied Core addition. Repeat in application order.")
    parser.add_argument("--core-intermediate", action="append", nargs=3, type=Path, metavar=("SOURCE", "INDEX", "PACK"),
                        help="The verified selection after each Core addition except the last. Repeat in order.")
    parser.add_argument("--core-start-pack", type=Path, help="The original packages with the signed domain activation applied.")


def validate_prerequisite_arguments(args, parser):
    forms = args.domain_activation_form or []
    if len(forms) > 1:
        parser.error("Pass --domain-activation-form once.")
    args.domain_activation_form = next(iter(forms), None)
    args.core_prerequisite = args.core_prerequisite or []
    args.core_intermediate = args.core_intermediate or []
    if len(args.core_intermediate) != max(0, len(args.core_prerequisite) - 1):
        parser.error("Pass one --core-intermediate selection between each pair of Core approvals.")
    if args.core_start_pack is not None and not (args.core_prerequisite and args.domain_activation_form):
        parser.error("--core-start-pack requires a Core approval and a signed domain activation.")


def core_chain(options, original, current, settings, links, verifier):
    sources = [original]
    for source, index, pack in options.core_intermediate:
        contents = json.loads(verifier.read_operator_file(index), object_pairs_hook=approval.unique_fields)
        if not isinstance(contents, dict):
            raise ValueError("An intermediate Core package index must be an object.")
        selection = check_answers.verified_pack(source, index, pack, preview=contents.get("preview") is True,
                                                settings=settings)
        sources.append((source, *selection))
    sources.append(current)
    steps = []
    for (earlier, later), (plan, approval_file) in zip(zip(sources, sources[1:]), options.core_prerequisite, strict=True):
        next_source, _, next_data, next_digests = later
        proof, introduced, dependencies = linked_core.prove(
            *earlier, next_source, next_data, verifier.read_operator_file(plan), verifier.read_operator_file(approval_file),
            links, subset=True,
        )
        proof["selection"] = check_answers.selected_inputs(next_data, next_digests)
        steps.append((proof, introduced, dependencies))

    expected = {link["question"] for link in links if link["question"] != "1.5"}
    found = [question for proof, _, _ in steps for question in proof["choices"]]
    if not expected or set(found) != expected or len(found) != len(expected):
        raise ValueError("The Core approvals must account for each linked Core choice exactly once.")
    needed = set()
    for proof, introduced, dependencies in reversed(steps):
        used = set(proof["choices"].values()) | (introduced & needed)
        if not used:
            raise ValueError("A Core approval in the chain provides no linked choice or prerequisite.")
        needed.difference_update(introduced)
        for choice in used:
            needed.update(dependencies.get(choice, set()) - introduced)
    return [proof for proof, _, _ in steps]


def require_resolved_choices(cat, data, intake):
    """Require prerequisite proof when the original form still names a missing choice."""
    for key in QUESTIONS:
        question = cat.by_id[key]
        resolver = rules.resolver(cat, data["lists"], question)
        selected = {resolver.get(value, (value, False))[0] for value in rules.positions(intake.answers, key)}
        inactive = {item["id"] for item in rules.options(cat, data["lists"], question) if item.get("active") is False}
        if MISSING in selected or selected & inactive:
            raise ValueError(f"Question {key} needs verified linked prerequisites before planning the measure.")


def review(file, options, current_source, current_pack, current_settings, cat, data, digests, *, require_evidence=False):
    """Return the untouched form, resolved answers and proof bound to both packs."""
    old_cat, old_data, old_digests = check_answers.verified_pack(
        options.prior_source, options.prior_index, options.prior_pack, preview=options.prior_preview,
        settings=options.prior_settings,
    )
    if require_evidence and old_data.get("preview") and not data.get("preview"):
        raise ValueError("A linked prerequisite from a preview requires an updated preview selection.")
    verifier = build_picklists.package_index()
    raw = verifier.read_operator_file(file)
    original = read_intake(file, raw, old_cat, old_data)
    effective, links = resolve(old_cat, old_data, cat, data, original)
    proof = {
        "formSha256": sha256(raw).hexdigest(),
        "priorSelection": check_answers.selected_inputs(old_data, old_digests),
        "links": links,
    }
    if require_evidence:
        if any(link["question"] == "1.5" for link in links) and options.domain_activation_form is None:
            raise ValueError("A linked measure plan requires the signed domain activation form.")
        if any(link["question"] != "1.5" for link in links) and not options.core_prerequisite:
            raise ValueError("A linked measure plan requires the approved Core prerequisite plan and approval.")
    if options.domain_activation_form is not None:
        before = render_pack.read_settings(options.prior_source, options.prior_pack, options.prior_settings)
        after = render_pack.read_settings(current_source, current_pack, current_settings)
        if (sha256(before).hexdigest() != old_digests["settingsSha256"]
                or sha256(after).hexdigest() != digests["settingsSha256"]):
            raise ValueError("The operator settings changed after intake pack verification.")
        form = options.domain_activation_form
        proof["domainActivation"] = prove_domain_activation(
            form, verifier.read_operator_file(form), old_cat, old_data, links, before, after,
        )
    start = (options.prior_source, old_cat, old_data, old_digests)
    if options.core_start_pack is not None:
        cat_start, data_start, digests_start = check_answers.verified_pack(
            options.prior_source, options.prior_index, options.core_start_pack, preview=options.prior_preview,
            settings=current_settings,
        )
        if (data_start["packageIndexSha256"] != old_data["packageIndexSha256"]
                or digests_start["settingsSha256"] != digests["settingsSha256"]
                or digests_start["catalogueSha256"] != old_digests["catalogueSha256"]):
            raise ValueError("The Core starting pack must differ from the original only by the signed domain activation.")
        start = (options.prior_source, cat_start, data_start, digests_start)
        proof["coreStartSelection"] = check_answers.selected_inputs(data_start, digests_start)
    if len(options.core_prerequisite) == 1:
        plan, approval_record = (verifier.read_operator_file(path) for path in options.core_prerequisite[0])
        proof["corePrerequisite"] = linked_core.prove(*start, current_source, data, plan, approval_record, links)
    elif options.core_prerequisite:
        proof["corePrerequisites"] = core_chain(
            options, start, (current_source, cat, data, digests), current_settings, links, verifier,
        )
    return original, effective, proof


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("file", type=Path, help="Original KPI intake form in JSON or Excel.")
    add_prerequisite_arguments(parser, required=True)
    for label in ("source", "index", "pack"):
        parser.add_argument(f"--{label}", required=True, type=Path)
    parser.add_argument("--settings", type=Path)
    parser.add_argument("--preview", action="store_true")
    args = parser.parse_args(argv)
    validate_prerequisite_arguments(args, parser)
    try:
        cat, data, digests = check_answers.verified_pack(
            args.source, args.index, args.pack, preview=args.preview, settings=args.settings,
        )
        _, effective, proof = review(args.file, args, args.source, args.pack, args.settings, cat, data, digests)
        report = checker.check(cat, data, effective)
        receipt = {
            "format": 1,
            "kind": "kpi-link-review",
            **proof,
            "selection": check_answers.selected_inputs(data, digests),
            "complete": report.complete,
            "blocking": report.blocking,
        }
        print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    except (OSError, ValueError, answers.AnswersError, UniquenessError) as error:
        parser.exit(2, f"{error}\n")
    return 0 if report.complete else 1
