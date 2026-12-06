"""Render the example answers as they appear in both forms."""

from ds_business_process.intake import rules


def answer_text(cat, lists, intake, question):
    """One example answer as the forms show it: labels in place of ids, one line per answer."""
    held = rules.positions(intake.answers, question["id"])
    if not any(held):
        return ""
    labels = {o["id"]: o["label"] for o in rules.options(cat, lists, question, hidden=True)}
    lines = [labels.get(v, v) for v in held if v]
    detail = "".join(rules.values(intake.answers, question["id"] + ".detail")[:1])
    if detail:
        lines.append(detail)
    return "\n".join(lines)


def example_column(cat, lists, intakes):
    """The example answer of each question: the first example that answers it, named, else the catalogue's own
    example text."""
    out = {}
    for question in cat.questions:
        for intake in intakes:
            text = answer_text(cat, lists, intake, question)
            if text:
                out[question["id"]] = f"{intake.kpi_name}: {text}" if "\n" not in text else f"{intake.kpi_name}:\n{text}"
                break
        else:
            if question.get("example"):
                out[question["id"]] = question["example"]
    return out
