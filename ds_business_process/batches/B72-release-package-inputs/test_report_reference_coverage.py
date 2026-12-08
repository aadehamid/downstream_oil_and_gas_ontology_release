"""Check that reference coverage uses the release's process scope and direct evidence."""

from pathlib import Path

import pytest
from rdflib import Graph, Literal, Namespace
from rdflib.namespace import OWL, RDF, SKOS

import report_reference_coverage as report

ROOT = Path(__file__).resolve().parents[3]
EX = Namespace("https://example.org/coverage/")


def test_reference_coverage_counts_direct_links_for_only_active_processes():
    core = Graph()
    for process in (EX.root, EX.child, EX.retired, EX.anchor, EX.outside):
        scheme = EX.otherScheme if process == EX.outside else report.CORE
        core.add((process, RDF.type, SKOS.Concept))
        core.add((process, SKOS.inScheme, scheme))
        core.add((process, report.DS.taxonomyLevel, Literal(2)))
    core.add((EX.anchor, report.DS.conceptKind, report.ANCHOR))
    core.add((EX.retired, OWL.deprecated, Literal(True)))
    core.add((EX.root, SKOS.broader, EX.anchor))
    core.add((EX.child, SKOS.broader, EX.root))
    core.add((EX.retired, SKOS.broader, EX.root))
    reference = Graph() + core
    for measure in (EX.first, EX.second):
        reference.add((measure, report.DS.isMeasureOf, EX.root))
        reference.add((measure, SKOS.notation, Literal(str(measure))))
    reference.add((EX.retiredMeasure, report.DS.isMeasureOf, EX.retired))
    reference.add((EX.retiredMeasure, SKOS.notation, Literal("retired")))
    reference.add((EX.outside, report.DS.officeLane, EX.lane))
    programs = {report.QUERY_DIRECTORY + name: (ROOT / report.QUERY_DIRECTORY / name).read_bytes()
                for name in report.LINKS.values()}

    result = report.coverage(core, reference, programs, str(EX.anchor))

    assert result["processes"] == 2
    assert result["links"]["measure"] == {"with_link": 1, "without_link": [str(EX.child)]}
    assert result["links"]["office_lane"] == {"with_link": 0, "without_link": sorted(map(str, (EX.root, EX.child)))}
    assert result["without_any_link"] == [str(EX.child)]
    with pytest.raises(ValueError, match="indexed Core"):
        report.coverage(core, reference, programs, str(EX.outside))
