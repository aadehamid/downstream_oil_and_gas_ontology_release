"""Check the current KPI output against its recorded replay."""

from pathlib import Path

from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay

PROJECT = Path(__file__).resolve().parents[2]


def test_current_kpi_artifacts_replay_through_the_reviewed_measure_batches():
    files = replay("kpi", *predecessor_outputs("kpi"))
    for path, content in files.items():
        assert (PROJECT / path).read_bytes() == content, path
