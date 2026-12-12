"""Build the shared review fields for an additive new module request."""

from ds_business_process.intake import approval, request_validation, rules


def common_fields(cat, selection, intake, *, kind):
    """Record the module decision route and the approval roles from the form."""
    approval.require_signed_form(intake.as_dict(), sorted(approval.NEW_MODULE_ROLES))
    answers = intake.answers
    titles = rules.values(answers, "N1")
    descriptions = rules.values(answers, "N2")
    sources = rules.values(answers, "N12")
    if len(titles) != 1 or len(descriptions) != 1 or not sources:
        raise ValueError("Give one title, one description and at least one source for the new module.")
    (title,), (description,) = titles, descriptions
    key = request_validation.slug(title)
    if not key:
        raise ValueError("Give the module a title with letters or digits for its key.")
    if key in {row["id"] for row in selection["lists"]["modules"]}:
        raise ValueError(f"The selected ontology already has a module with key {key}.")
    return {
        "kind": kind,
        "route": "major",
        "bundleChange": "minor",
        "moduleVersion": "1.0.0",
        "module": key,
        "title": title,
        "description": description,
        "sources": sources,
        "signOffStatements": {signer["id"]: cat.meaning(signer, intake.form)
                              for signer in cat.signers(intake.form) if signer["id"] in approval.NEW_MODULE_ROLES},
    }
