"""Exercise the dependency report on synthetic and working package graphs."""

import pytest

import assemble_preview
import package_impact

from assemble_preview import inputs, preview_versions
from package_impact import affected_modules, upgrade_pins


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


def test_reviewed_preview_plan_keeps_unaffected_versions_and_advances_dependents(tmp_path):
    planned = inputs()
    current = dict.fromkeys(planned, "1.0.0-rc.2")
    current["market-data"] = "1.0.0-rc.10"
    current["core"] = "1.0.0-rc.1"
    dependencies = {name: profile[2] for name, profile in planned.items()}
    result = upgrade_pins(planned, current, dependencies, "kpi", "1.0.0-rc.11")
    assert {module for module in result if result[module] != current[module]} == set(
        affected_modules(planned, "kpi")
    )
    assert result["core"] == "1.0.0-rc.1"
    pins = tmp_path / "next-pins.txt"
    pins.write_text("".join(f"{name} {version}\n" for name, version in result.items()))
    assert preview_versions(None, pins) == result
    with pytest.raises(ValueError, match="does not advance.*market-data"):
        upgrade_pins(planned, current, dependencies, "kpi", "1.0.0-rc.9")


def test_preview_plan_rebuilds_a_changed_dependency_manifest_and_its_consumers():
    planned = {
        "changed": (None, None, set()),
        "no-longer-dependent": (None, None, set()),
        "consumer": (None, None, {"no-longer-dependent"}),
        "unchanged": (None, None, set()),
    }
    current = dict.fromkeys(planned, "1.0.0-rc.2")
    before = {name: info[2] for name, info in planned.items()}
    before["no-longer-dependent"] = {"changed"}
    result = upgrade_pins(planned, current, before, "changed", "1.0.0-rc.3")
    assert {name for name in result if result[name] != current[name]} == {
        "changed", "no-longer-dependent", "consumer",
    }


def test_preview_assembly_refuses_incomplete_or_mixed_pins(tmp_path):
    pins = tmp_path / "next-pins.txt"
    pins.write_text("core 1.0.0-rc.2\n")
    with pytest.raises(ValueError, match="Package pins are missing"):
        preview_versions(None, pins)
    pins.write_text("".join(f"{module} 1.0.0{'-rc.2' if module != 'core' else ''}\n" for module in inputs()))
    with pytest.raises(ValueError, match="cannot mix issued and candidate packages"):
        preview_versions(None, pins)


def test_issued_correction_plan_advances_each_affected_pin_from_its_own_version():
    planned = {
        "core": (None, None, set()),
        "measure": (None, None, {"core"}),
        "recipe": (None, None, {"measure"}),
        "detached": (None, None, set()),
        "publisher": (None, None, {"detached"}),
        "unrelated": (None, None, set()),
    }
    before = {name: data[2] for name, data in planned.items()}
    before["detached"] = {"measure"}
    issued = {
        "core": "1.0.0", "measure": "1.1.0", "recipe": "1.1.2-correction.9",
        "detached": "1.0.6", "publisher": "2.1.3-correction.1", "unrelated": "1.2.3",
    }
    assert package_impact.issued_pins(planned, issued, before, "measure") == {
        "core": "1.0.0", "measure": "1.1.1-correction.1", "recipe": "1.1.2-correction.10",
        "detached": "1.0.7-correction.1", "publisher": "2.1.3-correction.2", "unrelated": "1.2.3",
    }
    with pytest.raises(ValueError, match="verified issued selection"):
        package_impact.issued_pins(planned, {"core": "1.0.0"}, before, "measure")
    with pytest.raises(ValueError, match="requires issued package versions"):
        package_impact.issued_pins(planned, dict.fromkeys(planned, "1.0.0-rc.1"), before, "measure")


def test_issued_release_plan_advances_dependents_by_their_own_next_patch():
    planned = {
        "core": (None, None, set()),
        "measure": (None, None, {"core"}),
        "recipe": (None, None, {"measure"}),
        "unrelated": (None, None, set()),
    }
    before = {name: data[2] for name, data in planned.items()}
    issued = {"core": "1.0.0", "measure": "1.1.0-correction.2", "recipe": "2.1.8", "unrelated": "1.1.2"}
    assert package_impact.issued_pins(planned, issued, before, "measure", "1.2.0") == {
        "core": "1.0.0", "measure": "1.2.0", "recipe": "2.1.9", "unrelated": "1.1.2",
    }
    assert package_impact.issued_pins(planned, issued, before, "core", "1.0.1")["measure"] == "1.1.1"
    with pytest.raises(ValueError, match="must advance beyond"):
        package_impact.issued_pins(planned, issued, before, "measure", "1.1.0")
    for version in ("1.2.0-rc.1", "1.2.0-correction.1", "1.02.0"):
        with pytest.raises(ValueError, match="plain issued version"):
            package_impact.issued_pins(planned, issued, before, "measure", version)


def test_preview_assembly_removes_a_partial_stage_after_a_write_error(tmp_path, monkeypatch):
    target = tmp_path / "proposed"
    previous = tmp_path / "previous"
    previous.mkdir()
    baseline = previous / "preview-index.json"
    baseline.write_bytes(b"fixture verified selection")

    def fake_git(operation, *arguments):
        return "a" * 40 if operation == "rev-parse" else ""

    def failed_package_write(answers, releases):
        releases.mkdir()
        (releases / "partial").write_bytes(b"staged data")
        raise OSError("interrupted package write")

    monkeypatch.setattr(assemble_preview, "git", fake_git)
    monkeypatch.setattr(assemble_preview.build_package, "write", failed_package_write)
    with pytest.raises(OSError, match="interrupted package write"):
        assemble_preview.assemble(target)
    assert set(tmp_path.iterdir()) == {previous}
    assert set(previous.iterdir()) == {baseline}
    assert baseline.read_bytes() == b"fixture verified selection"
