"""Check RDF deltas prepared for review from signed measure term-change forms."""

from hashlib import sha256
import json
from shutil import copyfile
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

from ds_business_process.intake import approval, answers, catalogue, classification, picklist_settings, render_pack, term_change
from ds_business_process.intake.__main__ import main as intake_main
from ds_business_process.intake.build_picklists import DS


MEASURE = DS["measure/DSBP-M-000101"]
MEASURED = DS["process/DSBP-P-000101"]
INFORMED = DS["process/DSBP-P-000102"]
ANOTHER = DS["process/DSBP-P-000103"]
PUBLIC = URIRef("https://example.com/public-measure-method")
SUPERSEDED = URIRef("https://example.com/superseded-measure-method")
ALSO_SUPERSEDED = URIRef("https://example.com/previous-measure-method")


@pytest.fixture
def package(tmp_path, monkeypatch):
    source = tmp_path / "bundle"
    source.mkdir()
    graph_path = source / "kpi.ttl"
    graph = Graph()
    graph.add((MEASURE, RDF.type, DS.MeasureDefinition))
    graph.add((MEASURE, SKOS.prefLabel, Literal("Original label", lang="en")))
    graph.add((MEASURE, SKOS.definition, Literal("Original definition", lang="en")))
    graph.add((MEASURE, SKOS.altLabel, Literal("Former alias", lang="en")))
    graph.add((MEASURE, DS.isMeasureOf, MEASURED))
    graph.add((MEASURE, DS.informsProcess, INFORMED))
    graph.add((MEASURE, DCTERMS.source, SUPERSEDED))
    graph.add((SUPERSEDED, RDF.type, DCTERMS.BibliographicResource))
    graph.add((MEASURE, DCTERMS.source, ALSO_SUPERSEDED))
    graph.add((ALSO_SUPERSEDED, RDF.type, DCTERMS.BibliographicResource))
    graph.add((PUBLIC, RDF.type, DCTERMS.BibliographicResource))
    graph.add((PUBLIC, DCTERMS.title, Literal("Synthetic public method fixture")))
    graph.add((PUBLIC, DCTERMS.publisher, Literal("Example publication")))
    graph.add((PUBLIC, DCTERMS.hasVersion, Literal("Example edition 1")))
    graph.add((PUBLIC, DS.accessDate, Literal("2026-12-07")))
    graph.serialize(graph_path, format="turtle")
    digest = sha256(graph_path.read_bytes()).hexdigest()
    cat = classification.apply(catalogue.load(render_pack.HERE))
    data = {
        "release": cat.release, "commit": "a" * 40, "packageIndexSha256": "b" * 64,
        "inputs": [{"module": "kpi", "path": graph_path.name, "sha256": digest}],
        "versions": {"kpi": "1.0.0"},
        "lists": {name: [] for name in cat.ontology_lists},
    }
    data["lists"]["measures"] = [
        {"id": str(MEASURE), "label": "Original label", "definition": "Original definition",
         "other_names": ["Former alias"], "process": str(MEASURED), "informs": [str(INFORMED)]},
    ]
    data["lists"]["processes"] = [
        {"id": str(iri), "label": label, "level": 2, "structural_anchor": False}
        for iri, label in ((MEASURED, "Measured process"), (INFORMED, "Informed process"), (ANOTHER, "Another process"))
    ]
    monkeypatch.setattr(render_pack.build_picklists, "build", lambda *args, **kwargs: data)
    pack = tmp_path / "intake"
    index = source / "package-index.json"
    pack.mkdir()
    for filename in ("catalogue.toml", "settings.toml"):
        copyfile(render_pack.HERE / filename, pack / filename)
    (pack / picklist_settings.FILE).write_bytes(picklist_settings.dumps(data).encode("utf-8"))
    return cat, data, source, ["--source", str(source), "--pack", str(pack), "--index", str(index)]


def filled(**requested):
    return answers.Intake(
        form="term-change", answers={"T1": str(MEASURE), "T8": "yes", **requested},
        sign_offs={role: {"name": "Fictional reviewer", "date": "2026-12-07"}
                   for role in ("data-owner", "architect")},
    )


def test_cli_plans_and_verifies_actual_removed_and_added_rdf(tmp_path, capsys, package):
    cat, data, source, options = package
    request = filled(T2="Former alias", T3="Updated definition", T4=["@Accepted alias"],
                     T5=["Former alias"], T6=[str(ANOTHER)], T7=[str(INFORMED)], T8="no",
                     T9=str(PUBLIC), T10="Section 2. The text specifies the counted population.", T11=[str(SUPERSEDED), str(ALSO_SUPERSEDED)])
    request.sign_offs["ontology-owner"] = {"name": "Fictional owner", "date": "2026-12-07"}
    form = tmp_path / "form.json"
    form.write_text(answers.dumps(request), encoding="utf-8")
    output = tmp_path / "proposal.json"
    source_file = source / "kpi.ttl"
    original = source_file.read_bytes()
    assert intake_main(["check", str(form), *options, "--propose-term-change", str(output)]) == 0
    saved = output.read_bytes()
    plan = json.loads(saved)["proposal"]
    assert plan["subject"] == str(MEASURE)
    assert plan["route"] == "major"
    assert plan["moduleGraphSha256"] == sha256(original).hexdigest()
    assert set(plan["signOffStatements"]) == {"data-owner", "architect", "ontology-owner"}
    assert plan["changes"] == [
        {"predicate": str(SKOS.prefLabel), "remove": ['"Original label"@en'], "add": ['"Former alias"@en']},
        {"predicate": str(SKOS.definition), "remove": ['"Original definition"@en'], "add": ['"Updated definition"@en']},
        {"predicate": str(DCTERMS.source), "remove": [ALSO_SUPERSEDED.n3(), SUPERSEDED.n3()], "add": [PUBLIC.n3()]},
        {"predicate": str(SKOS.altLabel), "remove": ['"Former alias"@en'], "add": ['"@Accepted alias"@en']},
        {"predicate": str(DS.informsProcess), "remove": [URIRef(INFORMED).n3()], "add": [URIRef(ANOTHER).n3()]},
    ]
    assert plan["definitionEvidence"] == {"source": str(PUBLIC), "locator": request.answers["T10"],
                                          "superseded": [str(ALSO_SUPERSEDED), str(SUPERSEDED)]}
    verify = ["check", str(form), *options, "--verify-term-change", str(output)]
    assert intake_main(verify) == 0
    record = tmp_path / "approval.json"
    signed = approvals(saved, major=True)
    record.write_text(json.dumps(signed), encoding="utf-8")
    assert intake_main([*verify, "--approval", str(record)]) == 0
    assert "Approval record DSBP-DEC-9999 matches" in capsys.readouterr().out
    signed["signatures"].pop("ontology-owner")
    record.write_text(json.dumps(signed), encoding="utf-8")
    with pytest.raises(SystemExit) as incomplete:
        intake_main([*verify, "--approval", str(record)])
    assert incomplete.value.code == 2
    assert "ontology-owner" in capsys.readouterr().err
    assert source_file.read_bytes() == original

    request.answers["T2"] = "Different approved label"
    form.write_text(answers.dumps(request), encoding="utf-8")
    with pytest.raises(SystemExit) as changed:
        intake_main(verify)
    assert changed.value.code == 2
    assert "differs from the saved term change plan" in capsys.readouterr().err
    assert output.read_bytes() == saved

    source_file.write_bytes(original + b"\n# The selected graph changed.\n")
    with pytest.raises(SystemExit) as stale:
        intake_main(verify)
    assert stale.value.code == 2
    assert "selected graph changed" in capsys.readouterr().err


@pytest.mark.parametrize(("compatibility", "expected"), [("yes", "patch"), ("no", "major"), ("not-sure", "major")])
def test_compatibility_sets_route_and_major_needs_owner(tmp_path, capsys, package, compatibility, expected):
    _, _, _, options = package
    form = tmp_path / "form.json"
    output = tmp_path / "proposal.json"
    request = filled(T2="Updated label", T8=compatibility)
    form.write_text(answers.dumps(request), encoding="utf-8")
    command = ["check", str(form), *options, "--propose-term-change", str(output)]
    if expected == "major":
        assert intake_main(command) == 1
        assert not output.exists()
        assert "has not signed" in capsys.readouterr().out
        request.sign_offs["ontology-owner"] = {"name": "Fictional ontology owner", "date": "2026-12-07"}
        form.write_text(answers.dumps(request), encoding="utf-8")
    assert intake_main(command) == 0
    proposal = json.loads(output.read_bytes())["proposal"]
    assert proposal["route"] == expected
    assert ("ontology-owner" in proposal["signOffStatements"]) == (expected == "major")


def test_plan_refuses_to_remove_an_rdf_literal_missing_from_graph(package):
    cat, data, source, _ = package
    with pytest.raises(ValueError, match="do not match the selected KPI graph"):
        term_change.build(source, cat, data, filled(T5=["Not an alias"]))


@pytest.mark.parametrize(("fields", "message"), [
    ({"T2": "Original label"}, "repeats the current value"),
    ({"T3": "Original definition", "T4": ["A new alias"]}, "repeats the current value"),
    ({"T2": "Former alias"}, "also occurs as an alias"),
    ({"T4": ["Original label"]}, "also occurs as an alias"),
    ({"T7": [str(INFORMED)]}, "changes an existing answer"),
    ({"T7": [str(INFORMED)], "T8": "no"}, "Ontology Owner sign-off"),
    ({"T2": "Revised label", "T8": ""}, "requires one measure and a compatibility answer"),
])
def test_plan_checks_its_own_graph_and_signoff_preconditions(package, fields, message):
    cat, data, source, _ = package
    with pytest.raises(ValueError, match=message):
        term_change.build(source, cat, data, filled(**fields))


def test_command_refuses_two_output_actions(tmp_path, capsys, package):
    _, _, _, options = package
    with pytest.raises(SystemExit) as incompatible:
        intake_main(["check", str(tmp_path / "form.json"), *options,
                     "--checked-request", str(tmp_path / "request.json"),
                     "--verify-term-change", str(tmp_path / "plan.json")])
    assert incompatible.value.code == 2
    assert "not allowed with argument" in capsys.readouterr().err


def approvals(plan_bytes, *, major=False, preview=False):
    roles = ("data-owner", "architect", "ontology-owner") if major else ("data-owner", "architect")
    return {
        "format": 2,
        "scope": "rehearsal" if preview else "reference",
        "outcome": "approved",
        "proposalSha256": sha256(plan_bytes).hexdigest(),
        "decision": "TRAINING-1" if preview else "DSBP-DEC-9999",
        "signatures": {role: {"name": "Fictional reviewer", "date": "2026-12-07", "words": "Approved for this test."}
                       for role in roles},
    }


@pytest.mark.parametrize(("field", "value", "message"), [
    ("scope", "reference", "rehearsal scope"),
    ("outcome", "deferred", "does not approve"),
    ("outcome", "rejected", "does not approve"),
    ("proposalSha256", "0" * 64, "different term change plan"),
    ("decision", "DSBP-DEC-9999", "training decision ID"),
    ("format", True, "needs format 2"),
    ("format", 1, "needs format 2"),
    ("signatures", {}, "sign-off roles"),
])
def test_approval_record_refuses_changed_identity(field, value, message):
    plan = b'{"proposal":"example"}'
    record = approvals(plan, preview=True)
    assert approval.verify(json.dumps(record), plan, preview=True, route="minor", signoff_roles={"data-owner", "architect"}) == "TRAINING-1"
    record[field] = value
    with pytest.raises(ValueError, match=message):
        approval.verify(json.dumps(record), plan, preview=True, route="minor", signoff_roles={"data-owner", "architect"})


@pytest.mark.parametrize(("key", "value", "message"), [
    ("date", "2026-02-30", "date in YYYY-MM-DD"),
    ("date", "20261207", "date in YYYY-MM-DD"),
    ("words", " ", "exact approval words"),
    ("name", "Fictional\nreviewer", "signer name contains a line break"),
    ("name", "Fictional\u2028reviewer", "signer name contains a line break"),
    ("name", "Fictional\u2029reviewer", "signer name contains a line break"),
    ("name", "Fictional\x00reviewer", "signer name contains a line break"),
])
def test_approval_rejects_invalid_signer_detail(key, value, message):
    plan = b'{"proposal":"example"}'
    record = approvals(plan)
    record["signatures"]["architect"][key] = value
    with pytest.raises(ValueError, match=message):
        approval.verify(json.dumps(record), plan, preview=False, route="patch", signoff_roles={"data-owner", "architect"})


def test_form_signoff_rejects_a_line_break_and_preserves_a_valid_unicode_name():
    names = {"sign_offs": {"architect": {"name": "Éloïse O’Connor", "date": "2026-12-07"}}}
    approval.require_signed_form(names, ("architect",))
    assert names["sign_offs"]["architect"]["name"] == "Éloïse O’Connor"
    names["sign_offs"]["architect"]["name"] = "Éloïse\u2028O’Connor"
    with pytest.raises(ValueError, match="sign-off signer name contains a line break"):
        approval.require_signed_form(names, ("architect",))


def test_approval_rejects_duplicate_fields():
    with pytest.raises(ValueError, match="repeats a JSON field"):
        approval.verify(b'{"decision":"TRAINING-1","decision":"TRAINING-2"}', b"", preview=True, route="patch", signoff_roles={"data-owner", "architect"})


def test_removing_an_alias_is_minor_and_keeps_optional_approval_roles(package):
    cat, data, source, _ = package
    request = filled(T5=["Former alias"])
    request.sign_offs["ontology-owner"] = {"name": "Fictional optional reviewer", "date": "2026-12-07"}
    plan = term_change.build(source, cat, data, request)
    assert plan["route"] == "minor"
    assert set(plan["signOffStatements"]) == {"data-owner", "architect", "ontology-owner"}
    content = json.dumps(plan).encode()
    record = approvals(content, major=True)
    assert approval.verify(json.dumps(record), content, preview=False, route=plan["route"],
                           signoff_roles=plan["signOffStatements"]) == "DSBP-DEC-9999"
    record["signatures"].pop("ontology-owner")
    with pytest.raises(ValueError, match="must match the plan's sign-off roles"):
        approval.verify(json.dumps(record), content, preview=False, route=plan["route"],
                        signoff_roles=plan["signOffStatements"])


@pytest.mark.parametrize("other", [[], ["--propose-term-change", "new-plan.json"]])
def test_approval_requires_saved_plan_verification(tmp_path, capsys, package, other):
    _, _, _, options = package
    with pytest.raises(SystemExit) as wrong:
        intake_main(["check", str(tmp_path / "form.json"), *options, *other, "--approval", "approval.json"])
    assert wrong.value.code == 2
    assert "--approval requires --verify-term-change" in capsys.readouterr().err


def test_retain_approval_requires_an_exact_verified_plan_and_writes_once(tmp_path, capsys, package):
    _, _, source, options = package
    form = tmp_path / "form.json"
    form.write_text(answers.dumps(filled(T2="Updated label")), encoding="utf-8")
    plan = tmp_path / "proposal.json"
    args = ["check", str(form), *options]
    assert intake_main([*args, "--propose-term-change", str(plan)]) == 0
    plan_bytes = plan.read_bytes()

    approval_file = tmp_path / "signed.json"
    record = approvals(plan_bytes)
    record["signatures"]["architect"]["name"] = "Éloïse O’Connor"
    record["signatures"]["architect"]["words"] = "Approved for this exercise.\nRetain these exact words."
    signed_bytes = (json.dumps(record, ensure_ascii=False, indent=3) + "\n").encode()
    approval_file.write_bytes(signed_bytes)
    verify = [*args, "--verify-term-change", str(plan), "--approval", str(approval_file)]
    retained = tmp_path / "retained.json"

    index = source / "package-index.json"
    pack = source.parent / "intake"
    checkout_input = render_pack.HERE / "catalogue.toml"
    for protected in (form, plan, approval_file, index, checkout_input,
                      source / "retained.json", pack / "retained.json"):
        with pytest.raises(SystemExit) as refused:
            intake_main([*verify, "--retain-approval", str(protected)])
        assert refused.value.code == 2
        assert "protected input" in capsys.readouterr().err
    assert not (source / "retained.json").exists()
    assert not (pack / "retained.json").exists()

    with pytest.raises(SystemExit) as combined:
        intake_main([*verify, "--retain-approval", str(retained), "--stage-source-patch", str(tmp_path / "change.patch")])
    assert combined.value.code == 2
    assert "separate command" in capsys.readouterr().err
    assert not retained.exists()

    assert intake_main([*verify, "--retain-approval", str(retained)]) == 0
    assert "Saved the verified approval record" in capsys.readouterr().out
    assert retained.read_bytes() == signed_bytes
    with pytest.raises(SystemExit) as existing:
        intake_main([*verify, "--retain-approval", str(retained)])
    assert existing.value.code == 2
    assert "already exists" in capsys.readouterr().err
    assert retained.read_bytes() == signed_bytes

    unused = tmp_path / "unused.json"
    plan.write_bytes(plan_bytes + b"\n")
    with pytest.raises(SystemExit) as changed:
        intake_main([*verify, "--retain-approval", str(unused)])
    assert changed.value.code == 2
    assert "differs from the saved term change plan" in capsys.readouterr().err
    assert not unused.exists()
    assert approval_file.read_bytes() == signed_bytes

    deferred = tmp_path / "deferred.json"
    deferred.write_text(json.dumps({**record, "outcome": "deferred"}), encoding="utf-8")
    plan.write_bytes(plan_bytes)
    with pytest.raises(SystemExit) as rejected:
        intake_main([*verify[:-2], "--approval", str(deferred), "--retain-approval", str(unused)])
    assert rejected.value.code == 2
    assert "does not approve" in capsys.readouterr().err
    assert not unused.exists()

    with pytest.raises(SystemExit) as unsigned:
        intake_main([*verify[:-2], "--retain-approval", str(unused)])
    assert unsigned.value.code == 2
    assert "--retain-approval requires --approval" in capsys.readouterr().err
    assert not unused.exists()


@pytest.mark.parametrize(("selector", "kind", "route", "roles", "extra"), [
    ("--verify-term-change", "measure-term-change", "patch", {"data-owner", "architect"}, ()),
    ("--verify-new-measure", "new-measure", "minor", {"data-owner", "architect", "domain-confirmation"},
     ("--authoring", "facts.json")),
    ("--verify-core-process-map", "core-process-addition", "minor", {"global-process-owner", "architect"}, ()),
    ("--verify-new-vocabulary", "new-vocabulary", "major", approval.NEW_MODULE_ROLES,
     ("--vocabulary-evidence", "evidence.json")),
    ("--verify-reference-table", "new-reference-table", "major", approval.NEW_MODULE_ROLES,
     ("--reference-table-evidence", "evidence.json")),
    ("--verify-module-draft", "new-drafted-module", "major", approval.NEW_MODULE_ROLES,
     ("--draft-folder", "draft", "--draft-check", "check.json", "--draft-review", "review.json")),
])
def test_each_approval_plan_route_reaches_the_retention_write(
    tmp_path, monkeypatch, capsys, package, selector, kind, route, roles, extra
):
    from ds_business_process.intake import check_answers

    _, _, _, options = package
    document = {"selection": {"preview": True}, "proposal": {
        "kind": kind, "route": route, "signOffStatements": {role: "Training approval." for role in roles},
    }}
    report = SimpleNamespace(text=lambda: "Complete request.\n", complete=True)
    monkeypatch.setattr(check_answers, "check_request", lambda *args, **kwargs: (report, document))
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    record = approvals(plan.read_bytes(), preview=True)
    record["signatures"] = {role: {"name": "Fictional signer", "date": "2026-12-07", "words": "Training approval."}
                            for role in roles}
    signed = tmp_path / "approval.json"
    signed.write_text(json.dumps(record), encoding="utf-8")
    retained = tmp_path / "retained.json"
    assert intake_main(["check", str(tmp_path / "form.json"), *options, "--preview", selector, str(plan), *extra,
                        "--approval", str(signed), "--retain-approval", str(retained)]) == 0
    assert "Saved the verified approval record TRAINING-1" in capsys.readouterr().out
    assert retained.read_bytes() == signed.read_bytes()


@pytest.fixture
def suggestion_term_change(tmp_path, package):
    cat, _, _, options = package
    form = tmp_path / "form.json"
    request = filled(T2="Reviewed label")
    request.catalogue_version = cat.version
    form.write_text(answers.dumps(request), encoding="utf-8")
    evidence = tmp_path / "operator-evidence.json"
    data = {
        "format": 1, "form": request.form, "provider": "by-hand", "assistant": "Private assistant",
        "model": "", "model_version": "", "endpoint": "", "approved_by": "Private provider approver",
        "approved_on": "2026-12-01", "asked_on": "2026-12-07", "prompt_sha256": "a" * 64,
        "output_sha256": "b" * 64, "skills": [{"path": "ontology/SKILL.md", "sha256": "c" * 64}],
        "suggestions": [{"question": "T2", "current": "Earlier label", "suggested": "Reviewed label",
                         "answer": "Reviewed label", "reason": "Private explanation", "accepted": True}],
    }
    evidence.write_text(json.dumps(data), encoding="utf-8")
    return form, evidence, ["check", str(form), *options], ["--suggestion-evidence", str(evidence)]


def test_bind_suggestion_evidence_to_an_approved_term_change(tmp_path, capsys, package, suggestion_term_change):
    form, evidence, args, bind = suggestion_term_change
    _, _, source, _ = package
    original = evidence.read_bytes()
    plan = tmp_path / "plan.json"
    assert intake_main([*args, *bind, "--propose-term-change", str(plan)]) == 0
    plan_bytes = plan.read_bytes()
    unbound = tmp_path / "without-suggestions.json"
    assert intake_main([*args, "--propose-term-change", str(unbound)]) == 0
    assert json.loads(plan_bytes)["request"] == json.loads(unbound.read_bytes())["request"]
    summary = json.loads(plan_bytes)["suggestionEvidence"]
    assert summary["evidenceSha256"] == sha256(original).hexdigest()
    assert summary["formSha256"] == sha256(form.read_bytes()).hexdigest()
    assert summary["suggestions"] == [{"question": "T2", "accepted": True, "kept": True}]
    assert b"Private" not in plan_bytes

    signed = tmp_path / "approval.json"
    signed.write_text(json.dumps(approvals(plan_bytes)), encoding="utf-8")
    verify = [*args, "--verify-term-change", str(plan), "--approval", str(signed)]
    assert intake_main([*verify, *bind]) == 0
    assert "Approval record DSBP-DEC-9999 matches" in capsys.readouterr().out
    retained = tmp_path / "retained-approval.json"
    assert intake_main([*verify, *bind, "--retain-approval", str(retained)]) == 0
    assert retained.read_bytes() == signed.read_bytes()

    with pytest.raises(SystemExit) as absent:
        intake_main(verify)
    assert absent.value.code == 2
    assert "differs from the saved term change plan" in capsys.readouterr().err

    with pytest.raises(SystemExit) as protected:
        intake_main([*verify, *bind, "--retain-approval", str(evidence)])
    assert protected.value.code == 2
    assert "protected input" in capsys.readouterr().err
    assert evidence.read_bytes() == original

    evidence.write_bytes(original + b"\n")
    with pytest.raises(SystemExit) as edited:
        intake_main([*verify, *bind])
    assert edited.value.code == 2
    assert "differs from the saved term change plan" in capsys.readouterr().err
    assert not list(source.glob("approval*"))


def test_suggestion_evidence_cannot_be_replaced_through_a_link(tmp_path, capsys, suggestion_term_change, make_symlink):
    _, evidence, args, bind = suggestion_term_change
    original = evidence.read_bytes()
    alias = tmp_path / "evidence-alias.json"
    make_symlink(alias, evidence)
    with pytest.raises(SystemExit) as aliased:
        intake_main([*args, *bind, "--propose-term-change", str(alias)])
    assert aliased.value.code == 2
    assert "protected input" in capsys.readouterr().err
    assert alias.is_symlink() and evidence.read_bytes() == original


@pytest.mark.parametrize(("selector", "output", "kind", "extra"), [
    ("--verify-term-change", "--retain-approval", "measure-term-change", ()),
    ("--verify-term-change", "--stage-source-patch", "measure-term-change", ()),
    ("--verify-new-vocabulary", "--stage-vocabulary-source", "new-vocabulary", ("--vocabulary-evidence", "vocab.json")),
    ("--verify-new-vocabulary", "--stage-vocabulary-registration", "new-vocabulary", ("--vocabulary-evidence", "vocab.json")),
    ("--verify-reference-table", "--stage-reference-table-source", "new-reference-table", ("--reference-table-evidence", "table.json")),
    ("--verify-reference-table", "--stage-reference-table-registration", "new-reference-table", ("--reference-table-evidence", "table.json")),
    ("--verify-module-draft", "--stage-module-draft-registration", "new-drafted-module",
     ("--draft-folder", "draft", "--draft-check", "check.json", "--draft-review", "review.json")),
    ("--verify-module-draft", "--rehearse-module-registration", "new-drafted-module",
     ("--draft-folder", "draft", "--draft-check", "check.json", "--draft-review", "review.json")),
])
def test_approval_outputs_protect_the_suggestion_evidence_path(
    tmp_path, monkeypatch, capsys, package, selector, output, kind, extra
):
    from ds_business_process.intake import check_answers

    _, _, _, options = package
    major = kind != "measure-term-change"
    roles = approval.NEW_MODULE_ROLES if major else {"data-owner", "architect"}
    evidence = tmp_path / "suggestions.json"
    evidence_bytes = b'{"private": "operator-provided example; the plan builder is stubbed"}'
    evidence.write_bytes(evidence_bytes)
    document = {
        "selection": {"preview": True},
        "proposal": {"kind": kind, "route": "major" if major else "patch",
                     "signOffStatements": {role: "Approved." for role in roles}},
        "suggestionEvidence": {"evidenceSha256": sha256(evidence_bytes).hexdigest()},
    }
    report = SimpleNamespace(text=lambda: "Complete request.\n", complete=True)
    monkeypatch.setattr(check_answers, "check_request", lambda *args, **kwargs: (report, document))
    plan = tmp_path / "plan.json"
    plan.write_text(
        json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    signed = tmp_path / "approval.json"
    signed.write_text(json.dumps(approvals(plan.read_bytes(), major=major, preview=True)), encoding="utf-8")
    with pytest.raises(SystemExit) as refused:
        intake_main(["check", str(tmp_path / "form.json"), *options, "--preview", selector, str(plan), *extra,
                     "--approval", str(signed), "--suggestion-evidence", str(evidence), output, str(evidence)])
    assert refused.value.code == 2
    assert "Output would replace a protected input" in capsys.readouterr().err
    assert evidence.read_bytes() == evidence_bytes


@pytest.mark.parametrize(("source", "locator", "message"), [
    ("", "", "public source IRI"),
    (str(PUBLIC), "", "supporting locator"),
    ("https://example.com/unregistered", "Section 2.", "public bibliography owner"),
])
def test_definition_needs_a_registered_source_and_locator(package, source, locator, message):
    cat, data, working, _ = package
    with pytest.raises(ValueError, match=message):
        term_change.build(working, cat, data, filled(T3="Updated definition", T9=source, T10=locator))


@pytest.mark.parametrize("citation", [str(PUBLIC), "https://example.com/not-a-measure-citation"])
def test_definition_refuses_unrelated_or_new_citation_removal(package, citation):
    cat, data, working, _ = package
    request = filled(T3="Updated definition", T9=str(PUBLIC), T10="Section 2.", T11=[citation])
    with pytest.raises(ValueError, match="superseded citation must be an existing measure source"):
        term_change.build(working, cat, data, request)


@pytest.mark.parametrize(("definition", "message"), [
    ("Original definition", "repeats the current value"),
    ("", "evidence requires a revised definition"),
])
def test_definition_evidence_is_never_silently_dropped(package, definition, message):
    cat, data, working, _ = package
    request = filled(T2="Updated label", T3=definition, T9=str(PUBLIC), T10="Section 2.",
                     T11=[str(SUPERSEDED)])
    with pytest.raises(ValueError, match=message):
        term_change.build(working, cat, data, request)
