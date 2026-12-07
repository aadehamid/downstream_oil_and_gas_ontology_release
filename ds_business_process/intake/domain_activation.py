"""Stage and compare operator settings for a signed domain-activation request."""

from argparse import ArgumentParser
from copy import deepcopy
from datetime import date
from hashlib import sha256
import json
from pathlib import Path
import tomllib


def domains(settings):
    lists = settings.get("list", {})
    if not isinstance(lists, dict):
        raise ValueError("The settings list must be a TOML table.")
    entries = lists.get("domains", [])
    if (not isinstance(entries, list)
            or any(not isinstance(row, dict) or not isinstance(row.get("id"), str) or not row["id"].strip()
                   or not isinstance(row.get("label"), str) or not row["label"].strip()
                   or ("active" in row and type(row["active"]) is not bool) for row in entries)
            or len({row["id"] for row in entries}) != len(entries)):
        raise ValueError("The settings need one well-formed entry per domain ID.")
    return entries


def require_operator_signoffs(request):
    for role in ("domain-owner", "architect"):
        signature = request["sign_offs"].get(role, {})
        signed_on = signature.get("date", "")
        try:
            valid = date.fromisoformat(signed_on).isoformat() == signed_on
        except ValueError:
            valid = False
        if not signature.get("name", "").strip() or not valid:
            raise ValueError(f"The {role} sign-off requires a name and a date in YYYY-MM-DD form.")


def stage(raw, request):
    """Return updated TOML bytes while retaining all settings outside the chosen domain."""
    from ds_business_process.intake import request_validation, rules

    if request["form"] != "domain-activation":
        raise ValueError("Staging domain settings needs a domain activation form.")
    answers = request["answers"]
    names, descriptions = rules.values(answers, "D1"), rules.values(answers, "D2")
    if len(names) != 1 or len(descriptions) != 1:
        raise ValueError("A domain activation needs one domain name and its description.")
    name, description = (" ".join(values[0].split()) for values in (names, descriptions))
    if not name or not description:
        raise ValueError("A domain activation needs a nonblank domain name and description.")
    text = raw.decode("utf-8")
    original = tomllib.loads(text)
    entries = domains(original)
    matches = [row for row in entries if name.casefold() in {row["id"].casefold(), row["label"].casefold()}]
    if len(matches) > 1:
        raise ValueError("The requested name matches several domains. Use a unique domain name.")
    if matches and matches[0].get("active") is True:
        raise ValueError("The requested domain is already active.")
    identifier = matches[0]["id"] if matches else request_validation.slug(name)
    if not identifier or (not matches and any(identifier == row["id"].casefold() for row in entries)):
        raise ValueError("The new domain needs its own short ID. Choose a different name.")
    try:
        import tomlkit
    except ModuleNotFoundError as error:
        raise ValueError("Install tomlkit to stage comment-preserving domain settings.") from error

    edited = tomlkit.parse(text)
    expected = deepcopy(original)
    if "list" not in edited:
        edited["list"] = tomlkit.table()
    if "domains" not in edited["list"]:
        edited["list"]["domains"] = tomlkit.aot()
    rows = expected.setdefault("list", {}).setdefault("domains", [])
    if matches:
        position = entries.index(matches[0])
        update = {"description": description, "active": True}
        rows[position].update(update)
        target = edited["list"]["domains"][position]
        for key, value in update.items():
            if target.get(key) != value:
                target[key] = value
    else:
        row = {"id": identifier, "label": name, "description": description, "active": True}
        rows.append(row)
        target = (tomlkit.table() if isinstance(edited["list"]["domains"], tomlkit.items.AoT)
                  else tomlkit.inline_table())
        target.update(row)
        edited["list"]["domains"].append(target)
    result = tomlkit.dumps(edited)
    if tomllib.loads(result) != expected:
        raise ValueError("The staged settings differ outside the requested domain activation.")
    return result.encode("utf-8")


def compare(before, after):
    """Recover domain-activation changes, refusing unrelated or reversing edits."""
    earlier, later = (tomllib.loads(content.decode("utf-8")) for content in (before, after))
    previous, current = domains(earlier), domains(later)
    for data in (earlier, later):
        data.get("list", {}).pop("domains", None)
        if data.get("list") == {}:
            data.pop("list")
    if earlier != later:
        raise ValueError("The settings changed outside the domain list.")
    if [row["id"] for row in current[:len(previous)]] != [row["id"] for row in previous]:
        raise ValueError("Domain activation preserves the existing domain IDs and their order.")
    activations = []
    for index, row in enumerate(current):
        old = previous[index] if index < len(previous) else {}
        if row == old:
            continue
        if row.get("active") is not True or old.get("active") is True:
            raise ValueError(f"The edit must activate an inactive or new domain: {row['id']}.")
        fields = {"description", "active"} if old else {"id", "label", "description", "active"}
        changed = {key for key in set(old) | set(row) if old.get(key) != row.get(key)}
        if not changed <= fields:
            raise ValueError(f"The domain activation changes an unrelated field on {row['id']}.")
        description = row.get("description")
        if not isinstance(description, str) or not description.strip():
            raise ValueError(f"The activated domain needs a description: {row['id']}.")
        activations.append({"id": row["id"], "label": row["label"], "description": description, "active": True})
    return activations


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("before", type=Path)
    parser.add_argument("after", type=Path)
    args = parser.parse_args(argv)
    try:
        before, after = (path.read_bytes() for path in (args.before, args.after))
        report = {"format": 1, "beforeSettingsSha256": sha256(before).hexdigest(),
                  "afterSettingsSha256": sha256(after).hexdigest(), "activations": compare(before, after)}
        print(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    return 0
