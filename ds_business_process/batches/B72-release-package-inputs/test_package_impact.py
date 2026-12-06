"""Exercise the dependency report on synthetic and working package graphs."""

import pytest

from assemble_preview import inputs
from package_impact import affected_modules


def test_report_follows_direct_and_transitive_dependents_in_build_order():
    graph = {
        "core": (None, None, set()),
        "measure": (None, None, {"core"}),
        "recipe": (None, None, {"measure"}),
        "report": (None, None, {"measure", "recipe"}),
        "unrelated": (None, None, set()),
    }
    assert affected_modules(graph, "measure") == ["measure", "recipe", "report"]
    assert affected_modules(graph, "core") == ["core", "measure", "recipe", "report"]
    assert affected_modules(graph, "report") == ["report"]
    with pytest.raises(ValueError, match="Unknown module: missing"):
        affected_modules(graph, "missing")


def test_report_refuses_a_dependency_cycle_and_an_unknown_requirement():
    for dependencies in ({"module"}, {"missing"}):
        graph = {"module": (None, None, dependencies)}
        with pytest.raises(ValueError, match="Unresolved package dependencies: module"):
            affected_modules(graph, "module")


def test_working_package_report_reaches_direct_kpi_consumers():
    planned = inputs()
    affected = affected_modules(planned, "kpi")
    assert affected[0] == "kpi"
    assert {"market-data", "integration"} <= set(affected[1:])
