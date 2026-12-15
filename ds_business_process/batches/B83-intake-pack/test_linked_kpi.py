"""Exercise prerequisite choice resolution and the linked KPI review command."""

from hashlib import sha256
import json
from types import SimpleNamespace

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

from ds_business_process.intake import (
    answers, catalogue, checker, classification, domain_activation, linked_core, linked_kpi, render_pack,
)
from ds_business_process.intake.__main__ import main as intake_main
from ds_business_process.validation import migration_map


@pytest.fixture
def proposal_inputs():
    area = "business-areas"
    process = "processes"
    domain = "settings:domains"
    questions = {
        "1.1": {"id": "1.1", "source": area},
        "1.2": {"id": "1.2", "source": process, "levels": [1, 3]},
        "1.3": {"id": "1.3", "source": process, "levels": [4, 6], "under": "1.2"},
        "1.5": {"id": "1.5", "source": domain},
    }
    for question in questions.values():
        question["type"] = "choice"
        question["option"] = [{"id": "@not-in-list", "label": "Not in the list"}]
    inactive = [{"id": "distribution", "label": "Distribution", "active": False}]
    activated = [{"id": "distribution", "label": "Renamed distribution", "active": True}]
    before_cat = SimpleNamespace(by_id=questions, fixed_list=lambda source: inactive if source == domain else None)
    after_cat = SimpleNamespace(by_id=questions, fixed_list=lambda source: activated if source == domain else None)
    retained = {"id": "existing", "label": "Existing process", "level": 3, "parent": None}
    before = {"lists": {area: [], process: [retained]}}
    after = {"lists": {
        area: [{"id": "distribution", "label": "East region"}],
        process: [
            retained,
            {"id": "process-new", "label": "DSBP-P-999999 Plan customer’s blend", "notation": "DSBP-P-999999",
             "level": 3, "parent": None},
            {"id": "blend-step", "label": "Review specification", "level": 4, "parent": "process-new"},
            {"id": "existing-step", "label": "Review specification", "level": 4, "parent": "existing"},
        ],
    }}
    form = answers.Intake(answers={
        "1.1": "@not-in-list", "1.1.detail": "East region",
        "1.2": "@not-in-list", "1.2.detail": "PLAN  CUSTOMER'S BLEND",
        "1.3": "@not-in-list", "1.3.detail": "Review specification",
        "1.5": "distribution", "2.1": "Synthetic measure",
    })
    return before_cat, before, after_cat, after, form


def test_new_choices_follow_each_list_and_the_resolved_process(proposal_inputs):
    *_, original = proposal_inputs
    effective, links = linked_kpi.resolve(*proposal_inputs)
    assert effective.answers == {
        "1.1": "distribution", "1.2": "process-new", "1.3": "blend-step",
        "1.5": "distribution", "2.1": "Synthetic measure",
    }
    assert links[-1] == {
        "question": "1.5", "list": "settings:domains", "original": "distribution",
        "requested": "distribution", "selected": "distribution",
    }
    assert original.answers["1.2"] == "@not-in-list"
    assert original.answers["1.2.detail"] == "PLAN  CUSTOMER'S BLEND"


def test_free_text_matches_labels_and_inactive_domain_labels_retain_their_id(proposal_inputs):
    _, _, _, after, intake = proposal_inputs
    after["lists"]["business-areas"].append({"id": "another-area", "label": "Distribution"})
    intake.answers["1.1.detail"] = "Distribution"
    intake.answers["1.5"] = "Distribution (not active)"

    effective, links = linked_kpi.resolve(*proposal_inputs)

    assert effective.answers["1.1"] == "another-area"
    assert effective.answers["1.5"] == "distribution"
    assert links[-1]["original"] == "Distribution (not active)"
    assert links[-1]["selected"] == "distribution"


def test_saved_missing_labels_are_resolved_as_the_same_special_choice(proposal_inputs):
    *_, intake = proposal_inputs
    intake.answers["1.2"] = "Not in the list"
    effective, links = linked_kpi.resolve(*proposal_inputs)
    assert effective.answers["1.2"] == "process-new"
    assert links[1]["original"] == "Not in the list"


@pytest.mark.parametrize("scenario, message", [
    ("another-step", "Question 1.3.*found 2"),
    ("old-process", "Question 1.2.*found 0"),
    ("hidden-process", "Question 1.2.*found 0"),
    ("inactive-domain", "Question 1.5.*found 0"),
    ("still-inactive", "Question 1.5.*found 0"),
    ("id-as-name", "Question 1.2.*found 0"),
    ("direct-new-choice", "Question 1.2.*not available on the original form"),
])
def test_unavailable_or_ambiguous_links_are_refused(proposal_inputs, scenario, message):
    _, _, after_cat, after, intake = proposal_inputs
    if scenario == "another-step":
        row = after["lists"]["processes"][2]
        after["lists"]["processes"].append(dict(row, id="other-review"))
    elif scenario == "old-process":
        intake.answers["1.2.detail"] = "Existing process"
    elif scenario == "hidden-process":
        after["lists"]["processes"][1]["hidden"] = True
    elif scenario == "inactive-domain":
        after_cat.fixed_list = lambda source: (
            [{"id": "different", "label": "Distribution", "active": True}] if source == "settings:domains" else None
        )
    elif scenario == "still-inactive":
        after_cat.fixed_list = lambda source: (
            [{"id": "distribution", "label": "Distribution", "active": False}] if source == "settings:domains" else None
        )
    elif scenario == "id-as-name":
        intake.answers["1.2.detail"] = "process-new"
    elif scenario == "direct-new-choice":
        intake.answers["1.2"] = "process-new"
    with pytest.raises(ValueError, match=message):
        linked_kpi.resolve(*proposal_inputs)


def test_link_review_binds_both_verified_packs_and_the_original_answers(proposal_inputs, tmp_path, monkeypatch, capsys):
    old_cat, old, cat, data, intake = proposal_inputs
    old.update({"commit": "a" * 40, "packageIndexSha256": "b" * 64})
    data.update({"commit": "c" * 40, "packageIndexSha256": "d" * 64, "preview": True})
    observed = []

    def verified(source, index, pack, *, preview, settings):
        observed.append((source.name, index.name, pack.name, preview, settings))
        if source.name == "prior":
            return old_cat, old, {"settingsSha256": "e" * 64}
        return cat, data, {"settingsSha256": "f" * 64}

    def checked(used_cat, used_data, resolved):
        assert used_cat is cat and used_data is data
        assert resolved.answers["1.2"] == "process-new"
        return checker.Report(blocking=["Synthetic KPI still needs review."])

    monkeypatch.setattr(linked_kpi.check_answers, "verified_pack", verified)
    monkeypatch.setattr(linked_kpi.checker, "check", checked)
    form = tmp_path / "form.json"
    raw = answers.dumps(intake).encode("utf-8")
    form.write_bytes(raw)
    assert intake_main([
        "resolve-kpi-links", str(form), "--prior-source", "prior", "--prior-index", "before.json",
        "--prior-pack", "prior-pack", "--source", "after", "--index", "after.json", "--pack", "after-pack",
        "--preview",
    ]) == 1
    receipt = json.loads(capsys.readouterr().out)
    assert observed == [
        ("after", "after.json", "after-pack", True, None),
        ("prior", "before.json", "prior-pack", False, None),
    ]
    assert receipt["formSha256"] == sha256(raw).hexdigest()
    assert receipt["priorSelection"]["commit"] == "a" * 40
    assert receipt["selection"]["commit"] == "c" * 40
    assert receipt["complete"] is False
    assert receipt["links"][2]["selected"] == "blend-step"
    assert form.read_bytes() == raw


def test_new_measure_plan_rechecks_evidence_and_preserves_original_signed_answers(
    proposal_inputs, tmp_path, monkeypatch, capsys,
):
    from ds_business_process.intake import new_measure, source_patch

    old_cat, old, cat, data, intake = proposal_inputs
    cat.version = intake.catalogue_version = "synthetic-v1"
    cat.questions_of = lambda form: list(cat.by_id.values())
    intake.answers["7.1"] = "@no-data-yet"
    old.update({"commit": "a" * 40, "packageIndexSha256": "b" * 64})
    data.update({"commit": "c" * 40, "packageIndexSha256": "d" * 64})
    monkeypatch.setattr(linked_kpi.checker, "check", lambda *_: checker.Report())
    settings = b"synthetic settings"
    digests = {"settingsSha256": sha256(settings).hexdigest()}
    monkeypatch.setattr(linked_kpi.check_answers, "verified_pack", lambda source, *args, **kwargs:
                        (old_cat, old, digests) if source.name == "prior" else (cat, data, digests))
    monkeypatch.setattr(linked_kpi.render_pack, "read_settings", lambda *_: settings)
    monkeypatch.setattr(linked_kpi, "prove_domain_activation", lambda form, raw, *args:
                        {"domain": "distribution", "formSha256": sha256(raw).hexdigest()})
    monkeypatch.setattr(linked_kpi.linked_core, "prove", lambda *args:
                        {"approvalSha256": sha256(args[-2]).hexdigest()})

    def build(source, catalogue, selection, resolved, raw):
        assert resolved.answers["1.3"] == "blend-step"
        assert "1.3.detail" not in resolved.answers
        return {"kind": "new-measure", "route": "minor", "name": resolved.answers["2.1"], "sourceKey": "example",
                "signOffStatements": {role: "Example approval." for role in ("data-owner", "domain-confirmation", "architect")}}

    monkeypatch.setattr(new_measure, "build", build)
    form, authoring, activation, core, approval, plan = (
        tmp_path / name for name in ("form.json", "authoring.json", "activation.json", "core.json", "approval.json", "plan.json")
    )
    raw = answers.dumps(intake).encode()
    form.write_bytes(raw)
    for evidence in (authoring, activation, core, approval):
        evidence.write_bytes(b"test input")
    unlinked = ["check", str(form), "--source", "after", "--index", "after.json", "--pack", "after-pack",
                "--authoring", str(authoring)]
    with pytest.raises(SystemExit) as unresolved:
        intake_main([*unlinked, "--propose-new-measure", str(plan)])
    assert unresolved.value.code == 2 and not plan.exists()
    assert "needs verified linked prerequisites" in capsys.readouterr().err
    base = [*unlinked, "--prior-source", "prior", "--prior-index", "before.json", "--prior-pack", "prior-pack",
            "--domain-activation-form", str(activation)]
    with pytest.raises(SystemExit) as missing:
        intake_main([*base, "--propose-new-measure", str(plan)])
    assert missing.value.code == 2 and not plan.exists()
    assert "approved Core prerequisite" in capsys.readouterr().err

    base.extend(["--core-prerequisite", str(core), str(approval)])
    assert intake_main([*base, "--propose-new-measure", str(plan)]) == 0
    document = json.loads(plan.read_bytes())
    assert document["request"] == intake.as_dict()
    assert document["prerequisites"]["formSha256"] == sha256(raw).hexdigest()
    assert document["prerequisites"]["corePrerequisite"]["approvalSha256"] == sha256(approval.read_bytes()).hexdigest()
    assert intake_main([*base, "--verify-new-measure", str(plan)]) == 0
    measure_approval = tmp_path / "measure-approval.json"
    measure_approval.write_text(json.dumps({
        "format": 2, "outcome": "approved", "scope": "reference", "decision": "DSBP-DEC-9999",
        "proposalSha256": sha256(plan.read_bytes()).hexdigest(),
        "signatures": {role: {"name": "Example", "date": "2026-12-07", "words": "Approved."}
                       for role in document["proposal"]["signOffStatements"]},
    }), encoding="utf-8")

    def stage(source, index, received, **authority):
        assert received == document and authority["decision"] == "DSBP-DEC-9999"
        return b"example patch\n"

    patch = tmp_path / "measure.patch"
    stage_args = [*base, "--verify-new-measure", str(plan), "--approval", str(measure_approval),
                  "--stage-source-patch", str(patch)]
    reviewed_inputs = {file: file.read_bytes() for file in (form, plan, measure_approval)}

    def refuse_rebuild(*args, **kwargs):
        raise ValueError("The rebuilt KPI package does not match the approved RDF change.")

    monkeypatch.setattr(source_patch, "build_patch", refuse_rebuild)
    with pytest.raises(SystemExit) as failed_stage:
        intake_main(stage_args)
    assert failed_stage.value.code == 2
    assert "does not match the approved RDF change" in capsys.readouterr().err
    assert not patch.exists()
    assert {file: file.read_bytes() for file in reviewed_inputs} == reviewed_inputs

    def without_the_map(*args, **kwargs):  # neither the selected commit nor this checkout holds the map
        for folder in (tmp_path / "restored/ds_business_process/migration", tmp_path / "local"):
            folder.mkdir(parents=True)
        return source_patch.require_migration_map(tmp_path / "restored", local=tmp_path / "local")

    monkeypatch.setattr(source_patch, "build_patch", without_the_map)
    with pytest.raises(SystemExit) as no_map:
        intake_main(stage_args)
    assert no_map.value.code == 2 and not patch.exists()
    assert migration_map.REASON in capsys.readouterr().err

    monkeypatch.setattr(source_patch, "build_patch", stage)
    assert intake_main(stage_args) == 0
    assert patch.read_bytes() == b"example patch\n"

    link_requests = tmp_path / "measure-link-requests.json"
    with pytest.raises(SystemExit) as missing_approval:
        intake_main([*base, "--verify-new-measure", str(plan), "--export-measure-link-requests", str(link_requests)])
    assert missing_approval.value.code == 2 and not link_requests.exists()
    assert intake_main([*base, "--verify-new-measure", str(plan), "--approval", str(measure_approval),
                        "--export-measure-link-requests", str(link_requests)]) == 0
    handed_off = json.loads(link_requests.read_bytes())
    assert handed_off["decision"] == "DSBP-DEC-9999"
    assert handed_off["measureSourceKey"] == document["proposal"]["sourceKey"]
    assert handed_off["proposalSha256"] == sha256(plan.read_bytes()).hexdigest()
    assert handed_off["approvalSha256"] == sha256(measure_approval.read_bytes()).hexdigest()
    assert handed_off["deploymentAnswers"]["7.1"] == intake.answers["7.1"]
    bad_approval = tmp_path / "unrelated-approval.json"
    rejected = {**json.loads(measure_approval.read_bytes()), "proposalSha256": "0" * 64}
    bad_approval.write_text(json.dumps(rejected), encoding="utf-8")
    other = tmp_path / "unapproved-links.json"
    with pytest.raises(SystemExit) as stale_approval:
        intake_main([*base, "--verify-new-measure", str(plan), "--approval", str(bad_approval),
                     "--export-measure-link-requests", str(other)])
    assert stale_approval.value.code == 2 and not other.exists()

    suggestion = tmp_path / "suggestion.json"
    suggestion.write_text(json.dumps({
        "format": 1, "form": intake.form, "provider": "by-hand", "assistant": "Example",
        "model": "", "model_version": "", "endpoint": "", "approved_by": "Example",
        "approved_on": "2026-12-06", "asked_on": "2026-12-07", "prompt_sha256": "a" * 64,
        "output_sha256": "b" * 64, "skills": [{"path": "ontology/SKILL.md", "sha256": "c" * 64}],
        "suggestions": [{"question": "1.3", "current": "", "suggested": "@not-in-list",
                         "answer": "@not-in-list", "reason": "Link to a new process.", "accepted": True}],
    }), encoding="utf-8")
    bound = tmp_path / "with-suggestions.json"
    binding = ["--suggestion-evidence", str(suggestion)]
    assert intake_main([*base, *binding, "--propose-new-measure", str(bound)]) == 0
    bound_plan = json.loads(bound.read_bytes())
    evidence = bound_plan.pop("suggestionEvidence")
    assert bound_plan == document
    assert evidence["formSha256"] == bound_plan["prerequisites"]["formSha256"]
    assert evidence["suggestions"] == [{"question": "1.3", "accepted": True, "kept": True}]
    assert intake_main([*base, *binding, "--verify-new-measure", str(bound)]) == 0

    with pytest.raises(SystemExit) as repeated:
        intake_main([*base, "--domain-activation-form", str(activation), "--verify-new-measure", str(plan)])
    assert repeated.value.code == 2
    assert "Pass --domain-activation-form once" in capsys.readouterr().err

    real_review = linked_kpi.review

    def review_after_form_changed(file, *args, **kwargs):
        file.write_bytes(raw + b"\n")
        return real_review(file, *args, **kwargs)

    monkeypatch.setattr(linked_kpi, "review", review_after_form_changed)
    with pytest.raises(SystemExit) as changed:
        intake_main([*base, *binding, "--verify-new-measure", str(bound)])
    assert changed.value.code == 2
    assert "form bytes changed during the linked prerequisite review" in capsys.readouterr().err
    monkeypatch.setattr(linked_kpi, "review", real_review)
    form.write_bytes(raw)

    old["preview"] = True
    with pytest.raises(SystemExit) as preview:
        intake_main([*base, "--verify-new-measure", str(plan)])
    assert preview.value.code == 2
    assert "requires an updated preview" in capsys.readouterr().err
    del old["preview"]
    approval.write_bytes(b"changed evidence")
    with pytest.raises(SystemExit) as mismatch:
        intake_main([*base, "--verify-new-measure", str(plan)])
    assert mismatch.value.code == 2
    assert "differs from the saved" in capsys.readouterr().err
    assert form.read_bytes() == raw


@pytest.mark.parametrize("scenario", ["valid", "unsigned", "incomplete", "different-bytes", "different-domain"])
def test_domain_proof_requires_the_signed_form_and_exact_selected_activation(tmp_path, scenario):
    here = render_pack.HERE
    cat = classification.apply(catalogue.load(here))
    sample = answers.read_json(here / "examples/customer.domain-activation.json")
    data = {"lists": {name: [] for name in cat.ontology_lists}}
    data["lists"]["business-areas"] = [{"id": sample.answers["D7"][0], "label": "Marketing"}]
    before = (here / "settings.toml").read_bytes()
    after = domain_activation.stage(before, sample.as_dict())
    links = [{"question": "1.5", "selected": "customer"}]
    if scenario == "unsigned":
        del sample.sign_offs["domain-owner"]
    if scenario == "incomplete":
        del sample.answers["D3"]
    if scenario == "different-bytes":
        after += b"\n# Extra edit\n"
    if scenario == "different-domain":
        links[0]["selected"] = "different"
    raw = answers.dumps(sample).encode("utf-8")
    arguments = (tmp_path / "activation.json", raw, cat, data, links, before, after)
    if scenario == "valid":
        assert linked_kpi.prove_domain_activation(*arguments) == {
            "domain": "customer", "formSha256": sha256(raw).hexdigest(),
        }
    else:
        error = {
            "unsigned": "domain-owner sign-off",
            "incomplete": "activation form is incomplete",
            "different-bytes": "settings do not match",
            "different-domain": "introduce the domain used by the KPI",
        }[scenario]
        with pytest.raises(ValueError, match=error):
            linked_kpi.prove_domain_activation(*arguments)


def test_core_comparison_ignores_only_edition_metadata_on_the_ontology():
    ontology = URIRef("urn:ontology")
    evidence = URIRef("urn:source")
    edition = (ontology, OWL.versionInfo, Literal("1.0.0-rc.1"))
    held = {
        (ontology, RDF.type, OWL.Ontology),
        (ontology, DCTERMS.rights, Literal("CC BY 4.0")),
        (evidence, DCTERMS.issued, Literal("2025")),
    }
    graph = Graph()
    for triple in held | {edition}:
        graph.add(triple)
    assert set(linked_core.release_independent(graph)) == held
    assert edition in graph


@pytest.mark.parametrize("problem", ["none", "order", "unused", "missing-choice"])
def test_core_chain_verifies_intermediate_selection_and_transitive_dependencies(monkeypatch, problem):
    def selection(name):
        return None, {"commit": name, "packageIndexSha256": name}, {}

    intermediate = ("middle", "middle-index", "middle-pack")
    settings = "updated-settings"

    def verified(source, index, pack, *, preview, settings):
        assert (source, index, pack) == intermediate and preview
        assert settings == "updated-settings"
        return selection(source)

    monkeypatch.setattr(linked_kpi.check_answers, "verified_pack", verified)
    links = [{"question": "1.3", "selected": "child"}]
    first = ("parent-plan", "parent-approval")
    second = ("child-plan", "child-approval")
    options = SimpleNamespace(core_intermediate=[intermediate],
                              core_prerequisite=[second, first] if problem == "order" else [first, second])
    verifier = SimpleNamespace(read_operator_file=lambda path: b'{"preview":true}' if path == "middle-index" else path)
    seen = []

    def prove(source, cat, data, digests, target, current, plan, approval, used, *, subset):
        assert subset and used is links
        seen.append((source, target, plan))
        if source == "prior":
            if (target, plan, approval) != ("middle", *first):
                raise ValueError("Plan selects a different prior package.")
            return {"choices": {}}, {"parent"}, {}
        assert (source, target, plan, approval) == ("middle", "final", *second)
        choices = {} if problem == "missing-choice" else {"1.3": "child"}
        dependencies = {"unselected-child" if problem == "unused" else "child": {"parent"}}
        return {"choices": choices}, {"child", "unselected-child"}, dependencies

    monkeypatch.setattr(linked_core, "prove", prove)
    arguments = (options, ("prior", *selection("prior")), ("final", *selection("final")), settings, links, verifier)
    if problem != "none":
        error = {"order": "different prior package", "unused": "provides no linked choice",
                 "missing-choice": "account for each linked"}[problem]
        with pytest.raises(ValueError, match=error):
            linked_kpi.core_chain(*arguments)
    else:
        receipt = linked_kpi.core_chain(*arguments)
        assert seen == [("prior", "middle", "parent-plan"), ("middle", "final", "child-plan")]
        assert [row["selection"]["commit"] for row in receipt] == ["middle", "final"]
        assert [row["choices"] for row in receipt] == [{}, {"1.3": "child"}]


def test_kpi_stage_keeps_approved_placement_count_in_sync(tmp_path, monkeypatch):
    from ds_business_process.intake import source_patch
    from ds_business_process.intake.build_picklists import DS

    regression = source_patch.PROJECT / "regression"
    answer = regression / "answers/q38b-placement-kinds.csv"
    query = regression / "queries/q38b-placement-kinds.rq"
    for file in (answer, query):
        (tmp_path / file).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / query).write_bytes((source_patch.ROOT / query).read_bytes())
    (tmp_path / regression / "cases.json").write_text(
        json.dumps({"reference-placement": {"modules": ["integration", "kpi"]}}), encoding="utf-8",
    )
    choice = DS["placement-kind/context"]
    reference = Graph()
    for predicate in (DS.informsProcess, DS.isMeasureOf):
        reference.add((predicate, DS.placementKind, choice))
    selected = {"inputs": [{"module": "integration"}, {"module": "kpi"}]}
    monkeypatch.setattr(source_patch.build_picklists, "read_graph", lambda root, entry: reference)
    before = Graph().add((DS["measure/test"], DS.isMeasureOf, DS["process/example"]))
    after = (Graph() + before).add((DS["measure/test"], DS.informsProcess, DS["process/context"]))
    expected = f"relation,kind,links\n{DS.informsProcess},{choice},0\n{DS.isMeasureOf},{choice},1\n".encode()
    (tmp_path / answer).write_bytes(expected)
    patch = source_patch.placement_answer(tmp_path, tmp_path, selected, before, after)
    assert patch == {answer: (expected, expected.replace(f"{choice},0".encode(), f"{choice},1".encode()))}
    with pytest.raises(ValueError, match="Missing packages: integration"):
        source_patch.placement_answer(tmp_path, tmp_path, {"inputs": [{"module": "kpi"}]}, before, after)
    (tmp_path / answer).write_bytes(expected.replace(b",0", b",8"))
    with pytest.raises(ValueError, match="placement count answer is stale"):
        source_patch.placement_answer(tmp_path, tmp_path, selected, before, after)
    (tmp_path / answer).write_bytes(expected.replace(f"{DS.informsProcess},{choice},0\n".encode(), b""))
    with pytest.raises(ValueError, match="placement count answer is stale"):
        source_patch.placement_answer(tmp_path, tmp_path, selected, before, after)
