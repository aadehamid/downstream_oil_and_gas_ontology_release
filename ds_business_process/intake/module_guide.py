"""Record a registered module and one of its asserted statements in the guide."""

from pathlib import Path
import re

from rdflib import URIRef
from rdflib.namespace import OWL, RDF, SKOS

from ds_business_process.validation.dsbp_checks import DSBP

GUIDE = Path("ds_business_process/ontology/MODULES.md")
KEY = r"[a-z0-9]+(?:-[a-z0-9]+)*"
DEPENDENCY_ROW = re.compile(rf"^\| `({KEY})` \| [^|]+ \| (.+?) \|$", re.MULTILINE)
MODULE_BLOCK = re.compile(
    rf"^<!-- module: ({KEY}) -->\n```turtle parse\n(.*?)^```$", re.MULTILINE | re.DOTALL
)
EXAMPLES = {
    "vocabulary": (SKOS.inScheme, None, "This example links a term to its scheme.",
                   "Which terms and broader links does this vocabulary define?"),
    "reference-table": (RDF.type, None, "This example shows the class of one registered row.",
                        "Which items and property values does this reference table define?"),
    "specialist-draft": (RDF.type, OWL.Class, "This example shows a class defined by the module.",
                         "Which classes, properties and shapes does this module define?"),
}


def register_guide(raw, proposal, pattern, graph, selected, requires):
    """Add a dependency row and an asserted example to the existing module guide."""
    key = proposal["module"]
    text = raw.decode("utf-8")
    rows = list(DEPENDENCY_ROW.finditer(text))
    examples = list(MODULE_BLOCK.finditer(text))
    if (not selected or not re.fullmatch(KEY, key) or key in selected or
            any(len(matches) != len(selected) or {match[1] for match in matches} != selected
                for matches in (rows, examples))):
        raise ValueError("The module guide must document each selected module once before registering a new one.")
    if rows[-1].end() > examples[0].start():
        raise ValueError("The module dependency table must precede the guide examples.")
    predicate, object_iri, description, question = EXAMPLES[pattern]
    namespace = f"{DSBP}modules/{key}/"
    if pattern == "reference-table":
        namespace += "item/"
        object_iri = URIRef(proposal["class"])
    elif pattern == "vocabulary":
        namespace += "term/"
    triples = [triple for triple in graph.triples((None, predicate, object_iri))
               if str(triple[0]).startswith(namespace) and all(isinstance(term, URIRef) for term in triple)]
    if not triples:
        raise ValueError(f"The {key} module has no asserted statement for its guide example.")
    example = " ".join(term.n3() for term in min(triples)) + " ."
    dependencies = ", ".join(f"`{name}`" for name in sorted(requires)) or "None"
    table_row = f"\n| `{key}` | {question} | {dependencies} |"
    section = f"\n\n### {key}\n\n{description}\n\n<!-- module: {key} -->\n```turtle parse\n{example}\n```"
    table_end = rows[-1].end()
    examples_end = examples[-1].end()
    return (text[:table_end] + table_row + text[table_end:examples_end] + section + text[examples_end:]).encode("utf-8")
