"""Send one approved intake prompt to a configured model endpoint."""

import configparser
from dataclasses import dataclass
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener

PROVIDERS = {"anthropic", "databricks", "openai"}
MAX_REPLY_BYTES = 16 * 1024 * 1024


@dataclass(frozen=True)
class Reply:
    text: str
    model_version: str
    endpoint: str


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def endpoint_url(endpoint):
    try:
        parts = urlsplit(endpoint)
        port = parts.port
    except ValueError:
        raise ValueError("Set the approved provider endpoint to an HTTPS address.") from None
    if (parts.scheme != "https" or not parts.hostname or parts.username is not None
            or parts.password is not None or "?" in endpoint or "#" in endpoint or port == 0
            or any(char.isspace() or ord(char) < 32 for char in endpoint)):
        raise ValueError("Set the approved provider endpoint to HTTPS without credentials, a query or a fragment.")
    return endpoint


def credential(value):
    if not isinstance(value, str) or not value or not re.fullmatch(r"[!-~]+", value):
        raise ValueError("The provider credential is absent or cannot be used in a request header.")
    return value


def databricks_profile(profile, model, endpoint, environ, run):
    config = Path(environ.get("DATABRICKS_CONFIG_FILE") or Path.home() / ".databrickscfg").expanduser()
    profiles = configparser.ConfigParser(interpolation=None, default_section="")
    try:
        profiles.read_string(config.read_text(encoding="utf-8"))
    except (OSError, ValueError, configparser.Error):
        raise ValueError("The Databricks profiles cannot be read.") from None
    if not profiles.has_section(profile):
        raise ValueError("The selected Databricks profile does not exist.")
    host = profiles[profile].get("host", "").rstrip("/")
    if not host or urlsplit(endpoint_url(host)).path:
        raise ValueError("The Databricks profile needs an HTTPS workspace origin.")
    if endpoint != f"{host}/serving-endpoints/{model}/invocations":
        raise ValueError("The approved endpoint differs from the selected Databricks workspace and model.")
    token = profiles[profile].get("token")
    if token:
        return credential(token)
    cli_env = {key: value for key, value in environ.items() if not key.startswith("DATABRICKS_")}
    cli_env["DATABRICKS_CONFIG_FILE"] = str(config)
    try:
        result = run(["databricks", "auth", "token", "--profile", profile],
                     env=cli_env, capture_output=True, text=True, timeout=120)
        data = json.loads(result.stdout) if result.returncode == 0 else None
    except (OSError, ValueError, subprocess.TimeoutExpired):
        data = None
    if not isinstance(data, dict):
        raise ValueError("Databricks did not return a token for the selected profile.")
    return credential(data.get("access_token"))


def response_text(provider, data, endpoint):
    if not isinstance(data, dict):
        raise ValueError("The provider response must be a JSON object.")
    if provider == "anthropic":
        if data.get("stop_reason") not in {"end_turn", "stop_sequence"}:
            raise ValueError("The provider did not finish a text response.")
        content = data.get("content")
    else:
        choices = data.get("choices")
        choice = choices[0] if isinstance(choices, list) and choices else None
        if not isinstance(choice, dict) or choice.get("finish_reason") != "stop":
            raise ValueError("The provider did not finish a text response.")
        message = choice.get("message")
        content = message.get("content") if isinstance(message, dict) and not message.get("refusal") else None
    if isinstance(content, list):
        content = "".join(part["text"] for part in content if isinstance(part, dict) and part.get("type") == "text"
                          and isinstance(part.get("text"), str))
    if not isinstance(content, str) or not content.strip():
        raise ValueError("The provider returned no text.")
    version = data.get("model")
    return Reply(content, version if isinstance(version, str) else "", endpoint)


def ask(provider, model, endpoint, system, user, *, key_env="", profile="", max_tokens=4096,
        timeout=120, environ=None, run=subprocess.run, opener=None):
    """Send a bounded request and return the complete text with its reported model."""
    if provider not in PROVIDERS or not isinstance(model, str) or not model.strip():
        raise ValueError("Choose a supported provider and model.")
    if type(max_tokens) is not int or max_tokens <= 0:
        raise ValueError("The provider response token limit must be a positive integer.")
    endpoint_url(endpoint)
    environ = os.environ if environ is None else environ
    if provider == "databricks" and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,99}", model):
        raise ValueError("Use a Databricks serving endpoint name as the model.")
    if profile:
        if provider != "databricks" or key_env or profile.startswith("-"):
            raise ValueError("Use a named Databricks profile or an environment variable for the credential.")
        token = databricks_profile(profile, model, endpoint, environ, run)
    else:
        if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key_env):
            raise ValueError("Name the environment variable that contains the provider credential.")
        token = credential(environ.get(key_env))

    headers = {"Content-Type": "application/json"}
    messages = [{"role": "user", "content": user}]
    if provider == "anthropic":
        headers.update({"x-api-key": token, "anthropic-version": "2023-06-01"})
        payload = {"model": model, "system": system, "messages": messages, "max_tokens": max_tokens}
    else:
        headers["Authorization"] = f"Bearer {token}"
        messages.insert(0, {"role": "system", "content": system})
        payload = ({"model": model, "max_completion_tokens": max_tokens, "messages": messages}
                   if provider == "openai" else {"max_tokens": max_tokens, "messages": messages})
    request = Request(endpoint, data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                      headers=headers, method="POST")
    open_request = opener if opener is not None else build_opener(NoRedirect()).open
    try:
        with open_request(request, timeout=timeout) as response:
            raw = response.read(MAX_REPLY_BYTES + 1)
    except HTTPError as error:
        error.close()
        raise ValueError(f"The provider request failed with HTTP {error.code}.") from None
    except (OSError, http.client.HTTPException):
        raise ValueError("The provider request could not be completed.") from None
    if len(raw) > MAX_REPLY_BYTES:
        raise ValueError("The provider response exceeded the byte limit.")
    try:
        data = json.loads(raw)
    except (UnicodeError, ValueError):
        raise ValueError("The provider response was not JSON.") from None
    return response_text(provider, data, endpoint)
