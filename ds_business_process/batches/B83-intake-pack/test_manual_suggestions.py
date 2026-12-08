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


@pytest.mark.parametrize("problem", [
    "signed", "changed-form", "changed-authorization", "hidden-choice", "missing-decision",
    "duplicate-suggestion", "duplicate-choice", "stale-answer", "no-change", "non-boolean", "extra-choice",
])
def test_manual_review_refuses_invalid_inputs_before_writing(example, problem):
    prepare, record, form, _, response, choices, output = example
    assert main(prepare) == 0
    if problem == "signed":
        changed = json.loads(form.read_bytes())
        changed["sign_offs"]["data-owner"]["name"] = "Already signed"
        form.write_bytes(manual_suggestions.json_bytes(changed))
    elif problem == "changed-form":
        form.write_bytes(form.read_bytes() + b"\n")
    elif problem == "changed-authorization":
        path = form.parent / "authorization.json"
        path.write_bytes(path.read_bytes() + b"\n")
    elif problem in {"missing-decision", "non-boolean", "extra-choice"}:
        current = {"T1": True, "T4": False}
        if problem == "missing-decision":
            del current["T4"]
        elif problem == "non-boolean":
            current["T4"] = "yes"
        else:
            current["T2"] = True
        choices.write_bytes(manual_suggestions.json_bytes(current))
    elif problem == "duplicate-choice":
        choices.write_text('{"T1": true, "T1": false, "T4": false}', encoding="utf-8")
    else:
        changed = json.loads(response.read_bytes())
        first = changed["suggestions"][0]
        if problem == "duplicate-suggestion":
            changed["suggestions"].append(first)
        elif problem == "hidden-choice":
            first["suggested"] = "urn:measure:hidden"
        elif problem == "stale-answer":
            first["current"] = "urn:measure:other"
        else:
            first["suggested"] = first["current"]
        response.write_bytes(manual_suggestions.json_bytes(changed))
    with pytest.raises(SystemExit) as refused:
        main(record)
    assert refused.value.code == 2
    assert not output.exists()


def test_declined_answer_retains_its_original_shape_and_an_accepted_list_can_be_cleared(example):
    prepare, record, form, _, response, choices, output = example
    request = json.loads(form.read_bytes())
    request["answers"]["T4"] = "Old alias"
    form.write_bytes(manual_suggestions.json_bytes(request))
    assert main(prepare) == 0
    assert main(record) == 0
    assert json.loads((output / "form.json").read_bytes())["answers"]["T4"] == "Old alias"
    evidence = json.loads((output / "evidence.json").read_bytes())
    assert evidence["suggestions"][1]["answer"] == "Old alias"
    assert evidence["suggestions"][1]["current"] == "Old alias"
    changed = json.loads(response.read_bytes())
    changed["suggestions"][1]["suggested"] = []
    response.write_bytes(manual_suggestions.json_bytes(changed))
    choices.write_bytes(manual_suggestions.json_bytes({"T1": True, "T4": True}))
    cleared = output.with_name("cleared")
    assert main([*record[:-1], str(cleared)]) == 0
    assert json.loads((cleared / "form.json").read_bytes())["answers"]["T4"] == []


def test_manual_review_preserves_existing_destination_and_cleans_partial_pair(example, monkeypatch):
    prepare, record, _, _, _, _, output = example
    assert main(prepare) == 0
    output.mkdir()
    with pytest.raises(SystemExit) as existing:
        main(record)
    assert existing.value.code == 2
    assert output.is_dir() and not list(output.iterdir())
    output.rmdir()

    write_file = manual_suggestions.check_answers.write_new_file

    def fail_second_file(verifier, destination, content, description):
        if destination.name == "evidence.json":
            raise OSError("Fixture could not write the evidence.")
        return write_file(verifier, destination, content, description)

    monkeypatch.setattr(manual_suggestions.check_answers, "write_new_file", fail_second_file)
    with pytest.raises(SystemExit) as failure:
        main(record)
    assert failure.value.code == 2
    assert not output.exists()


@pytest.mark.parametrize("unavailable", ["urn:measure:hidden", ["urn:measure:selected"]])
def test_prompt_omits_hidden_and_off_shape_choices(example, unavailable):
    prepare, record, form, prompt, _, _, output = example
    request = json.loads(form.read_bytes())
    request["answers"]["T1"] = unavailable
    form.write_bytes(manual_suggestions.json_bytes(request))
    assert main(prepare) == 0
    context = json.loads(prompt.read_text().split("\n\n")[-1])
    assert "T1" not in {item["question"] for item in context["questions"]}
    with pytest.raises(SystemExit) as refused:
        main(record)
    assert refused.value.code == 2
    assert not output.exists()


def test_direct_request_binds_saved_prompt_and_response_before_recording(example, monkeypatch):
    from datetime import date

    prepare, record, form, prompt, response, _, output = example
    authorization = form.parent / "authorization.json"
    config = json.loads(authorization.read_bytes())
    config.update(provider="openai", model="example", endpoint="https://model.example.org/v1",
                  key_env="TEST_TOKEN", profile="", asked_on=date.today().isoformat())
    authorization.write_bytes(manual_suggestions.json_bytes(config))
    assert main(prepare) == 0
    request_output = output.with_name("provider-output")
    request = ["manual-suggestions", "request", *prepare[2:-2], "--prompt", str(prompt), "--out", str(request_output)]
    calls = []

    def call(provider, model, endpoint, system, user, **auth):
        calls.append(provider)
        assert model == "example" and endpoint == config["endpoint"]
        assert (system + "\n\n" + user).encode() == prompt.read_bytes()
        assert auth == {"key_env": "TEST_TOKEN", "profile": ""}
        return manual_suggestions.providers.Reply(response.read_text(), "example-v2", endpoint)

    monkeypatch.setattr(manual_suggestions.providers, "ask", call)
    prepared = prompt.read_bytes()
    prompt.write_bytes(prepared + b"\n")
    with pytest.raises(SystemExit):
        main(request)
    assert not calls and not request_output.exists()
    prompt.write_bytes(prepared)
    assert main(request) == 0
    with pytest.raises(SystemExit):
        main(request)
    assert calls == ["openai"]
    saved = request_output / "response.json"
    receipt = request_output / "receipt.json"
    record[record.index("--response") + 1] = str(saved)
    record.extend(("--receipt", str(receipt)))
    original = saved.read_bytes()
    saved.write_bytes(original + b"\n")
    with pytest.raises(SystemExit):
        main(record)
    assert not output.exists()
    saved.write_bytes(original)
    assert main(record) == 0
    evidence = json.loads((output / "evidence.json").read_bytes())
    assert evidence["provider"] == "openai" and evidence["model_version"] == "example-v2"
    assert evidence["output_sha256"] == sha256(original).hexdigest()
