"""Review the suggestion choices and compare them with the form's recorded answers."""

from copy import deepcopy
from hashlib import sha256
import json

import pytest

from ds_business_process.intake import answers, catalogue, render_pack, suggestion_evidence
from ds_business_process.intake.__main__ import main as intake_main


@pytest.fixture
def audit_inputs():
    cat = catalogue.load(render_pack.HERE)
    form = answers.Intake(
        form="term-change", catalogue_version=cat.version,
        answers={"T2": "Private measured label", "T4": ["Different private alias"], "T3": "Same private definition"},
        sign_offs={"data-owner": {"name": "Private signer", "date": "2026-12-07"}},
    )
    evidence = {
        "format": 1, "form": form.form, "provider": "by-hand", "assistant": "Example assistant",
        "model": "", "model_version": "", "endpoint": "", "approved_by": "Private provider approver",
        "approved_on": "2026-12-01", "asked_on": "2026-12-07", "prompt_sha256": "a" * 64,
        "output_sha256": "b" * 64, "skills": [{"path": "ontology/SKILL.md", "sha256": "c" * 64}],
        "suggestions": [
            {"question": "T2", "current": "Old private name", "suggested": "Private measured label",
             "answer": "Private measured label", "reason": "Temporary private note", "accepted": True},
            {"question": "T4", "current": [], "suggested": ["Proposed private alias"],
             "answer": ["Proposed private alias"], "reason": "Temporary private note", "accepted": True},
            {"question": "T3", "current": "Earlier private definition", "suggested": "Same private definition",
             "answer": "Same private definition", "reason": "Temporary private note", "accepted": False},
        ],
    }
    return cat, form, evidence


def test_cli_keeps_choice_separate_from_the_final_answer_without_echoing_private_text(tmp_path, capsys, audit_inputs):
    _, form, evidence = audit_inputs
    form_path = tmp_path / "intake form.json"
    evidence_path = tmp_path / "private suggestions.json"
    form_bytes = answers.dumps(form).encode("utf-8")
    evidence_bytes = json.dumps(evidence).encode("utf-8")
    form_path.write_bytes(form_bytes)
    evidence_path.write_bytes(evidence_bytes)

    assert intake_main(["audit-suggestions", str(form_path), str(evidence_path)]) == 0
    output = capsys.readouterr().out
    assert "private" not in output.casefold()
    result = json.loads(output)
    assert result["formSha256"] == sha256(form_bytes).hexdigest()
    assert result["evidenceSha256"] == sha256(evidence_bytes).hexdigest()
    assert set(result) == {"format", "form", "formSha256", "evidenceSha256", "suggestions"}
    suggestion_evidence.require_summary(result, form, catalogue.load(render_pack.HERE))
    assert result["suggestions"] == [
        {"question": "T2", "accepted": True, "kept": True},
        {"question": "T4", "accepted": True, "kept": False},
        {"question": "T3", "accepted": False, "kept": True},
    ]
    assert form_path.read_bytes() == form_bytes
    assert evidence_path.read_bytes() == evidence_bytes


def test_packaged_training_request_has_one_accepted_and_one_declined_suggestion(capsys):
    folder = render_pack.HERE / "examples/onboarding/suggestions"
    form, evidence = folder / "form.json", folder / "evidence.json"

    assert intake_main(["audit-suggestions", str(form), str(evidence)]) == 0
    report = json.loads(capsys.readouterr().out)
    assert report["suggestions"] == [
        {"question": "T2", "accepted": True, "kept": True},
        {"question": "T4", "accepted": False, "kept": True},
    ]
    accepted, declined = json.loads(evidence.read_bytes())["suggestions"]
    assert accepted["suggested"] == accepted["answer"]
    assert declined["suggested"] != declined["answer"]


@pytest.mark.parametrize(("change", "message"), [
    ({"form": "kpi-intake"}, "different intake form"),
    ({"approved_on": "2026-12-08"}, "must precede or coincide"),
    ({"asked_on": "20261207"}, "YYYY-MM-DD"),
    ({"output_sha256": "wrong"}, "SHA-256"),
    ({"skills": [{"path": "ontology/SKILL.md", "sha256": "wrong"}]}, "skill path"),
    ({"endpoint": "https://example.org/endpoint"}, "empty endpoint"),
    ({"provider": "openai"}, "model and endpoint"),
    ({"provider": "Operator gateway", "model": "Synthetic model", "endpoint": "https://example.org"}, "format 1 provider"),
    ({"provider": " by-hand", "model": "Synthetic model", "endpoint": "https://example.org"}, "format 1 provider"),
    ({"prompt": "Private form text"}, "exactly the format 1 fields"),
])
def test_rejects_invalid_suggestion_evidence(audit_inputs, change, message):
    cat, form, evidence = audit_inputs
    with pytest.raises(ValueError, match=message):
        suggestion_evidence.audit(answers.dumps(form).encode(), json.dumps({**evidence, **change}).encode(), cat)


@pytest.mark.parametrize("change", ["duplicate", "unknown", "invalid-choice"])
def test_requires_one_explicit_choice_for_each_known_question(audit_inputs, change):
    cat, form, evidence = audit_inputs
    duplicate = deepcopy(evidence["suggestions"][0])
    if change == "unknown":
        duplicate["question"] = "T999"
    elif change == "invalid-choice":
        duplicate["accepted"] = 1
    evidence["suggestions"].append(duplicate)
    with pytest.raises(ValueError, match="distinct question|Boolean choice"):
        suggestion_evidence.audit(answers.dumps(form).encode(), json.dumps(evidence).encode(), cat)


@pytest.mark.parametrize("invalid", ["duplicate", "unknown-form", "list", "deep", "unknown-field"])
def test_cli_rejects_invalid_forms_without_printing_private_content(tmp_path, capsys, audit_inputs, invalid):
    _, form, evidence = audit_inputs
    form_path = tmp_path / "answers.json"
    evidence_path = tmp_path / "evidence.json"
    form_value = form.as_dict()
    evidence_bytes = json.dumps(evidence).encode()
    if invalid == "duplicate":
        evidence_bytes = b'{"form":"Private evidence text","form":"term-change"}'
    elif invalid == "unknown-form":
        form_value["form"] = "Private form name"
    elif invalid == "list":
        form_value = []
    elif invalid == "unknown-field":
        form_value["Private field"] = "Private answer"
    form_bytes = b"[" * 5000 + b"]" * 5000 if invalid == "deep" else json.dumps(form_value).encode()
    form_path.write_bytes(form_bytes)
    evidence_path.write_bytes(evidence_bytes)

    with pytest.raises(SystemExit) as rejected:
        intake_main(["audit-suggestions", str(form_path), str(evidence_path)])
    assert rejected.value.code == 2
    read = capsys.readouterr()
    assert read.out == ""
    assert "private" not in read.err.casefold()
    assert "Traceback" not in read.err


@pytest.mark.parametrize(("record_index", "answer"), [
    (0, "An unrelated label"),
    (2, "An unrelated definition"),
])
def test_audit_rejects_an_answer_unsupported_by_the_recorded_choice(audit_inputs, record_index, answer):
    cat, form, evidence = audit_inputs
    item = evidence["suggestions"][record_index]
    item["answer"] = answer
    form.answers[item["question"]] = answer
    with pytest.raises(ValueError, match="does not support the recorded answer"):
        suggestion_evidence.audit(answers.dumps(form).encode(), json.dumps(evidence).encode(), cat)
