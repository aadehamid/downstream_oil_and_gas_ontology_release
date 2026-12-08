"""Project the working coverage register into the Q66 regression fixture."""

from pathlib import Path
import re

from rdflib import Graph, Literal, Namespace
from rdflib.namespace import DCTERMS, RDF

PROJECT = Path(__file__).resolve().parents[2]
REGISTER = PROJECT / "registers/coverage.md"
OUTPUT = PROJECT / "regression/fixtures/coverage-register.ttl"
REVIEW = Namespace("https://example.org/dsbp/coverage-review/")
PROCESS = Namespace("https://w3id.org/ds-bp/ontology/process/")
AREA = re.compile(r"(?P<label>.+) \(`(?P<id>DSBP-P-[0-9]{6})`\)")
LINK = re.compile(r"\[[^\]]+\]\(([^)]+)\)")
STATUSES = {"Open", "Thin", "Complete"}


def coverage_fixture(register=REGISTER):
    graph = Graph(bind_namespaces="none")
    graph.bind("dcterms", DCTERMS)
    graph.bind("proc", PROCESS)
    graph.bind("review", REVIEW)
    seen = set()
    for line in register.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith(("| Area |", "| --- |")):
            continue
        cells = [cell.strip() for cell in line.strip("|").split("|")]
        area = AREA.fullmatch(cells[0])
        if len(cells) != 4 or area is None or cells[1] not in STATUSES:
            raise ValueError(f"Invalid coverage row: {line}")
        identifier = area["id"]
        links = sorted(set(LINK.findall(cells[3])))
        if identifier in seen or not links:
            raise ValueError(f"Expected one coverage row with evidence for {identifier}.")
        seen.add(identifier)
        row = REVIEW[identifier]
        graph.add((row, RDF.type, REVIEW.CoverageRow))
        graph.add((row, DCTERMS.subject, PROCESS[identifier]))
        graph.add((row, REVIEW.areaLabel, Literal(area["label"])))
        graph.add((row, REVIEW.status, Literal(cells[1])))
        for link in links:
            target, separator, fragment = link.partition("#")
            path = (register.parent / target).resolve()
            if not path.is_relative_to(PROJECT) or not path.is_file() or (separator and not fragment):
                raise ValueError(f"Coverage evidence must name a project file: {link}")
            relative = path.relative_to(PROJECT).as_posix()
            graph.add((row, REVIEW.evidenceReference, REVIEW["evidence/" + relative + separator + fragment]))
    if not seen:
        raise ValueError("The coverage register contains no area rows.")
    return graph


if __name__ == "__main__":
    OUTPUT.write_text(coverage_fixture().serialize(format="turtle"), encoding="utf-8")
