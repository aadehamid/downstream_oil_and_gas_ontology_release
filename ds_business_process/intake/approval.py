"""Check an operator's approval record against the exact verified ontology plan."""

from datetime import date
from hashlib import sha256
import json
import re
import unicodedata

NEW_MODULE_ROLES = frozenset({"data-owner", "ontology-owner", "architect"})


def unique_fields(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("The approval record repeats a JSON field.")
    return values


def check_signer_name(name, label):
    if any(unicodedata.category(character) in {"Cc", "Zl", "Zp"} for character in name):
        raise ValueError(f"The {label} signer name contains a line break or control character.")


def verify(raw, plan_bytes, *, preview, route, signoff_roles, kind="measure-term-change"):
    """Check the record's scope, plan digest, decision reference and required sign-offs."""
    names = {"measure-term-change": "term change", "new-measure": "new measure",
             "core-process-addition": "Core process", "new-vocabulary": "vocabulary",
             "new-reference-table": "reference table", "new-drafted-module": "specialist draft"}
    if kind not in names:
        raise ValueError("The plan has an unknown proposal kind.")
    noun = names[kind]
    record = json.loads(raw, object_pairs_hook=unique_fields)
    keys = {"format", "outcome", "scope", "proposalSha256", "decision", "signatures"}
    if not isinstance(record, dict) or set(record) != keys or type(record["format"]) is not int or record["format"] != 2:
        raise ValueError("The approval record needs format 2, outcome, scope, proposalSha256, decision and signatures.")
    if record["outcome"] != "approved":
        raise ValueError(f"The decision record does not approve the {noun}.")
    if record["proposalSha256"] != sha256(plan_bytes).hexdigest():
        raise ValueError(f"The approval record identifies a different {noun} plan.")
    scope = "rehearsal" if preview else "reference"
    if record["scope"] != scope:
        raise ValueError(f"This plan requires an approval record with {scope} scope.")
    decision_pattern = r"TRAINING-[0-9]+" if preview else r"DSBP-DEC-[0-9]{4,}"
    if not isinstance(record["decision"], str) or not re.fullmatch(decision_pattern, record["decision"]):
        raise ValueError("Use a training decision ID for a rehearsal or a project decision ID for a reference plan.")
    routes = {
        "measure-term-change": {"patch", "minor", "major"},
        "new-measure": {"minor"},
        "core-process-addition": {"minor"},
        "new-vocabulary": {"major"},
        "new-reference-table": {"major"},
        "new-drafted-module": {"major"},
    }
    if route not in routes[kind]:
        raise ValueError(f"The {noun} plan has an unknown change class.")
    required = {"data-owner", "architect"}
    if route == "major":
        required.add("ontology-owner")
    allowed = {"data-owner", "architect", "ontology-owner"}
    if kind == "new-measure":
        required.add("domain-confirmation")
        allowed = required | {"domain-owner"}
    elif kind == "core-process-addition":
        required = allowed = {"global-process-owner", "architect"}
    elif kind in {"new-vocabulary", "new-reference-table", "new-drafted-module"}:
        required = allowed = NEW_MODULE_ROLES
    roles = set(signoff_roles)
    if not required <= roles <= allowed:
        raise ValueError(f"The {noun} plan does not contain the required sign-off roles.")
    signatures = record["signatures"]
    if not isinstance(signatures, dict) or signatures.keys() != roles:
        raise ValueError(f"The approval record must match the plan's sign-off roles: {', '.join(sorted(roles))}.")
    for role, entry in signatures.items():
        if (not isinstance(entry, dict) or set(entry) != {"name", "date", "words"}
                or any(not isinstance(value, str) or not value.strip() for value in entry.values())):
            raise ValueError(f"The {role} approval needs a signer name, date and exact approval words.")
        check_signer_name(entry["name"], role + " approval")
        try:
            signed = date.fromisoformat(entry["date"])
        except ValueError:
            raise ValueError(f"The {role} approval needs a date in YYYY-MM-DD form.") from None
        if signed.isoformat() != entry["date"]:
            raise ValueError(f"The {role} approval needs a date in YYYY-MM-DD form.")
    return record["decision"]


def require_signed_form(request, roles):
    """Check the names and calendar dates on an operator's already checked form."""
    for role in roles:
        signature = request["sign_offs"].get(role, {})
        signed_on = signature.get("date", "")
        try:
            valid = date.fromisoformat(signed_on).isoformat() == signed_on
        except ValueError:
            valid = False
        name = signature.get("name", "")
        if not name.strip() or not valid:
            raise ValueError(f"The {role} sign-off requires a name and a date in YYYY-MM-DD form.")
        check_signer_name(name, role + " sign-off")
