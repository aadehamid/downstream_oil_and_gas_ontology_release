"""Exercise signed domain activation without modifying the input settings."""

import json
import subprocess
import sys
import tomllib

import pytest

from ds_business_process.intake import answers, catalogue, classification, domain_activation, render_pack
from ds_business_process.intake.__main__ import main as intake_main


SETTINGS = b"""# Operator settings
[other]
untouched = "Keep this value."

[[list.domains]] # Keep this header
id = "customer"
label = "Customer"
description = "Earlier scope." # Keep this comment
active = false # Review
"""


def request(label="Customer"):
    return {"form": "domain-activation", "answers": {"D1": label, "D2": "Customer accounts and agreed contracts."}}


@pytest.mark.parametrize("label", ["Customer", "customer", "Customer contracts"])
def test_stage_and_compare_preserve_comments_and_unrelated_settings(label):
    result = domain_activation.stage(SETTINGS, request(label))
    settings = tomllib.loads(result.decode())
    assert settings["other"] == {"untouched": "Keep this value."}
    assert b"# Keep this header" in result and b"# Keep this comment" in result and b"# Review" in result
    activation, = domain_activation.compare(SETTINGS, result)
    assert activation == {"id": "customer-contracts" if label == "Customer contracts" else "customer",
                          "label": "Customer contracts" if label == "Customer contracts" else "Customer",
                          "description": "Customer accounts and agreed contracts.", "active": True}
    with pytest.raises(ValueError, match="already active"):
        domain_activation.stage(result, request(label))


@pytest.mark.parametrize("altered", [
    SETTINGS.replace(b"Keep this value", b"Changed another setting"),
    SETTINGS.replace(b'\nid = "customer"', b'\nid = "renamed"'),
    SETTINGS.replace(b'label = "Customer"', b'label = "Changed label"'),
    SETTINGS.replace(b'active = false', b'active = true').replace(b'label = "Customer"', b'label = "Changed label"'),
])
def test_compare_refuses_unrelated_or_non_activation_edits(altered):
    with pytest.raises(ValueError):
        domain_activation.compare(SETTINGS, altered)


def test_compare_only_needs_standard_library(tmp_path):
    old, new = tmp_path / "before.toml", tmp_path / "after.toml"
    old.write_bytes(SETTINGS)
    new.write_bytes(SETTINGS.replace(b"active = false", b"active = true"))
    result = subprocess.run([sys.executable, "-S", "-m", "ds_business_process.intake",
                             "compare-domain-settings", str(old), str(new)],
                            cwd=render_pack.HERE.parents[1], capture_output=True, text=True, check=True)
    assert json.loads(result.stdout)["activations"][0]["id"] == "customer"


@pytest.mark.parametrize("question", ["D1", "D2"])
def test_staging_refuses_blank_name_or_description(question):
    form = request()
    form["answers"][question] = "   "
    with pytest.raises(ValueError, match="needs one domain name and its description|needs a nonblank"):
        domain_activation.stage(SETTINGS, form)


def test_check_stages_only_a_complete_signed_domain_request(tmp_path, monkeypatch, capsys):
    default = render_pack.HERE / "settings.toml"
    settings = tmp_path / "operator.toml"
    settings.write_bytes(default.read_bytes())
    cat = classification.apply(catalogue.load(render_pack.HERE))
    sample = answers.read_json(render_pack.HERE / "examples/customer.domain-activation.json")
    listed_domain, = sample.answers["D7"]
    data = {"release": cat.release, "commit": "a" * 40, "packageIndexSha256": "b" * 64,
            "versions": {"core": "1.0.0"}, "lists": {name: [] for name in cat.ontology_lists}}
    data["lists"]["business-areas"] = [{"id": listed_domain, "label": "Marketing"}]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: data)
    source = tmp_path / "bundle"
    source.mkdir()
    index = source / "index.json"
    pack = tmp_path / "intake"
    args = ["--source", str(source), "--index", str(index), "--settings", str(settings)]
    intake_main(["build", *args, "--out", str(pack)])
    assert (pack / "settings.toml").is_file()
    form = tmp_path / "request.json"
    original = settings.read_bytes()
    form.write_text(answers.dumps(sample), encoding="utf-8")
    updated = tmp_path / "updated.toml"
    command = ["check", str(form), *args, "--pack", str(pack), "--stage-domain-settings"]
    assert intake_main([*command, str(updated)]) == 0
    assert "Saved the staged domain settings" in capsys.readouterr().out
    saved = updated.read_bytes()
    assert domain_activation.compare(original, saved)[0]["id"] == "customer"
    assert settings.read_bytes() == original
    with pytest.raises(SystemExit) as clobber:
        intake_main([*command, str(updated)])
    assert clobber.value.code == 2 and updated.read_bytes() == saved
    signature = dict(sample.sign_offs["domain-owner"])
    sample.sign_offs["domain-owner"]["date"] = "last week"
    form.write_text(answers.dumps(sample), encoding="utf-8")
    malformed = tmp_path / "malformed.toml"
    with pytest.raises(SystemExit) as invalid:
        intake_main([*command, str(malformed)])
    assert invalid.value.code == 2 and not malformed.exists()
    assert "date in YYYY-MM-DD" in capsys.readouterr().err
    sample.sign_offs["domain-owner"] = signature
    sample.sign_offs.pop("domain-owner")
    form.write_text(answers.dumps(sample), encoding="utf-8")
    unsigned = tmp_path / "unsigned.toml"
    assert intake_main([*command, str(unsigned)]) == 1
    assert not unsigned.exists()
