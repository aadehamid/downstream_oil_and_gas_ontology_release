"""Verify the specialist provider request stops at a checked draft."""

from datetime import date
from hashlib import sha256
import json

import pytest

from ds_business_process.intake import check_module_draft, providers, render_pack, request_specialist_draft
from ds_business_process.intake.__main__ import main

EXAMPLE = render_pack.HERE / "examples/onboarding/specialist"


@pytest.fixture
def request_inputs(tmp_path, monkeypatch):
    form = tmp_path / "form.json"
    unfilled = json.loads((EXAMPLE / "form.json").read_bytes())
    unfilled["sign_offs"] = {}
    form.write_text(json.dumps(unfilled), encoding="utf-8")
    index = tmp_path / "index.json"
    index.write_text("exact selection", encoding="utf-8")
    source = tmp_path / "source"
    source.mkdir()
    authority = tmp_path / "authority.json"
    today = date.today().isoformat()
    authority.write_text(json.dumps({"name": "Example drafter", "family": "example", "provider": "openai",
                                     "model": "example-draft", "endpoint": "https://model.example.org/v1",
                                     "approved_by": "Test operator", "approved_on": today, "asked_on": today,
                                     "key_env": "TEST_TOKEN", "profile": ""}), encoding="utf-8")
    selected = {"commit": "a" * 40, "packageRecords": {"core": {}}, "inputs": []}
    verifier = request_specialist_draft.build_picklists.package_index()
    monkeypatch.setattr(verifier, "verify_index_bytes", lambda *args, **kwargs: selected)
    monkeypatch.setattr(request_specialist_draft.build_picklists, "package_index", lambda: verifier)
    monkeypatch.setattr(request_specialist_draft, "instructions", lambda *args, **kwargs:
                        (["Verified instructions."], [{"path": "skills/ontology/SKILL.md", "sha256": "b" * 64}]))
    monkeypatch.setattr(request_specialist_draft, "dependency_context", lambda *args: {})
    args = ["--form", str(form), "--source", str(source), "--index", str(index), "--authorization", str(authority),
            "--requires", "core"]
    return args, form, index, source


def test_provider_receipt_is_kept_only_after_mechanical_checks(request_inputs, tmp_path, monkeypatch):
    args, form, index, source = request_inputs
    prompt = tmp_path / "prompt.txt"
    output = tmp_path / "draft"
    assert main(["request-specialist-draft", "prepare", *args, "--out", str(prompt)]) == 0
    sent = prompt.read_bytes()
    original_form = form.read_bytes()
    contents = {name: ((EXAMPLE / "draft" / name).read_text() if name.endswith(".ttl")
                       else json.loads((EXAMPLE / "draft" / name).read_bytes()))
                for name in check_module_draft.FILES}
    response = json.dumps(contents)
    calls = []

    def draft(provider, model, endpoint, system, user, **kwargs):
        assert provider == "openai" and model == "example-draft"
        assert (system + "\n\n" + user).encode() == sent
        assert kwargs == {"key_env": "TEST_TOKEN", "profile": "", "max_tokens": 16384}
        calls.append(model)
        return providers.Reply(response, "example-v1", endpoint)

    def check(source_path, index_path, folder, module, requires, *, preview):
        assert (source_path, index_path, folder, module, requires, preview) == (
            source, index, output, "sample-area", ["core"], False)
        assert all((folder / name).is_file() for name in check_module_draft.FILES)
        return {"result": "passed", "packageIndexSha256": sha256(index.read_bytes()).hexdigest(), "commit": "a" * 40}

    monkeypatch.setattr(providers, "ask", draft)
    monkeypatch.setattr(check_module_draft, "inspect_draft", check)
    request = ["request-specialist-draft", "request", *args, "--prompt", str(prompt), "--out", str(output)]
    prompt.write_bytes(sent + b"\n")
    with pytest.raises(SystemExit):
        main(request)
    assert not calls and not output.exists()
    prompt.write_bytes(sent)
    assert main(request) == 0
    actor = json.loads((output / "drafter.json").read_bytes())
    assert actor["execution"]["prompt_sha256"] == sha256(sent).hexdigest()
    assert actor["execution"]["output_sha256"] == sha256(response.encode()).hexdigest()
    assert actor["execution"]["model_version"] == "example-v1"
    assert json.loads((output / "mechanical-check.json").read_bytes())["result"] == "passed"
    assert form.read_bytes() == original_form


def test_rejected_draft_writes_no_receipt_or_partial_files(request_inputs, tmp_path, monkeypatch):
    args, _, _, _ = request_inputs
    prompt = tmp_path / "prompt.txt"
    output = tmp_path / "draft"
    assert main(["request-specialist-draft", "prepare", *args, "--out", str(prompt)]) == 0
    raw = json.dumps({name: "example" for name in check_module_draft.FILES})
    monkeypatch.setattr(providers, "ask", lambda *args, **kwargs: providers.Reply(raw, "version", "https://model.example.org"))

    def reject(*args, **kwargs):
        raise ValueError("The new example does not pass its shapes.")

    monkeypatch.setattr(check_module_draft, "inspect_draft", reject)
    with pytest.raises(SystemExit):
        main(["request-specialist-draft", "request", *args, "--prompt", str(prompt), "--out", str(output)])
    assert not output.exists()
