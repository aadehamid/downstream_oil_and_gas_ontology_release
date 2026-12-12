"""Check one filled 1.0 intake form against its selected packages."""

from argparse import ArgumentParser
from hashlib import sha256
import json
from os import link
from pathlib import Path
import sys
from tempfile import NamedTemporaryFile

from rdflib.exceptions import UniquenessError

HERE = Path(__file__).resolve().parent
if __package__ != "ds_business_process.intake":
    sys.path.insert(0, str(HERE.parents[1]))

from ds_business_process.intake import answers, build_picklists, catalogue, checker, picklist_settings, render_pack


def run(file, source, index, pack, *, form=None, preview=False, deployment=None, settings=None):
    """Read one JSON or workbook answer and return its completeness report."""
    report, _ = check_request(file, source, index, pack, form=form, preview=preview, deployment=deployment,
                              settings=settings)
    return report


def verified_pack(source, index, pack, *, preview=False, deployment=None, settings=None):
    """Rebuild the pick lists and check the saved intake pack against them."""
    verifier = build_picklists.package_index()
    settings_content = render_pack.read_settings(source, pack, settings)
    catalogue_content = verifier.read_regular(HERE / "catalogue.toml")
    cat, data = render_pack.load_selection(source, index, preview=preview, deployment=deployment,
                                          settings_content=settings_content, catalogue_content=catalogue_content)
    pack = Path(pack)
    if pack.is_symlink():
        raise ValueError("Use the intake pack directory.")
    pack = verifier.operator_directory(pack)
    for name, expected in (("catalogue.toml", catalogue_content), ("settings.toml", settings_content)):
        if verifier.read_regular(pack / name) != expected:
            raise ValueError(f"Rebuild the intake pack. Its {name} differs from the checker input.")
    picklists_content = picklist_settings.dumps(data).encode("utf-8")
    if verifier.read_regular(pack / picklist_settings.FILE) != picklists_content:
        raise ValueError("Rebuild the intake pack. Its pick lists differ from the selected packages and settings.")
    return cat, data, {
        "catalogueSha256": sha256(catalogue_content).hexdigest(),
        "settingsSha256": sha256(settings_content).hexdigest(),
        "pickListsSha256": sha256(picklists_content).hexdigest(),
    }


def selected_inputs(data, digests):
    """Identify the exact verified choices behind a checked request."""
    commit, digest = data.get("commit"), data.get("packageIndexSha256")
    if not commit or not digest:
        raise ValueError("The checked request requires a verified package commit and index.")
    return {
        "preview": bool(data.get("preview")),
        "commit": commit,
        "packageIndexSha256": digest,
        **digests,
    }


def check_request(file, source, index, pack, *, form=None, preview=False, deployment=None, settings=None,
                  capture=False, plan=False, bind_deployment=False, authoring=None, core_plan=False, vocabulary_plan=False, vocabulary_evidence=None,
                  reference_table_plan=False, reference_table_evidence=None, draft_inputs=None, verify_draft=False,
                  linked_options=None, suggestion_evidence=None):
    """Check the answers and retain the exact inputs used for a proposal review."""
    cat, data, digests = verified_pack(source, index, pack, preview=preview, deployment=deployment, settings=settings)
    verifier = build_picklists.package_index()
    saved_form = verifier.read_operator_file(file) if suggestion_evidence is not None else None
    prerequisite_proof = None
    if linked_options is not None:
        from ds_business_process.intake import linked_kpi

        if authoring is None or form not in (None, "kpi-intake"):
            raise ValueError("Linked prerequisites apply to a new KPI measure plan.")
        original, intake, prerequisite_proof = linked_kpi.review(
            file, linked_options, source, pack, settings, cat, data, digests, require_evidence=True,
        )
    elif saved_form is not None:
        from ds_business_process.intake import suggestion_evidence as evidence_audit

        original = intake = evidence_audit.read_form(saved_form)
        if form is not None and form != original.form:
            raise ValueError("The JSON form differs from the requested form.")
    else:
        original = intake = answers.read(file, cat, data["lists"], form)
    if plan and intake.form != "term-change":
        raise ValueError("A measure term change plan requires a term-change form.")
    if authoring is not None and intake.form != "kpi-intake":
        raise ValueError("A new measure plan requires a KPI intake form.")
    if authoring is not None and prerequisite_proof is None:
        from ds_business_process.intake import linked_kpi

        linked_kpi.require_resolved_choices(cat, data, intake)
    if core_plan and intake.form != "process-map-request":
        raise ValueError("A Core process plan requires a process-map request.")
    if vocabulary_plan and intake.form != "new-module":
        raise ValueError("A vocabulary proposal needs a new-module form.")
    if reference_table_plan and intake.form != "new-module":
        raise ValueError("A reference-table proposal needs a new-module form.")
    if draft_inputs is not None and intake.form != "new-module":
        raise ValueError("A specialist draft proposal needs a new-module form.")
    report = checker.check(cat, data, intake)
    if not capture or not report.complete:
        return report, None
    selection = selected_inputs(data, digests)
    if bind_deployment:
        selection["deploymentSha256"] = data["deploymentSha256"]
    document = {"format": 1, "selection": selection, "request": original.as_dict()}
    if prerequisite_proof is not None:
        document["prerequisites"] = prerequisite_proof
    if suggestion_evidence is not None:
        from ds_business_process.intake import suggestion_evidence as evidence_audit

        summary = evidence_audit.audit(
            saved_form, verifier.read_operator_file(suggestion_evidence), cat, expected_intake=original,
        )
        if prerequisite_proof is not None and prerequisite_proof.get("formSha256") != summary["formSha256"]:
            raise ValueError("The intake form bytes changed during the linked prerequisite review.")
        document["suggestionEvidence"] = summary
    if plan:
        from ds_business_process.intake import term_change

        document["proposal"] = term_change.build(source, cat, data, intake)
    if authoring is not None:
        from ds_business_process.intake import new_measure

        document["proposal"] = new_measure.build(source, cat, data, intake, verifier.read_operator_file(authoring))
    if core_plan:
        from ds_business_process.intake import core_process_plan

        document["proposal"] = core_process_plan.build(source, cat, data, intake)
    if vocabulary_plan:
        from ds_business_process.intake import new_vocabulary

        proposal = new_vocabulary.build(cat, data, intake)
        if vocabulary_evidence is not None:
            from ds_business_process.intake import vocabulary_source

            proposal["evidence"] = vocabulary_source.evidence_for(
                source, data, proposal, verifier.read_operator_file(vocabulary_evidence)
            )
        document["proposal"] = proposal
    if reference_table_plan:
        from ds_business_process.intake import reference_table_plan as reference_table

        proposal = reference_table.build(source, cat, data, intake)
        if reference_table_evidence is not None:
            from ds_business_process.intake import reference_table_source

            proposal["evidence"] = reference_table_source.evidence_for(
                source, data, proposal, verifier.read_operator_file(reference_table_evidence)
            )
        document["proposal"] = proposal
    if draft_inputs is not None:
        from ds_business_process.intake import draft_proposal

        folder, check, review = draft_inputs
        document["proposal"] = draft_proposal.build(
            source, index, cat, data, intake, draft=folder, report=check, review=review,
            verify=verify_draft,
        )
    return report, document


def record_file(args, destination, document, *, verify, description):
    """Save a review record once, or compare it with the current checked inputs."""
    verifier = build_picklists.package_index()
    operator_inputs = (args.settings, args.deployment, args.authoring, args.vocabulary_evidence,
                       args.reference_table_evidence, args.draft_check, args.draft_review, args.prior_index,
                       args.prior_settings, args.domain_activation_form, args.suggestion_evidence,
                       *(path for pair in args.core_prerequisite for path in pair),
                       *(index for _, index, _ in args.core_intermediate))
    protected = [args.file, args.index, *(path for path in operator_inputs if path is not None)]
    roots = [args.source, args.pack, HERE.parents[1]]
    roots.extend(path for path in (args.prior_source, args.prior_pack, args.core_start_pack) if path is not None)
    roots.extend(path for source, _, pack in args.core_intermediate for path in (source, pack))
    if args.draft_folder is not None:
        roots.append(args.draft_folder)
    for root in roots:
        verifier.protect_output_paths([destination], protected, root)
    content = (json.dumps(document, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
    if verify:
        if verifier.read_operator_file(destination) != content:
            noun = "request" if description == "checked request" else description
            raise ValueError(f"The checked {noun} differs from the saved {noun}.")
        if args.approval is not None:
            from ds_business_process.intake import approval

            proposal = document["proposal"]
            approval_bytes = verifier.read_operator_file(args.approval)
            decision = approval.verify(approval_bytes, content,
                                       preview=document["selection"]["preview"], route=proposal["route"],
                                       signoff_roles=proposal["signOffStatements"], kind=proposal["kind"])
            if args.retain_approval is not None:
                for root in roots:
                    verifier.protect_output_paths(
                        [args.retain_approval], [*protected, destination, args.approval], root,
                    )
                write_new_file(verifier, args.retain_approval, approval_bytes, "retained approval record")
                print(f"Saved the verified approval record {decision} as {args.retain_approval.name}.")
            if args.export_measure_link_requests is not None:
                from ds_business_process.intake import new_measure

                output = args.export_measure_link_requests
                for root in roots:
                    verifier.protect_output_paths([output], [*protected, destination, args.approval], root)
                links = new_measure.link_requests(document, decision=decision,
                                                  proposal_digest=sha256(content).hexdigest(),
                                                  approval_digest=sha256(approval_bytes).hexdigest())
                payload = (json.dumps(links, ensure_ascii=False, sort_keys=True, indent=2) + "\n").encode("utf-8")
                write_new_file(verifier, output, payload, "measure link requests")
            if args.stage_source_patch is not None:
                if proposal["kind"] == "core-process-addition":
                    from ds_business_process.intake import core_process_source as source_patch
                else:
                    from ds_business_process.intake import source_patch

                patch = args.stage_source_patch
                for root in roots:
                    verifier.protect_output_paths([patch], [*protected, destination, args.approval], root)
                if patch.exists():
                    raise ValueError("The source patch already exists. Choose a new file.")
                write_new_file(verifier, patch,
                               source_patch.build_patch(args.source, args.index, document,
                                                        proposal_digest=sha256(content).hexdigest(),
                                                        approval_digest=sha256(approval_bytes).hexdigest(),
                                                        decision=decision),
                               "source patch")
            if args.stage_vocabulary_source is not None:
                from ds_business_process.intake import vocabulary_source

                archive = args.stage_vocabulary_source
                for root in (args.source, args.pack, HERE.parents[1]):
                    verifier.protect_output_paths([archive], [*protected, destination, args.approval], root)
                write_new_file(verifier, archive, vocabulary_source.source_archive(
                    document, content, approval_bytes, decision
                ), "vocabulary source archive")
            registration = (args.stage_vocabulary_registration or args.stage_reference_table_registration
                            or args.stage_module_draft_registration)
            if registration is not None:
                from ds_business_process.intake import module_registration

                patch = registration
                for root in roots:
                    verifier.protect_output_paths([patch], [*protected, destination, args.approval], root)
                write_new_file(verifier, patch, module_registration.build_patch(
                    args.source, args.index, document, content, approval_bytes, decision, draft=args.draft_folder
                ), "module registration patch")
            registration_target = args.verify_module_registration or args.verify_module_source
            if registration_target is not None:
                from ds_business_process.intake import module_registration

                module_registration.verify_registered(
                    registration_target, args.source, args.index, document, content, approval_bytes,
                    decision, draft=args.draft_folder, source_only=args.verify_module_source is not None,
                )
            if args.rehearse_module_registration is not None:
                from ds_business_process.intake import module_registration

                work = args.rehearse_module_registration
                for root in roots:
                    verifier.protect_output_paths([work], [*protected, destination, args.approval], root)
                module_registration.rehearse(
                    work, args.source, args.index, document, content, approval_bytes, decision, draft=args.draft_folder,
                )
            if args.stage_reference_table_source is not None:
                from ds_business_process.intake import reference_table_source

                archive = args.stage_reference_table_source
                for root in (args.source, args.pack, HERE.parents[1]):
                    verifier.protect_output_paths([archive], [*protected, destination, args.approval], root)
                write_new_file(verifier, archive, reference_table_source.source_archive(
                    args.source, args.index, document, content, approval_bytes, decision
                ), "reference-table source archive")
            return f"Approval record {decision} matches"
        return "Verified"

    write_new_file(verifier, destination, content, description)
    return "Saved"


def write_new_file(verifier, destination, content, description):
    directory = verifier.operator_directory(destination.parent)
    target = directory / destination.name
    temporary = None
    try:
        with NamedTemporaryFile(dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        link(temporary, target)
    except FileExistsError:
        raise ValueError(f"The {description} already exists. Choose a new file.") from None
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def stage_domain_settings(args, document):
    from ds_business_process.intake import approval, domain_activation

    verifier = build_picklists.package_index()
    destination = args.stage_domain_settings
    protected = [args.file, args.index, args.settings]
    if args.deployment is not None:
        protected.append(args.deployment)
    for root in (args.source, args.pack, HERE.parents[1]):
        verifier.protect_output_paths([destination], protected, root)
    content = render_pack.read_settings(args.source, args.pack, args.settings)
    if sha256(content).hexdigest() != document["selection"]["settingsSha256"]:
        raise ValueError("The operator settings changed after the request was checked.")
    request = document["request"]
    staged = domain_activation.stage(content, request)
    approval.require_signed_form(request, ("domain-owner", "architect"))
    catalogue.load(HERE, settings_content=staged)
    write_new_file(verifier, destination, staged, "staged domain settings")


def stage_deployment(args, document, destination, *, build_addition, roles):
    from ds_business_process.intake import approval, reference_item

    verifier = build_picklists.package_index()
    protected = [args.file, args.index, args.deployment]
    if args.settings is not None:
        protected.append(args.settings)
    for root in (args.source, args.pack, HERE.parents[1]):
        verifier.protect_output_paths([destination], protected, root)
    approval.require_signed_form(document["request"], roles)
    staged = reference_item.stage(args, document, build_addition=build_addition)
    write_new_file(verifier, destination, staged, "staged deployment graph")


def report_path(file, form):
    if file.suffix.lower() == ".json":
        return file.with_suffix(".check.txt")
    form = form or "kpi-intake"
    name = file.stem if file.stem.endswith("." + form) else file.stem + "." + form
    return file.with_name(name + ".workbook.check.txt")


def save_report(args, content):
    verifier = build_picklists.package_index()
    destination = report_path(args.file, args.form)
    protected = [args.file, args.index, *[path for path in (args.settings, args.deployment) if path is not None]]
    for root in (args.source, args.pack, HERE.parents[1]):
        verifier.protect_output_paths([destination], protected, root)
    directory = verifier.operator_directory(destination.parent)
    destination = directory / destination.name
    if destination.exists() and not destination.is_file():
        raise ValueError(f"Expected a regular report file: {destination}")
    temporary = None
    try:
        with NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n", dir=directory, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(content)
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
    return destination


def main(argv=None, *, prog=None):
    from ds_business_process.intake import linked_kpi

    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("file", type=Path, help="A JSON answer file or a filled Excel workbook.")
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--pack", required=True, type=Path)
    parser.add_argument("--form", choices=catalogue.FORMS, help="Choose the workbook form. Default: kpi-intake.")
    parser.add_argument("--deployment", type=Path, help="Same deployment Turtle file used to build the pack.")
    parser.add_argument("--settings", type=Path, help="Same intake settings used to build the pack.")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--report", action="store_true", help="Save the report beside the local answer file.")
    output.add_argument("--checked-request", type=Path, help="Save a complete request for proposal review.")
    output.add_argument("--stage-domain-settings", type=Path, help="Stage a signed domain activation in new settings.")
    output.add_argument("--stage-reference-item", type=Path, help="Stage a signed system or declared replica in a new graph.")
    output.add_argument("--stage-process-responsibility", type=Path,
                        help="Stage signed deployment roles and responsibility assignments in a new graph.")
    parser.add_argument("--item-namespace", help="HTTP(S) namespace for the deployment records.")
    output.add_argument("--verify-request", type=Path, help="Check a saved request against current answers and inputs.")
    output.add_argument("--propose-term-change", type=Path, help="Save the RDF changes proposed by a term-change form.")
    output.add_argument("--verify-term-change", type=Path, help="Rebuild and compare a saved term change plan.")
    output.add_argument("--propose-new-measure", type=Path, help="Save the reviewed facts for a new measure.")
    output.add_argument("--verify-new-measure", type=Path, help="Rebuild and compare a saved new measure plan.")
    output.add_argument("--propose-core-process-map", type=Path, help="Save a proposed Core process-map addition.")
    output.add_argument("--verify-core-process-map", type=Path, help="Rebuild and compare a saved Core process plan.")
    output.add_argument("--propose-new-vocabulary", type=Path, help="Save a proposed vocabulary module.")
    output.add_argument("--verify-new-vocabulary", type=Path, help="Rebuild and compare a saved vocabulary proposal.")
    output.add_argument("--propose-reference-table", type=Path, help="Save a proposed reference-table module.")
    output.add_argument("--verify-reference-table", type=Path, help="Rebuild and compare a saved reference-table proposal.")
    output.add_argument("--propose-module-draft", type=Path, help="Save a reviewed specialist module draft proposal.")
    output.add_argument("--verify-module-draft", type=Path, help="Rebuild and compare a saved specialist draft proposal.")
    parser.add_argument("--draft-folder", type=Path, help="Folder containing the five reviewed draft files.")
    parser.add_argument("--draft-check", type=Path, help="Mechanical check report for the exact draft.")
    parser.add_argument("--draft-review", type=Path, help="Recorded independent review of the checked draft.")
    parser.add_argument("--authoring", type=Path, help="Author evidence for a new measure plan.")
    parser.add_argument("--vocabulary-evidence", type=Path, help="Public sources and locators for vocabulary definitions.")
    parser.add_argument("--reference-table-evidence", type=Path, help="Public sources and locators for table items.")
    parser.add_argument("--suggestion-evidence", type=Path, help="Bind private suggestion evidence to the saved plan.")
    approval_output = parser.add_mutually_exclusive_group()
    approval_output.add_argument("--stage-reference-table-source", type=Path,
                                   help="Build a source archive from a verified reference-table proposal.")
    approval_output.add_argument("--stage-vocabulary-source", type=Path,
                                   help="Build a source archive from a verified vocabulary plan.")
    approval_output.add_argument("--stage-vocabulary-registration", type=Path,
                                   help="Prepare a Git patch for registering a verified vocabulary.")
    approval_output.add_argument("--stage-reference-table-registration", type=Path,
                               help="Prepare a Git patch for registering a verified reference table.")
    approval_output.add_argument("--stage-module-draft-registration", type=Path,
                               help="Prepare a Git patch for registering a reviewed specialist draft.")
    approval_output.add_argument("--verify-module-registration", type=Path,
                               help="Check the installed module registration in this source checkout.")
    approval_output.add_argument("--verify-module-source", type=Path,
                               help="Check the registered model, shapes and module regression files.")
    approval_output.add_argument("--rehearse-module-registration", type=Path,
                               help="Apply a training registration and check its preview in a new directory.")
    parser.add_argument("--approval", type=Path, help="Check an approval record against a saved plan.")
    approval_output.add_argument("--retain-approval", type=Path, help="Save the exact verified approval bytes in a new file.")
    approval_output.add_argument("--export-measure-link-requests", type=Path,
                                 help="Save requested Value Stream and deployment links from the approved measure plan.")
    parser.add_argument("--stage-source-patch", type=Path, help="Rebuild an approved ontology plan into a Git patch.")
    parser.add_argument("--preview", action="store_true", help="Use a marked preview index.")
    linked_kpi.add_prerequisite_arguments(parser)
    args = parser.parse_args(argv)
    linked_kpi.validate_prerequisite_arguments(args, parser)
    deployment_output = args.stage_reference_item or args.stage_process_responsibility
    if deployment_output is not None and (args.deployment is None or args.item_namespace is None):
        option = "--stage-reference-item" if args.stage_reference_item else "--stage-process-responsibility"
        parser.error(f"{option} requires --deployment and --item-namespace")
    if args.item_namespace is not None and deployment_output is None:
        parser.error("--item-namespace requires a deployment staging option")
    if args.stage_domain_settings is not None and args.settings is None:
        parser.error("--stage-domain-settings requires the operator's --settings file")
    new_plan = args.propose_new_measure or args.verify_new_measure
    if (new_plan is None) != (args.authoring is None):
        parser.error("--authoring and a new measure plan option must be used together")
    prior_pack_args = (args.prior_source, args.prior_index, args.prior_pack)
    linked = any((*prior_pack_args, args.prior_settings, args.prior_preview,
                  args.domain_activation_form, args.core_prerequisite, args.core_intermediate, args.core_start_pack))
    if linked and (new_plan is None or not all(prior_pack_args)):
        parser.error("Linked prerequisites require a new measure plan and --prior-source, --prior-index and --prior-pack")
    core_plan = args.propose_core_process_map or args.verify_core_process_map
    vocabulary_plan = args.propose_new_vocabulary or args.verify_new_vocabulary
    table_plan = args.propose_reference_table or args.verify_reference_table
    if args.vocabulary_evidence is not None and vocabulary_plan is None:
        parser.error("--vocabulary-evidence requires a vocabulary proposal option")
    for option, requested in (("--stage-vocabulary-source", args.stage_vocabulary_source),
                              ("--stage-vocabulary-registration", args.stage_vocabulary_registration)):
        if requested is not None and not (args.verify_new_vocabulary and args.approval and args.vocabulary_evidence):
            parser.error(f"{option} requires --verify-new-vocabulary, --approval and --vocabulary-evidence")
    if args.reference_table_evidence is not None and table_plan is None:
        parser.error("--reference-table-evidence requires a reference-table proposal option")
    for option, requested in (("--stage-reference-table-source", args.stage_reference_table_source),
                              ("--stage-reference-table-registration", args.stage_reference_table_registration)):
        if requested is not None and not (args.verify_reference_table and args.approval and args.reference_table_evidence):
            parser.error(f"{option} requires --verify-reference-table, --approval and --reference-table-evidence")
    draft_plan = args.propose_module_draft or args.verify_module_draft
    draft_inputs = (args.draft_folder, args.draft_check, args.draft_review)
    if args.stage_module_draft_registration is not None and not (
        args.verify_module_draft and args.approval and all(draft_inputs)
    ):
        parser.error("--stage-module-draft-registration requires a verified specialist draft and approval")
    verify_module_files = args.verify_module_registration or args.verify_module_source
    if verify_module_files is not None and not (args.approval and (
        args.verify_new_vocabulary and args.vocabulary_evidence
        or args.verify_reference_table and args.reference_table_evidence
        or args.verify_module_draft and all(draft_inputs)
    )):
        option = "--verify-module-registration" if args.verify_module_registration else "--verify-module-source"
        parser.error(f"{option} requires a verified module proposal, evidence and --approval")
    if args.rehearse_module_registration is not None and not (args.preview and args.approval and (
        args.verify_new_vocabulary and args.vocabulary_evidence
        or args.verify_reference_table and args.reference_table_evidence
        or args.verify_module_draft and all(draft_inputs)
    )):
        parser.error("--rehearse-module-registration requires a verified module proposal, evidence, --approval and --preview")
    if draft_plan is not None and not all(draft_inputs):
        parser.error("A specialist draft proposal requires --draft-folder, --draft-check and --draft-review")
    if draft_plan is None and any(draft_inputs):
        parser.error("--draft-folder, --draft-check and --draft-review require a specialist draft proposal option")
    if draft_plan is not None and (args.stage_source_patch is not None or args.deployment is not None):
        parser.error("Use specialist draft proposals without source-patch or deployment options")
    if args.approval is not None and not (args.verify_term_change or args.verify_new_measure
                                         or args.verify_core_process_map or args.verify_new_vocabulary or args.verify_reference_table or args.verify_module_draft):
        parser.error("--approval requires --verify-term-change, --verify-new-measure, "
                     "--verify-core-process-map, --verify-new-vocabulary, --verify-reference-table or --verify-module-draft")
    if vocabulary_plan is not None and args.deployment is not None:
        parser.error("--deployment is unavailable for vocabulary proposals")
    if args.stage_source_patch is not None and vocabulary_plan is not None:
        parser.error("--stage-source-patch is unavailable for vocabulary proposals")
    if table_plan is not None and args.deployment is not None:
        parser.error("--deployment is unavailable for reference-table proposals")
    if table_plan is not None and args.stage_source_patch is not None:
        parser.error("--stage-source-patch is unavailable for reference-table proposals")
    if args.retain_approval is not None:
        if args.approval is None:
            parser.error("--retain-approval requires --approval and a saved plan")
        if args.stage_source_patch is not None:
            parser.error("Retain the verified approval in a separate command.")
    if args.export_measure_link_requests is not None:
        if not (args.verify_new_measure and args.approval):
            parser.error("--export-measure-link-requests requires --verify-new-measure and --approval")
        if args.stage_source_patch is not None:
            parser.error("Export measure link requests in a separate command from patch staging.")
    if args.stage_source_patch is not None and args.approval is None:
        parser.error("--stage-source-patch requires --approval and a saved plan")
    try:
        plan = args.propose_term_change or args.verify_term_change
        proposal_path = plan or new_plan or core_plan or vocabulary_plan or table_plan or draft_plan
        if args.suggestion_evidence is not None and (proposal_path is None or args.file.suffix.lower() != ".json"):
            parser.error("--suggestion-evidence requires a JSON form and a proposal or plan verification option")
        receipt = args.checked_request or args.verify_request or proposal_path
        report, request = check_request(args.file, args.source, args.index, args.pack, form=args.form,
                                        preview=args.preview, deployment=args.deployment, settings=args.settings,
                                        capture=any(value is not None for value in (receipt, args.stage_domain_settings,
                                                                 deployment_output)),
                                        plan=plan is not None,
                                        bind_deployment=deployment_output is not None,
                                        authoring=args.authoring, core_plan=core_plan is not None,
                                        vocabulary_plan=vocabulary_plan is not None,
                                        vocabulary_evidence=args.vocabulary_evidence,
                                        reference_table_plan=table_plan is not None,
                                        reference_table_evidence=args.reference_table_evidence,
                                        draft_inputs=draft_inputs if draft_plan is not None else None,
                                        verify_draft=args.verify_module_draft is not None,
                                        linked_options=args if linked else None,
                                        suggestion_evidence=args.suggestion_evidence)
        if vocabulary_plan is not None:
            description = "vocabulary proposal"
        elif table_plan is not None:
            description = "reference-table proposal"
        elif draft_plan is not None:
            description = "specialist draft proposal"
        elif core_plan is not None:
            description = "Core process plan"
        else:
            description = "new measure plan" if new_plan else "term change plan" if plan else "checked request"
        verify = bool(args.verify_request or args.verify_term_change or args.verify_new_measure
                      or args.verify_core_process_map or args.verify_new_vocabulary or args.verify_reference_table
                      or args.verify_module_draft)
        result = (record_file(args, receipt, request, verify=verify, description=description)
                  if receipt is not None and request is not None else None)
        if args.stage_domain_settings is not None and request is not None:
            stage_domain_settings(args, request)
        if deployment_output is not None and request is not None:
            if args.stage_reference_item:
                from ds_business_process.intake import reference_item

                stage_deployment(args, request, deployment_output, build_addition=reference_item.proposal,
                                 roles=("data-owner", "architect"))
            else:
                from ds_business_process.intake import process_responsibility

                stage_deployment(args, request, deployment_output, build_addition=process_responsibility.proposal,
                                 roles=("global-process-owner", "architect"))
        content = report.text()
        saved = save_report(args, content) if args.report else None
        sys.stdout.write(content)
        if saved:
            print(f"Saved the report as {saved.name}.")
        if args.stage_domain_settings is not None and request is not None:
            print(f"Saved the staged domain settings as {args.stage_domain_settings.name}.")
        if deployment_output is not None and request is not None:
            print(f"Saved the staged deployment graph as {deployment_output.name}.")
        if result:
            print(f"{result} the {description} as {receipt.name}.")
            if args.verify_module_registration is not None:
                print("The registered files match the approved registration.")
            if args.verify_module_source is not None:
                print("The registered model, shapes and module regression files match the approved registration.")
            if args.rehearse_module_registration is not None:
                print(f"The registered preview and its competency questions passed in {args.rehearse_module_registration}.")
            if args.stage_source_patch is not None:
                print(f"Saved the rebuilt source patch as {args.stage_source_patch.name}.")
            if args.stage_vocabulary_source is not None:
                print(f"Saved the vocabulary source archive as {args.stage_vocabulary_source.name}.")
            if args.stage_vocabulary_registration is not None:
                print(f"Saved the vocabulary registration patch as {args.stage_vocabulary_registration.name}.")
            if args.stage_reference_table_source is not None:
                print(f"Saved the reference-table source archive as {args.stage_reference_table_source.name}.")
            if args.stage_reference_table_registration is not None:
                print(f"Saved the reference-table registration patch as {args.stage_reference_table_registration.name}.")
            if args.stage_module_draft_registration is not None:
                print(f"Saved the specialist module registration patch as {args.stage_module_draft_registration.name}.")
        elif verify:
            noun = "request" if description == "checked request" else description
            print(f"The saved {noun} could not be verified because the form is incomplete.")
        sys.stdout.flush()
    except (OSError, ValueError, answers.AnswersError, catalogue.CatalogueError, UniquenessError) as exc:
        parser.exit(2, f"{exc}\n")
    return 0 if report.complete else 1


if __name__ == "__main__":
    sys.exit(main())
