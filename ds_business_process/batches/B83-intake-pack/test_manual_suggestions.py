"""Exercise the unsigned, file-only route for recording explicit suggestion choices."""

from hashlib import sha256
import json

import pytest

from ds_business_process.intake import catalogue, manual_suggestions, render_pack, suggestion_evidence
from ds_business_process.intake.__main__ import main


@pytest.fixture
def example(tmp_path, monkeypatch):
    catalogue_data = catalogue.load(render_pack.HERE)
    monkeypatch.setattr(
        manual_suggestions.check_answers, "verified_pack",
        lambda *args, **kwargs: (catalogue_data, {"commit": "a" * 40, "packageIndexSha256": "b" * 64,
                                                  "lists": {"measures": [{"id": "urn:measure:old", "label": "Old"},
                                                                         {"id": "urn:measure:new", "label": "New"},
                                                                         {"id": "urn:measure:hidden", "label": "Hidden",
                                                                          "hidden": True}]}}, {}),
    )
    monkeypatch.setattr(manual_suggestions, "instructions", lambda *args, **kwargs: (
        ["Example drafting guidance."], [{"path": "skills/ontology/SKILL.md", "sha256": "c" * 64}],
    ))
    form, authorization, prompt, response, choices, output = (
        tmp_path / name for name in ("form.json", "authorization.json", "prompt.txt",
                                     "response.json", "choices.json", "reviewed")
    )
    request = {
        "format": 1, "form": "term-change", "catalogue_version": catalogue_data.version,
        "answers": {"T1": "urn:measure:old", "T2": "Current label", "T4": ["Old alias"]},
        "sign_offs": {"data-owner": {"name": "", "date": ""}},
    }
    form.write_bytes(manual_suggestions.json_bytes(request))
    authorization.write_bytes(manual_suggestions.json_bytes({
        "assistant": "Fictional reviewer", "approved_by": "Test operator",
        "approved_on": "2026-12-05", "asked_on": "2026-12-07",
    }))
    response.write_bytes(manual_suggestions.json_bytes({
        "suggestions": [
            {"question": "T1", "current": "urn:measure:old", "suggested": "urn:measure:new",
             "reason": "The training request concerns the other measure."},
            {"question": "T4", "current": ["Old alias"], "suggested": ["Different alias"],
             "reason": "The example suggests a spelling change."},
        ],
    }))
    choices.write_bytes(manual_suggestions.json_bytes({"T1": True, "T4": False}))
    (tmp_path / "bundle").mkdir()
    (tmp_path / "pack").mkdir()
    base = ["--form", str(form), "--authorization", str(authorization), "--source", str(tmp_path / "bundle"),
            "--index", str(tmp_path / "index"), "--pack", str(tmp_path / "pack")]
    prepare = ["manual-suggestions", "prepare", *base, "--out", str(prompt)]
    record = ["manual-suggestions", "record", *base, "--prompt", str(prompt), "--response", str(response),
              "--choices", str(choices), "--out", str(output)]
    return prepare, record, form, prompt, response, choices, output


def test_manual_review_reuses_the_prompt_and_retains_only_explicit_choices(example):
    prepare, record, old_form, prompt, response, _, output = example
    original = old_form.read_bytes()
    assert main(prepare) == 0
    assert b"urn:measure:hidden" not in prompt.read_bytes()
    assert main(record) == 0
    form = output / "form.json"
    evidence = output / "evidence.json"
    assert json.loads(form.read_bytes())["answers"] == {
        "T1": "urn:measure:new", "T2": "Current label", "T4": ["Old alias"],
    }
    saved = json.loads(evidence.read_bytes())
    assert saved["prompt_sha256"] == sha256(prompt.read_bytes()).hexdigest()
    assert saved["output_sha256"] == sha256(response.read_bytes()).hexdigest()
    assert suggestion_evidence.audit(form.read_bytes(), evidence.read_bytes(), catalogue.load(render_pack.HERE))[
        "suggestions"
    ] == [{"question": "T1", "accepted": True, "kept": True}, {"question": "T4", "accepted": False, "kept": True}]
    assert old_form.read_bytes() == original
    with pytest.raises(SystemExit):
        main(record)
    assert evidence.read_bytes() == manual_suggestions.json_bytes(saved)


@pytest.mark.parametrize("problem", ["signed", "changed-form", "hidden-choice", "missing-decision", "duplicate"])
def test_manual_review_refuses_invalid_inputs_before_writing(example, problem):
    prepare, record, form, _, response, choices, output = example
    assert main(prepare) == 0
    if problem == "signed":
        changed = json.loads(form.read_bytes())
        changed["sign_offs"]["data-owner"]["name"] = "Already signed"
        form.write_bytes(manual_suggestions.json_bytes(changed))
    elif problem == "changed-form":
        form.write_bytes(form.read_bytes() + b"\n")
    elif problem == "hidden-choice":
        changed = json.loads(response.read_bytes())
        changed["suggestions"][0]["suggested"] = "urn:measure:hidden"
        response.write_bytes(manual_suggestions.json_bytes(changed))
    elif problem == "missing-decision":
        choices.write_bytes(manual_suggestions.json_bytes({"T1": True}))
    else:
        changed = json.loads(response.read_bytes())
        changed["suggestions"].append(changed["suggestions"][0])
        response.write_bytes(manual_suggestions.json_bytes(changed))
    with pytest.raises(SystemExit) as refused:
        main(record)
    assert refused.value.code == 2
    assert not output.exists()
