"""Review KPI choices that become available after prerequisite changes."""

from argparse import ArgumentParser
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from ds_business_process.intake import approval, answers, build_picklists, check_answers, checker, rules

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
        domain_id = None
        if key == "1.5" and original != MISSING:
            choices = rules.resolver(before_cat, before["lists"], old_question)
            prior_id, _ = choices.get(original, (original, False))
            if any(item["id"] == prior_id and item.get("active") is False
                   for item in rules.options(before_cat, before["lists"], old_question)):
                domain_id = prior_id
        if original != MISSING and domain_id is None:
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


def read_intake(file, raw, cat, data):
    if file.suffix.lower() == ".json":
        return answers.from_dict(json.loads(raw, object_pairs_hook=approval.unique_fields))
    with TemporaryDirectory(prefix="linked-kpi-form-") as folder:
        snapshot = Path(folder) / file.name
        snapshot.write_bytes(raw)
        return answers.read(snapshot, cat, data["lists"], form="kpi-intake")


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("file", type=Path, help="Original KPI intake form in JSON or Excel.")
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
        print(json.dumps(receipt, ensure_ascii=False, indent=2, sort_keys=True))
    except (OSError, ValueError, answers.AnswersError) as error:
        parser.exit(2, f"{error}\n")
    return 0 if report.complete else 1
