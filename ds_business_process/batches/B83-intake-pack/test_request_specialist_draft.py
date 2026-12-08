"""Verify the specialist provider request stops at a checked draft."""

from datetime import date
from hashlib import sha256
import json
from pathlib import Path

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


@pytest.mark.parametrize("verdict", ["PASS", "HOLD"])
def test_independent_provider_review_binds_draft_and_refuses_shared_model(
    request_inputs, tmp_path, monkeypatch, verdict,
):
    args, _, index, _ = request_inputs
    prompt, draft, review_prompt, review = (tmp_path / name for name in ("prompt.txt", "draft", "review.txt", "review"))
    contents = {name: ((EXAMPLE / "draft" / name).read_text() if name.endswith(".ttl")
                       else json.loads((EXAMPLE / "draft" / name).read_bytes()))
                for name in check_module_draft.FILES}
    calls = []

    def respond(provider, model, endpoint, system, user, **kwargs):
        calls.append(model)
        if model == "example-draft":
            return providers.Reply(json.dumps(contents), "version", endpoint)
        assert (system + "\n\n" + user).encode() == review_prompt.read_bytes()
        findings = [] if verdict == "PASS" else [{"finding": "Verify the example boundary.", "resolution": "Open."}]
        return providers.Reply(json.dumps({"verdict": verdict, "findings": findings}), "version", endpoint)

    def verified(source, index_path, folder, module, requires, *, preview):
        return {"packageIndexSha256": sha256(index.read_bytes()).hexdigest(), "commit": "a" * 40,
                "files": {name: sha256((folder / name).read_bytes()).hexdigest() for name in check_module_draft.FILES}}

    monkeypatch.setattr(providers, "ask", respond)
    monkeypatch.setattr(check_module_draft, "inspect_draft", verified)
    assert main(["request-specialist-draft", "prepare", *args, "--out", str(prompt)]) == 0
    assert main(["request-specialist-draft", "request", *args, "--prompt", str(prompt), "--out", str(draft)]) == 0
    review_authorization = tmp_path / "reviewer.json"
    original_authorization = args[args.index("--authorization") + 1]
    identity = json.loads(Path(original_authorization).read_bytes())
    identity.update(name="Example reviewer", model="example-review")
    review_authorization.write_text(json.dumps(identity), encoding="utf-8")
    review_args = args.copy()
    review_args[review_args.index("--authorization") + 1] = str(review_authorization)
    review_args.extend(("--review-draft", str(draft), "--drafter-prompt", str(prompt)))
    prepare = ["request-specialist-draft", "prepare", *review_args, "--out", str(review_prompt)]
    with pytest.raises(SystemExit):
        main(prepare)
    assert calls == ["example-draft"] and not review_prompt.exists()
    identity["family"] = "independent-family"
    review_authorization.write_text(json.dumps(identity), encoding="utf-8")
    model = draft / "model.ttl"
    unchanged = model.read_bytes()
    model.write_bytes(unchanged + b"\n")
    with pytest.raises(SystemExit):
        main(prepare)
    assert calls == ["example-draft"] and not review_prompt.exists()
    model.write_bytes(unchanged)
    assert main(prepare) == 0
    result = main(["request-specialist-draft", "request", *review_args, "--prompt", str(review_prompt),
                   "--out", str(review)])
    assert result == (0 if verdict == "PASS" else 1)
    assert calls == ["example-draft", "example-review"]
    assert (review / "review.json").exists() == (verdict == "PASS")
    saved = json.loads((review / ("review.json" if verdict == "PASS" else "hold.json")).read_bytes())
    assert saved["checkSha256"] == sha256((draft / "mechanical-check.json").read_bytes()).hexdigest()
    assert saved["reviewer"]["execution"]["output_sha256"] == sha256((review / "response.json").read_bytes()).hexdigest()
    assert model.read_bytes() == unchanged
