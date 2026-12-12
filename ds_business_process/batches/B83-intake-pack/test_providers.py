"""Exercise provider request and response contracts with synthetic credentials."""

from io import BytesIO
import json
import subprocess
from urllib.error import HTTPError

import pytest

from ds_business_process.intake import providers

ENDPOINT = "https://model.example.org/v1/invoke"


@pytest.mark.parametrize(("provider", "result"), [
    ("anthropic", {"stop_reason": "end_turn", "content": [{"type": "text", "text": '{"suggestions":[]}'}]}),
    ("openai", {"choices": [{"finish_reason": "stop", "message": {"content": '{"suggestions":[]}'}}]}),
    ("databricks", {"choices": [{"finish_reason": "stop", "message": {"content": [
        {"type": "reasoning", "text": "hidden"}, {"type": "text", "text": '{"suggestions":[]}'}]}}]}),
])
def test_provider_contract(provider, result):
    def open_request(request, timeout):
        assert request.full_url == ENDPOINT and request.method == "POST" and timeout == 120
        body = json.loads(request.data)
        assert body["messages"][-1] == {"role": "user", "content": "Example request"}
        if provider == "anthropic":
            assert request.get_header("X-api-key") == "dummy-credential"
            assert body["system"] == "Example instructions"
        else:
            assert request.get_header("Authorization") == "Bearer dummy-credential"
            assert body["messages"][0] == {"role": "system", "content": "Example instructions"}
        return BytesIO(json.dumps({**result, "model": "example-v2"}).encode())

    assert providers.ask(provider, "example", ENDPOINT, "Example instructions", "Example request",
                         key_env="TEST_TOKEN", environ={"TEST_TOKEN": "dummy-credential"},
                         opener=open_request) == providers.Reply('{"suggestions":[]}', "example-v2", ENDPOINT)


@pytest.mark.parametrize("endpoint", [
    "http://model.example.org/v1", "https://name:secret@model.example.org",
    "https://model.example.org?key=secret", "https://model.example.org#fragment",
])
def test_refuses_noncanonical_credential_targets(endpoint):
    with pytest.raises(ValueError, match="HTTPS"):
        providers.ask("openai", "example", endpoint, "", "", key_env="TEST_TOKEN", environ={})


def test_named_databricks_profile_does_not_inherit_default_or_environment(tmp_path):
    config = tmp_path / "profiles"
    config.write_text("[DEFAULT]\nhost = https://other.example.org\ntoken = not-the-profile-token\n"
                      "[workspace]\nhost = https://workspace.example.org\n", encoding="utf-8")
    environment = {"DATABRICKS_CONFIG_FILE": str(config), "DATABRICKS_HOST": "https://other.example.org"}
    endpoint = "https://workspace.example.org/serving-endpoints/example/invocations"

    def run(args, **kwargs):
        assert args == ["databricks", "auth", "token", "--profile", "workspace"]
        assert kwargs["env"] == {"DATABRICKS_CONFIG_FILE": str(config)}
        return subprocess.CompletedProcess(args, 0, '{"access_token":"profile-token"}')

    assert providers.databricks_profile("workspace", "example", endpoint, environment, run) == "profile-token"
    with pytest.raises(ValueError, match="differs from the selected"):
        providers.databricks_profile("workspace", "example", ENDPOINT, environment, run)


def test_refuses_redirect_and_hides_provider_error_body(monkeypatch):
    def reject_target(request, timeout):
        raise HTTPError(request.full_url, 307, "secret-reason", {}, BytesIO(b"secret-body"))

    def opener(handler):
        assert isinstance(handler, providers.NoRedirect)
        assert handler.redirect_request(None, None, 307, None, {}, "https://other.example.org") is None
        return type("Opener", (), {"open": staticmethod(reject_target)})()

    monkeypatch.setattr(providers, "build_opener", opener)
    with pytest.raises(ValueError, match=r"^The provider request failed with HTTP 307\.$"):
        providers.ask("openai", "example", ENDPOINT, "", "", key_env="TEST_TOKEN",
                      environ={"TEST_TOKEN": "dummy-credential"})


def test_refuses_truncated_responses():
    with pytest.raises(ValueError, match="did not finish"):
        providers.response_text("openai", {"choices": [{"finish_reason": "length"}]}, ENDPOINT)
