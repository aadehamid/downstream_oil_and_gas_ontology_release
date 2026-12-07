"""Prepare a checked vocabulary request for review against a package selection."""

from itertools import zip_longest

from ds_business_process.intake import approval, request_validation, rules

ROLES = ("data-owner", "ontology-owner", "architect")


def vocabulary_terms(answers):
    problem = request_validation.vocabulary_problem(answers)
    if problem:
        raise ValueError(problem)
    columns = [rules.positions(answers, question) for question in ("N4", "N5", "N6", "N7")]
    keys = {name.casefold(): request_validation.slug(name) for name in columns[0] if name}
    terms = []
    for name, definition, aliases, parent in zip_longest(*columns, fillvalue=""):
        if not name:
            if definition or aliases or parent:
                raise ValueError("Each N5, N6 or N7 answer needs a corresponding term in N4.")
            continue
        if not definition:
            raise ValueError(f"N5 needs a definition for {name}.")
        terms.append({
            "key": keys[name.casefold()],
            "name": name,
            "definition": definition,
            "aliases": [alias.strip() for alias in aliases.split(";") if alias.strip()],
            "broader": keys[parent.casefold()] if parent else None,
        })
    return terms


def build(cat, selection, intake):
    """Bind proposed terms and their sources to a checked vocabulary form."""
    answers = intake.answers
    if intake.form != "new-module" or rules.values(answers, "N3") != [request_validation.VOCABULARY]:
        raise ValueError("A vocabulary proposal needs a new-module form with the vocabulary pattern.")
    approval.require_signed_form(intake.as_dict(), ROLES)
    titles = rules.values(answers, "N1")
    descriptions = rules.values(answers, "N2")
    sources = rules.values(answers, "N12")
    if len(titles) != 1 or len(descriptions) != 1 or not sources:
        raise ValueError("Give one title, one description and at least one source for the vocabulary.")
    (title,), (description,) = titles, descriptions
    key = request_validation.slug(title)
    if key in {row["id"] for row in selection["lists"]["modules"]}:
        raise ValueError(f"The selected ontology already has a module with key {key}.")
    return {
        "kind": "new-vocabulary",
        "route": "minor",
        "moduleVersion": "1.0.0",
        "module": key,
        "title": title,
        "description": description,
        "sources": sources,
        "terms": vocabulary_terms(answers),
        "signOffStatements": {signer["id"]: cat.meaning(signer, intake.form)
                              for signer in cat.signers(intake.form) if signer["id"] in ROLES},
    }
