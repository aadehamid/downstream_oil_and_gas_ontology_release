"""Prepare a checked vocabulary request for review against a package selection."""

from itertools import zip_longest

from ds_business_process.intake import module_proposal, request_validation, rules


def vocabulary_terms(answers):
    problem = request_validation.vocabulary_problem(answers)
    if problem:
        raise ValueError(problem)
    columns = [rules.positions(answers, question) for question in ("N4", "N5", "N6", "N7")]
    keys = {name.casefold(): request_validation.slug(name) for name in columns[0] if name}
    terms = []
    for name, definition, aliases, parent in zip_longest(*columns, fillvalue=""):
        if not name:
            continue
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
    proposal = module_proposal.common_fields(cat, selection, intake, kind="new-vocabulary")
    return {**proposal, "terms": vocabulary_terms(answers)}
