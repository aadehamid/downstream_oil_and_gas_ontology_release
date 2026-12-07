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


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("file", type=Path, help="Original KPI intake form in JSON or Excel.")
    parser.add_argument("--domain-activation-form", type=Path, help="Verify a signed domain activation in JSON or Excel.")
    parser.add_argument("--core-prerequisite", nargs=2, type=Path, metavar=("PLAN", "APPROVAL"),
                        help="Verify the applied Core addition against its saved plan and approval record.")
    for prefix in ("prior-", ""):
        for label in ("source", "index", "pack"):
            parser.add_argument(f"--{prefix}{label}", required=True, type=Path)
        parser.add_argument(f"--{prefix}settings", type=Path)
        parser.add_argument(f"--{prefix}preview", action="store_true")
    args = parser.parse_args(argv)
    try:
        old_cat, old_data, old_digests = check_answers.verified_pack(
            args.prior_source, args.prior_index, args.prior_pack, preview=args.prior_preview, settings=args.prior_settings,
        )
        cat, data, digests = check_answers.verified_pack(
            args.source, args.index, args.pack, preview=args.preview, settings=args.settings,
        )
        verifier = build_picklists.package_index()
        raw = verifier.read_operator_file(args.file)
        intake = read_intake(args.file, raw, old_cat, old_data)
        effective, links = resolve(old_cat, old_data, cat, data, intake)
        report = checker.check(cat, data, effective)
        receipt = {
            "format": 1,
            "kind": "kpi-link-review",
            "formSha256": sha256(raw).hexdigest(),
            "priorSelection": check_answers.selected_inputs(old_data, old_digests),
            "selection": check_answers.selected_inputs(data, digests),
            "links": links,
            "complete": report.complete,
            "blocking": report.blocking,
        }
        if args.domain_activation_form is not None:
            before = render_pack.read_settings(args.prior_source, args.prior_pack, args.prior_settings)
            after = render_pack.read_settings(args.source, args.pack, args.settings)
            if (sha256(before).hexdigest() != old_digests["settingsSha256"]
                    or sha256(after).hexdigest() != digests["settingsSha256"]):
                raise ValueError("The operator settings changed after intake pack verification.")
            file = args.domain_activation_form
            receipt["domainActivation"] = prove_domain_activation(
                file, verifier.read_operator_file(file), old_cat, old_data, links, before, after,
            )
        if args.core_prerequisite is not None:
            plan, approval_record = (verifier.read_operator_file(file) for file in args.core_prerequisite)
            receipt["corePrerequisite"] = linked_core.prove(
                args.prior_source, old_cat, old_data, old_digests, args.source, data, plan, approval_record, links,
            )
        print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    except (OSError, ValueError, answers.AnswersError, UniquenessError) as error:
        parser.exit(2, f"{error}\n")
    return 0 if report.complete else 1
