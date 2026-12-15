# Measure and ontology intake

Use the browser form or Excel workbook to record a measure or request a change to
the ontology. See the [offline guide](how-to-use-the-form.html) for the steps.
Build the pack and check answers from the 1.0 source and the selected release
packages. Both commands run on local files.

If you start from the release ZIP, get the source checkout first. This guide's
commands call scripts under `ds_business_process/` in the source checkout. To
get it, clone the repository and check out the tag of the release your ZIP came
from. Each release tag is `downstream-ontology-` followed by the version. For
the 1.0.0 ZIP, the tag is `downstream-ontology-1.0.0`.

## Build the pick lists

Build the intake choices from the reviewed 1.0 package index. Use the same
assembled package tree that the index was built from.

```sh usage=ds_business_process/intake/build_picklists.py
uv run --with rdflib python ds_business_process/intake/build_picklists.py \
  --source /path/to/assembled-candidate \
  --index /path/to/package-index.json \
  --out /path/to/intake-picklists.json
```

The command checks the package inventory, versions and file hashes before
writing the JSON. It records the assembly commit, selected versions, graph hashes and exact reviewed index hash alongside the choices. Write the output outside the assembled tree. Pass `--verify` to compare it with a fresh build. It reads local files and needs no graph store.

Each measure lists its measured process in `process`, the processes it informs
in `informs`, its measure nature in `nature` and all of its roles in `roles`. Use
the IDs to join each field to the corresponding choices. A process entry
carries its taxonomy level, parent and business domain where present.

For a local file preview, pass `--preview` with a marked package index. The output records the preview marker. The release build requires the complete unmarked package index. The reference-table choices use the classes, properties and instances in the selected packages.

## Build the offline forms

The [catalogue](catalogue.toml) supplies the question text and routing for all six forms. The [settings](settings.toml) give editable examples for workflow roles, domains, deployment layers and product classifications. The verified package selection supplies ontology choices. It offers a system, data product or table only when the packages hold an instance. Use the form's missing-item options and routes for deployment records outside that selection. [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) · [DPROD](https://www.omg.org/spec/DPROD)

Use a new output directory. To include the built pack with the release, use an `intake` folder beside its `releases` folder. The workbook and browser form use the same questions and choices. The pack includes the answer schema, the offline guide, the interview guide and the architect’s map of questions to the ontology.

```sh usage=ds_business_process/intake/render_pack.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/render_pack.py \
  --source "$bundle" --index "$bundle/package-index.json" --out "$bundle/intake"
```

The catalogue tests verify question IDs, required fact routes and earlier workbook values after a choice moves into the ontology. They also check that invalid operator settings identify the affected list. [Catalogue tests](../batches/B83-intake-pack/test_intake_catalogue_contract.py)

For a marked file preview, pass `--preview` and select its index. Add `--verify` to check the existing pack. Verification compares the browser form and lists byte for byte. It checks the workbook's sheets, cells, validation rules and hidden columns against a fresh build. Build into a new directory. If the builder reports a write failure during staging, you can retry at the same new path. The builder refuses an existing pack. [Pack build tests](../batches/B83-intake-pack/test_intake_build_contract.py)


## Rehearse the browser form

Run the browser check on the built pack after you verify it. Install
Playwright Core in a tools directory outside the pack and source checkout.
Use Node.js and an installed Google Chrome or Microsoft Edge. The check
opens the form from disk in offline mode. It reports unexpected resource requests.

Set `pack` to the built pack and `tools` to your local tools directory.
Install the dependency with `npm install --prefix "$tools" playwright-core@1.56.1`.

Run `NODE_PATH="$tools/node_modules" node ds_business_process/batches/B83-intake-pack/test_intake_browser.mjs "$pack/kpi-intake-form.html"`.

The command tries Chrome, then Edge. Pass `--browser chrome` or
`--browser msedge` to select one, or pass an installed browser executable as
the second positional argument. Pass `--shots /path/to/screenshots` to save
screenshots of the form, routes, sign-off, mobile layout and guide. Choose a
folder without earlier intake screenshots. The check
returns a nonzero status if an assertion fails or the browser reports an
unexpected request or error.

Use `--added-role-output` with a new answer file path when rehearsing an added
role. The B83 browser migration guide in the source checkout gives the
command that builds the settings pack and checks the exported answer.

## Build a pack for a deployment

Keep the deployment Turtle file outside the reference bundle and source checkout. Include instance records and their source documents in that file.
Use stable IRIs for the systems, tables, views and data products. Include the
bibliographic records for documents cited by those systems and tables, unless
the selected reference packages already hold them. Give each cited document a
title. A system cites the document that names it. A table cites the document
that records it. Use the same indexed reference packages for the deployment
build and answer check.

Set `deployment` to the Turtle file and `pack` to a new output directory in the
deployment workspace. Set `preview` to the reference preview directory.

```sh usage=ds_business_process/intake/render_pack.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 --with pyshacl==0.40.2 python ds_business_process/intake/render_pack.py \
  --source "$preview" --index "$preview/preview-index.json" --out "$pack" --preview --deployment "$deployment"
```

The build checks the records against the indexed package shapes and records the
file hash in the pick lists. Keep the pack with the deployment. The reference
packages stay unchanged. Use the same deployment file when verifying the pack
or checking answers. If the deployment file changes, rebuild the pack before
checking answers against the new choices.

## Set up a shared intake folder

Verify the built pack first. Set `pack` to that directory and `place` to an existing directory on the team's shared drive.

```sh usage=ds_business_process/intake/folders.py
python3 ds_business_process/intake/folders.py "$place" --pack "$pack"
```

The command creates `KPI-intake`. Open the browser form or workbook from `the-form`. Move requests through `1-in-progress`, `2-ready-for-check` and `3-checked`. Save the check report with the request.

When the pack changes, use the command again to copy the new forms and guide. It also refreshes `READ-ME.txt`. Keep the original pack and its index for requests already in progress.

## Check a filled form

Run the checker from the 1.0 source that supplied the form. Pass the assembled bundle as `--source`, with its package index and intake pack. The checker rebuilds the choices from the selected packages and compares them
with the pack. It then checks the answers, routing and signatures.

```sh usage=ds_business_process/intake/check_answers.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/check_answers.py \
  --source "$bundle" --index "$bundle/package-index.json" --pack "$bundle/intake" "$answers"
```

For an Excel workbook, pass `--form` to select a form other than the KPI intake.
For a marked file preview, pass `--preview` and its index. For a deployment pack,
add `--with pyshacl==0.40.2` to the uv dependencies and pass `--deployment "$deployment"`
to the checker. For a pack built with `--settings`, pass the same settings file to the checker. Exit status 0 means
the form is complete and signed. Status 1 means it needs work. Status 2 means
the checker could not read or verify its inputs. Pass `--report` to save the
report beside the local answer file. A workbook report includes the selected
form in its name. The report records the intake disposition and applies no
ontology change. [Saved answer and report tests](../batches/B83-intake-pack/test_intake_answer_contract.py)

## Save a checked request for proposal review

Run the same check with `--checked-request "$request_record"` in place of
`--report`. Set `request_record` to a new file in the operator directory.
The checker saves the selected form's answers and sign-offs with the verified
package commit, index and intake input hashes. It keeps the preview marker when
the source is a preview. Keep the record with the proposal and restrict access
as you do for the filled form. A request that needs work produces no record.

Before review, repeat the command with `--verify-request "$request_record"`.
Use the same form and package inputs. The command rechecks the form and compares
the record with those inputs. If the answers, sign-offs or selection changed,
review the changes and save a new record. Record the change class and approval
with the proposal. [Classify the change](../HOW-TO-UPDATE.md#classify-the-change-before-editing)

## Prepare a new measure for review

Complete and sign a KPI intake form. Enter a source for its definition and
identify the supporting passage in answer 3.5. If the document is absent
from the list, write its public URL in the answer detail. Before planning,
confirm that KPI, Core or Party owns the public bibliography record.

Save a format 1 JSON authoring file with these fields.

| Field | What to enter |
|---|---|
| `construction` | `base`, `aggregate`, `ratio` or `derived`. |
| `additivity` | `additive`, `semi-additive` or `non-additive`. Use `non-additive` for a ratio. |
| `additivityReason` | Explain which dimensions can be summed and which cannot. Use the calculation, grain and population. |
| `components` | A list of objects with a `role` and either a `measure` IRI or a `label`. Use an empty list for a base measure. |
| `sources` | A list of objects with the `source` IRI, a page or section `locator`, the quoted `passage` and an `accessDate` in YYYY-MM-DD form. Include each document identified in the signed form. |
| `populationSource` | The IRI from `sources` that supports what the measure counts and leaves out. |
| `distinctions` | If the form identifies a measure people confuse with this one, record an object for each `measure` IRI. Give the `newNote` and `existingNote` that explain the difference on each measure. |

Run the form check with `--authoring "$authoring" --propose-new-measure "$plan"`.
Set `plan` to a new file outside the source checkout, reference bundle and
intake pack. Review the proposed definition, classification, calculation,
population and evidence in that file.

Use `--verify-new-measure "$plan"` with the same authoring file to rebuild and
compare the plan. To verify a decision, add `--approval "$approval"`. The
[approval record](#check-the-approval-record) binds the decision to the exact
plan and names every role listed in it.

Add `--stage-source-patch "$patch"` to stage the approved addition. This
requires a package built from a commit that supports measure additions.
The command allocates the next measure identifier from the source tables,
rebuilds the KPI package and validates the result. Review and apply the
patch through the project’s normal change process.

Compare the built KPI Turtle graphs from before and after the addition.
Run `python -m ds_business_process.intake compare-new-measures "$before" "$after"`.
Use graphs from the same package basis. The JSON result gives the file
hashes and the added RDF statements for each measure, including the
population records and any notes added to nearby measures. The command
rejects unrelated graph edits. Keep the approved plan for passages and
sign-offs that stay outside the RDF package.

### Hand off links requested with a new measure

Add `--export-measure-link-requests "$links"` to the command with
`--verify-new-measure "$plan" --approval "$approval"`. Run it separately
from patch staging. Set `links` to a new private output file outside the
source checkout, bundle and intake pack.

The export records the checked plan and approval digests, source commit,
measure source key and preview status. It keeps each requested Value Stream
step with its selected relationship and evidence. The `position` field gives
the slot in the signed form, counting from one even when earlier slots are
blank. The export also keeps the requested data product, value source,
consumer and other deployment answers. Resolve any missing step before
editing the Value Stream.

After the approved measure has a published identifier, give the Value
Stream requests to that module's maintainer. Give the deployment answers
to the deployment maintainer, who verifies the value source and consumers
against current evidence. Use the [reviewed Technical Graph bindings](../ontology/technical-graph/README.md#add-reviewed-deployment-bindings)
for supported Databricks metric views. Handle other deployment records
through their owning procedure. The export records requests. Approval of
the measure alone leaves those links pending separate review.

The predecessor's command edited multiple packages in one staged run, and
it had its own path for specialist drafts. The current procedures preserve
the requested facts and their review scope by owner. The file-by-file trace
of the predecessor's command is part of the migration map, which stays with
the ontology maintainer and does not ship (DSBP-DEC-0431).

## Plan a measure term change

Use a complete term-change form. Run the same check with
`--propose-term-change "$plan"` and save the plan to a new file in the
operator directory. Add `--form term-change` for a workbook. The plan
identifies the measure, the exact KPI graph and the RDF values it proposes to
remove and add. Read the statements with the measure's current definition and
check the effects on competency answers and integrations.

The plan gives a patch, minor or major route. An added alias or informed-process
link is minor when existing answers remain correct. Removing an alias is also
minor if existing answers remain correct. Removing an informed-process
link changes an existing competency answer. Choose No or Not sure on the
compatibility question. A negative or uncertain answer makes the route major
and requires the Ontology Owner's sign-off. Check the route with the reviewer before editing the graph.

Run the same check with `--verify-term-change "$plan"` to regenerate the plan
and compare it with the saved file. It includes the source package and form
evidence, including the preview marker when present. Keep it with the request
and restrict access as you do for the filled form. Use the project approval
and graph change procedure after the review. [Change the owning graph](../HOW-TO-UPDATE.md#change-the-owning-graph)

## Check a KGCL change file

Run `python -m ds_business_process.intake normalize-kgcl "$changes"` to
validate a UTF-8 Knowledge Graph Change Language file. The command writes
the normalized statements to standard output. It accepts the eight
statement forms used by the predecessor workflow. These cover
synonyms, definitions, renames, edges, and node creation. Use CURIEs for
identifiers. The command preserves the predecessor's reversible encoding
for straight apostrophes. Current intake approvals use the RDF changes in
the saved JSON plan.

## Check the approval record

After the reviewer has checked the plan, record the decision and the signers'
exact approval words in a JSON file in the operator directory. Use these fields.

| Field | Value |
| --- | --- |
| `format` | The number `2`. |
| `outcome` | `approved`. A rejected or deferred decision cannot stage a patch. |
| `scope` | `reference` for an unmarked package or `rehearsal` for a marked preview. |
| `proposalSha256` | The SHA-256 of the saved plan file, including its formatting. |
| `decision` | The project decision ID for a reference change, or a training ID such as `TRAINING-1` for a rehearsal. |
| `signatures` | An object keyed by the roles listed in the plan. A term change requires `data-owner` and `architect`, with `ontology-owner` for a major change. A new measure also requires `domain-confirmation`. Use exactly the roles shown. Each entry has `name`, `date` in YYYY-MM-DD form and `words` as approved. |

Add `--approval "$approval"` to the command with `--verify-term-change "$plan"`.
The checker verifies that the plan can be regenerated and that the record
identifies those exact bytes and includes every required role. Check the
decision and signers through the project's approval procedure. Keep the
approval record with the plan and restrict access as you do for the filled form.

To retain a copy of the checked approval for review, add
`--retain-approval "$retained"` to the plan verification command. Use a new
file in the operator directory outside the checkout, bundle and intake pack.
The command copies the verified record byte for byte, including the signed
words. Run patch staging separately.
[Decision and change procedure](../HOW-TO-UPDATE.md#change-the-owning-graph)


## Trace the earlier propose and apply commands

The table below gives the current procedure for each earlier intake command and approval record. The file-by-file trace is part of the migration map, which stays with the ontology maintainer and does not ship (DSBP-DEC-0431). The predecessor could apply several approved proposals, rebuild packages and commit the result in one command. The current procedures stage an individual verified plan. Use source review and the release procedure for changes that depend on one another.

| Earlier step | Current procedure |
| --- | --- |
| Validate and route a signed request | [Save the checked request](#save-a-checked-request-for-proposal-review). Use the same intake pack, package and form during verification. Follow [the request route](../HOW-TO-UPDATE.md#route-the-request) for a KPI, term change, process-map request, reference item, domain activation or new module. |
| Write a proposal with its exact changes and approval evidence | Keep the JSON plan, its exact RDF change or typed request data, the source commit and any prerequisite decisions. Use [the approval check](#check-the-approval-record) to confirm the plan digest, scope, route and required roles. Retain the exact decision and signed words separately. [KGCL format check](#check-a-kgcl-change-file) |
| Reject conflicts, mixed changes and replays before writing | Verify each plan against the current selected package before staging. If an earlier change affects the plan or its dependencies, regenerate it and obtain fresh review. Check the patch against the clean source checkout before applying it. Keep the earlier approvals and patches for the comparison. |
| Stage the source change and compare the rebuilt graph | For a measure term change, use the [source patch procedure](#stage-a-source-patch-for-a-measure-term-change) and [graph comparison](#compare-two-built-kpi-graphs). Use the dedicated procedures below for process changes, deployment records and new modules. Keep staged files outside the original inputs. |
| Version packages and verify the replacement | Apply the approved source change through the [owning-graph procedure](../HOW-TO-UPDATE.md#change-the-owning-graph). Use the dependency report to stage the affected versions. Rebuild the catalog, projection inputs, intake pack and viewers for the new index. Run competency, shapes and release checks on the proposed selection before using it. [Bundle checks](../HOW-TO-UPDATE.md#check-a-replacement-bundle) |

The table below names the current tests for each behavior of the predecessor's intake tests. Replay the original tests at the pinned 1.2 commit for the earlier command contracts.

| Behavior | Current test coverage |
| --- | --- |
| Route a checked request and verify approval for the exact plan | `test_term_change_plan.py` covers change severity, sign-off roles and the exact plan digest. `test_linked_kpi.py` covers linked prerequisites and the refusal to emit a patch after a failed rebuild. |
| Represent supported changes and recover them from rebuilt RDF | `test_kgcl.py` checks supported statements against the official grammar. `test_compare_terms.py` covers round trips and refuses RDF differences outside the supported changes. `test_source_patch.py` checks source scope and the data recorded for review. |
| Add a Core process or area and verify its scope | `test_core_process_plan.py` checks placement through level six and binds the approved prerequisite. `test_compare_core_process_map.py` checks that rebuilding preserves existing terms. `test_package_impact.py` checks affected versions and their dependencies. |
| Activate a domain or stage local responsibilities | `test_domain_activation.py` checks that the settings edit preserves unrelated content. `test_process_responsibility.py` checks roles and assignments against live processes and registered evidence. `test_linked_kpi.py` verifies the exact activated domain and approved Core prerequisites before planning a measure. |
| Add a deployment system or replica | `test_reference_item.py` checks names, evidence, the declared source system and exact source table. The comparison recovers the addition and refuses unrelated edits. |
| Add a measure and hand off related requests | `test_new_measure.py` checks the authoring facts, exact approval, and Value Stream and deployment export. `test_linked_kpi.py` checks prerequisites and the staging route after a signed plan. Replay the former suite for automatic multi-package changes and rollback. |
| Register a module | `test_intake_pack.py` covers vocabulary, reference-table and specialist routes. It checks evidence, exact approval and registration against the selected package versions. |

The previous one-command apply, grouped conflict scan and automatic commit stay with the frozen tool. The current patch procedure stops before changing the checked source. Apply the patch only through the approved change process. The check for an approved package and the authority to load it into stores are separate steps.

## Review suggestions before signing a form

Use an unsigned JSON form, its verified intake pack, and the selected
package with its staged skill receipt. Keep the prompt, response and
choices in the operator's restricted directory. Use only an assistant that
the project has approved to receive the draft. Record `assistant`,
`approved_by`, `approved_on` and `asked_on` in a local authorization JSON file.
Use YYYY-MM-DD for both dates.

Run `python -m ds_business_process.intake manual-suggestions prepare` with
`--form`, `--authorization`, `--source`, `--index`, `--pack` and `--out`.
Set `--out` to a new private prompt file. Use the same settings,
deployment and preview options as the form check. This command reads the
verified skills and saves the prompt without sending it.

Give the prompt to the approved assistant and save its JSON response.
Review each suggestion. In a separate JSON object, record `true` to
accept or `false` to decline, keyed by question ID. Include every
suggestion. An accepted empty list clears a free-text list answer.

Run `manual-suggestions record` with the same inputs. Add `--prompt`,
`--response` and `--choices`, and set `--out` to a new operator directory.
The command compares the prompt against the current unsigned form and
selection. It writes `form.json` and `evidence.json` together and keeps
the original form. Sign the reviewed form before checking a proposal.
Use its evidence file with the proposal for the separate approval step.

### Request suggestions from an approved provider

Use the same prepare and record procedure for a direct call. Add
`provider`, `model`, `endpoint`, `key_env` and `profile` to the local
authorization JSON. Select `anthropic`, `openai` or `databricks`. Set
`endpoint` to the approved HTTPS address and set `asked_on` to today's
date. Set `key_env` to the environment variable name that contains the
credential and leave `profile` empty. For a named Databricks profile,
leave `key_env` empty. The workspace and serving endpoint in that
profile must match the approved address.

Prepare the prompt and inspect it before sending. Replace `prepare` with
`request`, add `--prompt "$prompt"`, and set `--out` to a new private
directory. The command checks that the current form, reference selection and
authorization produce the saved prompt. It sends one request and writes
`response.json` and `receipt.json` into that directory. The receipt records
the requested model, the version it reports and the prompt and response
digests. It contains no credential.

Make the same explicit choices as in the manual procedure. Run
`manual-suggestions record` with the saved response and add
`--receipt "$receipt"`. The command checks that the receipt and response
match the verified prompt before it writes the reviewed form.

## Check saved suggestion evidence

Keep the suggestion record and the filled JSON form in the operator's
restricted directory. Run `python -m ds_business_process.intake audit-suggestions
"$form" "$evidence"` with the same Python environment as the intake check.

The command accepts the predecessor's format 1 suggestion record. The record
names the provider, the person who authorized its use, the approval and call
dates, the skills and their digests, the prompt and response digests, and
each person's recorded choice. The format recognizes `anthropic`, `by-hand`,
`databricks` and `openai`. For an operator-mediated call, use `by-hand`, give
the assistant's name and leave the endpoint empty. A provider call names its
model and endpoint. The approval date must be on or before the suggestion
date. List each skill path and each question once.

Select the form and record from the same request. The predecessor format names
the form type, and the result identifies the exact pair you supply by SHA-256.
For each question, it checks whether the answer in the evidence matches the
recorded choice. An accepted suggestion records the suggested answer.
A declined suggestion can record the original answer or the proposed answer
in the predecessor format. The audit reports whether the form contains that
recorded answer. It also checks the format of the stored digests. Retain the input files for the answer values and
reasons. Use the project's signed-plan approval procedure for any source change.

To include this evidence in a proposal, add `--suggestion-evidence "$evidence"`
when creating the plan from the JSON form. The plan carries the audit summary,
including both digests and the choices. Pass the same evidence file during
plan verification, approval retention and source staging. A change to either
input changes the summary and requires a new plan review. An approved Core
plan can still serve as a prerequisite for a linked KPI request.

For a rehearsal, use the [fictional term-change form](examples/onboarding/suggestions/form.json)
and its [saved suggestion record](examples/onboarding/suggestions/evidence.json).
The audit reports an accepted label suggestion and a declined alias
suggestion. Both answers match the choices recorded in the evidence.
The sample already contains the training choices. It supplies no
authorization for a reference change.

## Trace the earlier AI intake workflows

The table below gives the current procedure for each of the predecessor's optional AI stages. Start from the verified intake pack. An operator selects the approved assistant for a request. The proposal and approval procedures use the reviewed answers and evidence.

| Earlier workflow | Current procedure |
| --- | --- |
| Suggest an answer before signing | [Prepare and review suggestions](#review-suggestions-before-signing-a-form). The operator keeps each choice and the original unsigned form. The [saved evidence audit](#check-saved-suggestion-evidence) checks the choice and recorded answer. Include the same evidence with the signed answers when verifying and staging the proposal. |
| Draft a module with new modelling | Use the [five specialist draft files](#check-a-specialist-module-draft). Verify namespace ownership, dependency scope, competency answers, failing shape examples, signer summary and reasoning. Keep the mechanical result with the actual draft submitted to review. |
| Review a model-assisted draft and bind it to approval | [Bind an independent design review](#bind-a-specialist-design-review-to-its-proposal) to the form answers and mechanical report. Use distinct model families when both actors are models. Retain provider approval, model identity, skills and prompt and output digests. Obtain the three required role approvals before registration. |

The [direct suggestion command](#request-suggestions-from-an-approved-provider) and [specialist drafter](#request-a-specialist-draft-from-an-approved-model) use the current provider adapter. The [direct specialist review](#request-an-independent-specialist-review) uses the same provider adapter. Keep former configurations and service evidence with the protected predecessor. Live endpoint and authentication rehearsal remains open.

## Stage a source patch for a measure term change

For a plan that changes a measure label, definition, aliases or informed-process
links, add `--stage-source-patch "$patch"`
to the command with `--verify-term-change "$plan" --approval "$approval"`.
Include `--with pyshacl==0.40.2 --with pyyaml==6.0.3` in the uv dependencies.
Use a new patch file outside the checkout and bundle. The local checkout must
hold the Git commit recorded in the plan.

The command rebuilds the selected package from that commit and rehearses the
edit in a private source copy. It gives you a Git patch when the rebuilt KPI
graph matches the approved change. A rename by itself edits its ready source
row. To change a definition, aliases or informed-process links, select a package built with
the delivery term-change register. The patch records those edits in that
register and updates the generated process-link table when needed. Its header
gives the source commit, decision, proposal and approval digests, and scope.
For a reference change recorded in the term-change register, use a selected
source commit that contains its project decision. Review the patch and check it with
`git apply --check "$patch"` in an isolated checkout of the selected commit.
Use the project's decision and change procedure before applying the patch.
Use a patch for a marked preview in a disposable checkout for rehearsal.
Pass `--rehearsal-term-changes` to the delivery builder when that patch
adds a training decision to the term-change register.

A Core or KPI source patch reads and updates the migration map
(`../migration/`): the approved lists, measure IDs and process links. Git
stopped tracking the map, so only a selected commit from before then holds
it. For a later commit, the command copies the map of your checkout into the
private source copy, without the tracked skill receipt. The patch header then
says `Migration map: the local copy, not the selected commit`. If neither the
commit nor your checkout holds the map, the command stops with exit status 2
and says why.

For a definition change, enter the source IRI and the page, table or section
that supports the revision. Use a public bibliography record owned by KPI,
Core or Party. If the source is new, register and check the publication before
building the package for the proposal. The reviewer verifies that the cited
passage supports the new meaning. Enter any existing citation IRIs that no
longer support the measure. The patch preserves the locator, adds the reviewed
citation when needed and removes only the direct citations you list. It keeps
the bibliography records and the citations from other subjects. [Change the owning graph](../HOW-TO-UPDATE.md#change-the-owning-graph)

## Compare two built KPI graphs

Run `python -m ds_business_process.intake compare-term-changes "$before" "$after"`
with `rdflib` available. Set `before` and `after` to two KPI Turtle files that
share the same package basis. For example, compare the working graph before
and after a source patch has been applied and rebuilt.

The command prints JSON with the file digests and the exact values removed and
added for each measure. It ignores differences in blank-node labels. It refuses
changes outside measure term editing, including version metadata, units and
measured-process assignments. A citation change must accompany a revised
definition. Use the comparison to check the rebuild against the saved plan
before submitting it for review.

## Review links for a KPI with prerequisites

Use `python -m ds_business_process.intake resolve-kpi-links` to compare the
KPI form's original choices with the choices after a domain activation
or Core process-map change. Build an intake pack for each selection.

Pass the original form, then `--prior-source`, `--prior-index` and
`--prior-pack` for the original selection. Pass `--source`, `--index`
and `--pack` for the updated selection. Use `--prior-settings` or
`--settings` for the respective operator settings files. Use
`--prior-preview` or `--preview` with the respective marked preview.

The command matches missing choices by name and keeps an inactive
domain's original ID when it becomes active. It refuses an ambiguous or
unsettled link. If all links resolve, it prints a JSON review record with
the choice IDs, the original form hash and both selection hashes. It
reports any remaining completeness or signature checks. Keep the original form and
use the review record to confirm the links with its signers before
preparing an approved measure proposal.

To verify a linked domain activation, pass the signed JSON or Excel form
with `--domain-activation-form`. Include `--with tomlkit==0.14.0` in the
uv dependencies. The command reproduces the settings from the signed
form, compares them byte for byte with the updated settings, and records
the domain ID and form hash. Linked Core process changes still need their
own approval evidence.

To verify that evidence, pass `--core-prerequisite PLAN APPROVAL`. Use the
saved Core proposal for the prior pack and its matching approval record.
The command checks the proposal against the original process-map
request, checks the approval, and compares the updated Core graph with
the approved additions. The record lists the linked choices and hashes
of the proposal, approval and both Core graphs. Use both evidence options
for a KPI that depends on both kinds of change.

For several Core changes, repeat `--core-prerequisite PLAN APPROVAL` in
application order. Between each pair, supply the package selection that
the earlier change produced with `--core-intermediate SOURCE INDEX PACK`.
Apply the domain activation before building the intermediate intake packs.
Use the updated operator settings in each of those packs.
If the first Core plan was checked after the domain activation, use
`--core-start-pack` for the original packages rebuilt with those updated
settings. Every Core approval must supply a linked choice or a prerequisite
that a later linked change needs.

Use those same pack and evidence options with `check --authoring "$authoring"`
and either `--propose-new-measure "$plan"` or `--verify-new-measure "$plan"`.
Pass the original signed KPI form each time. The plan records its answers
and file hash. The proposal uses the verified choices to build the measure.
Verification and source patch staging repeat the prerequisite checks and
compare the entire plan before accepting the measure approval. Keep the
original forms, packs and approval records so reviewers can repeat the check.

## Stage a domain activation

Copy the intake settings to the operator directory and build the pack with
that settings file. Use a domain activation form signed by the Domain Owner
and Architect. Run the form check with `--settings "$settings"` and
`--stage-domain-settings "$updated"`. Include `--with tomlkit==0.14.0` in
the uv dependencies. Set `updated` to a new file outside the source, bundle
and intake pack.

The command activates the named domain or adds it. Use the domain ID or an
unambiguous label to activate an existing domain. The staged file keeps
other settings and comments. Review the new file and rebuild and verify the
intake pack with it before using the updated choices.

Use `python -m ds_business_process.intake compare-domain-settings "$settings" "$updated"`
to get the settings digests and the activations in JSON. This comparison runs
with the Python standard library. It refuses removals, deactivations, changes
to active domains and edits outside domain activation.

## Stage a deployment reference item

Build an intake pack with the current deployment Turtle file. Fill out the
reference item form and record the Data Owner and Architect sign-offs. For a
replica, select the source system, the exact source table and the document
that records the replica. The source table must already be in the deployment.
If the graph already records a system for that table, the selection must agree.
For a table without that record, check the system and table against the
document before signing.

Run the form check with the same package index, intake pack and deployment
file. Add `--stage-reference-item "$updated" --item-namespace "$namespace"`.
Set `updated` to a new Turtle file outside the source, bundle and intake pack.
Use an HTTP or HTTPS namespace that the deployment owns, ending in `/`.

The command validates the staged graph against the selected packages. The
replica relationships record the declared source system and table. Observed
lineage requires separate records of the versions or activity. Review the
new file before using it to rebuild and verify the intake pack. [DCAT 3 qualified relationships](https://www.w3.org/TR/vocab-dcat-3/#qualified-forms)

To recover the facts for review, run `python -m ds_business_process.intake compare-reference-items`
with the old and staged deployment files as the two positional arguments.
Pass the same `--source`, `--index`, `--item-namespace` and, for a preview,
`--preview`. The JSON output records the two file hashes and the recovered
facts. The comparison refuses any graph change outside the one addition.
Keep the signed form with the review record.

## Prepare a Core process-map change for review

For a new business area, process or step, use the process-map request.
In P2 select the Core parent or new-area option for each entry. In P3
give a one-sentence definition for each Core addition. Put any scope note
on a separate line. In P7 give the IRIs of public evidence already registered
in Core. In P8 select the business area if the parent does not identify
one area unambiguously.

With the Process owner and Architect sign-offs, run the form check with
`--propose-core-process-map "$plan"`. Review the proposed parent, level,
and business area for each addition. The plan marks an area chosen in P8 that
differs from the area Core would inherit. It reports an unresolved comparison
when Core cannot identify a single current area. Check that the P7 sources
support each addition. The plan lists later steps and deployment responsibilities
that depend on Core changes. Its process
identifiers are assigned when the changes are prepared for the source build.

Use `--verify-core-process-map "$plan"` to check the saved plan against the
same form and package selection. Add `--approval "$approval"` to verify the
exact decision record and sign-offs. Add `--stage-source-patch "$patch"` to
rebuild Core locally and prepare the reviewed additions as a Git patch. The
patch includes any competency answers affected by the new terms.

For reference changes, add the exact plan and approval SHA-256 digests to
the decision row in the current working checkout before staging. Write
`Proposal SHA-256` and `Approval SHA-256` followed by a space and the
corresponding digest in backticks.

The selected package still determines the source snapshot for the patch.
After applying the patch, run `scripts/check-dsbp.sh` before opening the pull
request.

Compare the built Core graphs with
`python -m ds_business_process.intake compare-core-process-map before.ttl after.ttl`.
Use graphs built from the same package basis. The command reports the decision
and the added RDF statements. It rejects other edits to the graph.

## Stage roles and responsibilities from a process-map request

Build an intake pack with the current deployment Turtle file. Include the
documents that support the request as bibliography records in that file or
in the selected reference packages. Give their exact IRIs in P7.

For a new role, enter its name in P1 and select the new-role option in P2.
Add the same name and its definition in P5. For responsibility assignments,
use an existing Core process ID as context in P1 or add the ID in P6. In P6
give the process ID, the role's exact name or IRI and the RACI level on each
line. Use a standard CSV quoted field if a role name contains a comma.

Record the Global Process Owner and Architect sign-offs. Run the form
check with the verified packages and the same deployment file. Add
`--stage-process-responsibility "$updated" --item-namespace "$namespace"`.
Use a new Turtle file for `updated` and an HTTP or HTTPS namespace owned by
the deployment for `namespace`. It must end in `/`.

The command validates the new graph with the selected Organization shapes.
Review it and rebuild the pack to offer the new roles on later forms.
If the request needs a new Core process or business area, approve and
build that Core change first.

Run `python -m ds_business_process.intake compare-process-responsibility`
with the previous and staged Turtle files. Pass the same package index,
source, item namespace and preview option. The result gives the added roles,
assignments, supporting documents and input hashes for review.

## Prepare a vocabulary module for review

Use the new-module form and choose the vocabulary pattern. Give each term a
definition, optional aliases and at most one broader term in the requested
vocabulary. List the source documents in N12. Ask the Data Owner, Ontology
Owner and Architect to sign.

Run the form check with `--propose-new-vocabulary "$plan"`. Use a new file
outside the source checkout, package and intake pack. The proposal records
the proposed module key, term keys, aliases, hierarchy and cited documents
against the exact package selection. The first module release is a major
release at `1.0.0` and requires the Ontology Owner's approval. Adding the
module is a minor change to the bundle.

Use `--verify-new-vocabulary "$plan"` with the same inputs to compare the
saved proposal. Add `--approval "$approval"` to check the recorded decision
and required signatures. Before authoring the module, review its ownership,
sources and competency questions. Follow the [module onboarding steps](../../skills/ontology/references/new-module.md).

## Stage vocabulary source files

Before asking for approval, add `--vocabulary-evidence "$evidence"` to the
proposal command. In the evidence JSON, give `format` the value `1`. Under
`definitions`, give `@scheme` and every proposed term key one `source` IRI
and a `locator` such as a heading, table or page. Use the proposal to find
the keys. Select public bibliography records that already exist in the
reviewed packages. If a record is missing, register and check it before
building the package selection for the proposal. The reviewer checks that
each located passage supports its definition.

Save the proposal to a new file with its evidence included. After the three
signers approve it, run the same check with
`--verify-new-vocabulary "$plan" --approval "$approval"`, the same
`--vocabulary-evidence "$evidence"`, and
`--stage-vocabulary-source "$archive"`. Include `--with pyshacl==0.40.2`
in the uv dependencies. Use a new local ZIP file outside the source, pack
and bundle.

The command checks the vocabulary with SHACL. It compares the names,
definitions and broader terms returned by the query with the proposal. The ZIP holds Turtle and shapes,
the query and expected answers, the source package pins, and the original
proposal and approval records. Keep the ZIP with the private approval
records. Use the source files in the
[project's module registration procedure](../ontology/MODULES.md#register-an-approved-module).
The module enters the bundle when its registration, checks and review pass.

## Prepare a vocabulary registration patch

After approval, use the same check with
`--stage-vocabulary-registration "$patch"` in place of
`--stage-vocabulary-source "$archive"`. For a reference request, record
the exact proposal and approval SHA-256 digests under the approved
decision in the working decision register. Use `Proposal SHA-256` and
`Approval SHA-256` followed by the corresponding digest in backticks.
A preview instead requires a training decision.

The patch adds the source, shapes, working manifest, README and source
changelog. It registers the module, its projection prefix and its query,
and updates the citation answers. Review the patch and run
`git apply --check "$patch"` in an
isolated checkout of the commit named in the patch. Apply the reviewed
patch to a branch from that commit.
Use the [registration procedure](../ontology/MODULES.md#register-an-approved-module)
for the module table, guides, complete preview and tests.

## Prepare a reference-table module for review

Use the new-module form and choose the reference-table pattern. Select
one class in N8 and list its properties in column order in N9. For each
item in N10, give the values in the same order in N11. Separate values
with a vertical bar. For a property that links to an item, use its IRI,
name or local key. Use the IRI if the name or key could refer to several
items.

Run the form check with `--propose-reference-table "$plan"` and a new
output file outside the source checkout, package and intake pack. The
proposal records the exact class, ordered columns, values and dependency
pins. A value must fit the selected datatype or resolve to one current
item in the property's range.

Use `--verify-reference-table "$plan"` with the same inputs to compare the
saved proposal. Add `--approval "$approval"` to verify the decision and the
three required signers.

## Stage reference-table source files

Add `--reference-table-evidence "$evidence"` before saving the proposal
for approval. In the evidence JSON, use `format` with value `1` and
an `items` object keyed by the proposed item identifiers. Give each key
a public bibliography `source` IRI from the selected packages and a
`locator`. Review the located passages with the proposed rows.

Verify the saved proposal with the same evidence file and approval.
Add `--stage-reference-table-source "$archive"` and include
`--with pyshacl==0.40.2` in the uv dependencies. Use a new local ZIP file
outside the source, package and intake pack. The command checks new rows
against the exact package shapes and compares the query results with the
proposal. It verifies the current public source for each row. The ZIP contains the table, shapes, query, expected answers and
review records.

A class with a fixed allowed list needs a decision by its owning module
before it can accept new entries. The sample Product form demonstrates
intake. The current Party shape limits that class to its named products
and refuses the sample's proposed additions. Follow the
[module registration procedure](../ontology/MODULES.md#register-an-approved-module)
for source files that pass the checks.

## Prepare a reference-table registration patch

Use the verified reference-table check and evidence file with
`--stage-reference-table-registration "$patch"` in place of the source
archive option. Use a new patch file outside the checkout, package and
intake pack. For a reference request, record both digests in the decision
register as described in the
[vocabulary registration instructions](#prepare-a-vocabulary-registration-patch).

The command runs the selected package shapes again before writing the
patch. It records the evidence packages and other direct dependencies,
adds the competency query with its dependency closure and updates the
edition's citation answers. Apply the reviewed patch as part of the
[project's registration procedure](../ontology/MODULES.md#register-an-approved-module).

## Check a specialist module draft

For a new-modelling request, ask the specialist for five files.
Use the module namespace for model terms and its `shapes/` namespace for
named shapes. Give each class and property an English label, definition
and a public source IRI from the selected dependencies.

| File | Contents |
| --- | --- |
| `model.ttl` | The proposed classes, properties and named individuals. |
| `shapes.ttl` | SHACL Core constraints scoped to the proposed module. |
| `questions.json` | A list of `id`, `question`, `sparql` and `expected` records. Use ASK with a boolean answer or SELECT with named result variables and expected rows of strings. |
| `examples.json` | `pass` contains passing Turtle. `fail` lists `id`, `breaks`, `shape`, `add` and `remove` records for changes that break a named shape. |
| `summary.json` | One `term` IRI, `meaning` and `example` for each class, property and named shape. |

Use `https://example.org/ds-bp/draft/<module>/` for example subjects.
Give each named shape a focus node in the passing graph. Refer to a
draft term or example in each competency query. Start each question ID
with a letter. Use up to 20 letters, digits, hyphens or underscores.
Use IDs that differ even when written in lowercase. Keep the example graphs
with the draft evidence. The packaged ontology
uses the model and its shapes.

Run `python -m ds_business_process.intake check-module-draft "$draft"`
with `--module "$module" --source "$bundle" --index "$index" --out "$report"`.
Add `--requires "$dependency"` for each direct dependency and `--preview`
for a marked preview. Include `--with pyshacl==0.40.2 --with owlrl==7.6.2` in the uv
dependencies. Use a new report file outside both input directories.

The checker runs OWL 2 RL on the dependency closure, then on the same
reference with the draft and its passing examples. It checks for
contradictions and new statements about existing terms. An inference from
an existing inverse or symmetric property can link back to a new term.

The report records the exact source commit, dependency pins, file hashes,
competency results, failed-shape examples, summary and reasoning check.
It also records the checker hashes and tool versions.
Carry it into independent review and approval before registering the module.

### Request a specialist draft from an approved model

Start with an unsigned new-modelling form. Record `name`, `family`,
`provider`, `model`, `endpoint`, `approved_by`, `approved_on`,
`asked_on`, `key_env` and `profile` in a private authorization JSON file.
Use the same provider credential fields as for a
[direct suggestion request](#request-suggestions-from-an-approved-provider).
Set `asked_on` to the date when the draft will be requested.

Run `python -m ds_business_process.intake request-specialist-draft prepare`
with `--form`, `--source`, `--index`, `--authorization` and `--out`.
Add `--requires` for each direct dependency and `--preview` for a marked
index. Use a new private prompt file. This prepares the exact form answers
and dependency vocabulary with the verified instruction files. Inspect
the prompt before sending it.

Rerun with `request`, add `--prompt` for the saved file and set `--out`
to a new private directory. Include `--with pyshacl==0.40.2` and
`--with owlrl==7.6.2` in the Python environment. The command compares the
saved prompt before it calls the approved provider. A passing draft folder
contains the five files, `mechanical-check.json`, `drafter.json` and the
raw `response.json`. The `drafter.json` file supplies the drafter actor
record for the independent review. If a mechanical check fails, the
command leaves no draft folder.

Have a distinct specialist review the checked draft before collecting
signatures. Use the next section to record the review.

### Request an independent specialist review

Use the checked draft directory and its original drafting prompt. Give
the reviewer a separate provider authorization with a distinct model and
family. Use the same form, package index and dependency list. Run
`request-specialist-draft prepare` with `--review-draft` and
`--drafter-prompt`, and set `--out` to a new private review prompt.

The command checks the drafted files against the saved response, the form
and package against the original prompt, and the exact saved mechanical
result. Inspect the new prompt. Run `request` with the reviewed prompt
and choose a new private output directory.

A passing review creates `review.json`, ready for the proposal steps
below. A hold exits with status 1 and retains the findings in
`hold.json`. Both preserve the provider response. Record the role
approvals separately after the independent review.

## Bind a specialist design review to its proposal

Give the design reviewer the form answers, the five draft files and the
mechanical check report. Record the review in JSON. Use format 2 for new proposals that
use a model. To verify a saved format 1 proposal, use its original review
file. Verification compares the saved proposal byte for byte. It cannot
determine when someone created that file. Use the original approval
records when accepting a format 1 model review. If its mechanical report
names an earlier checker, verify with that checker in its original
source checkout. To use the current checker for a new proposal, rerun the
mechanical check and obtain approval on the rebuilt proposal.
Use `answerSha256` for the SHA-256 of the form's answer map serialized as
UTF-8 JSON with sorted keys, compact separators and literal Unicode. Use
`checkSha256` for the exact mechanical report file's SHA-256.

Record `drafter` and `reviewer` with `name`, `kind` and `family`.
Use `human` or `model` for `kind`. Give a model's family, or use an empty
string for a human. Use different people or assistants. If both are
models, use different families. Record `reviewedOn` in YYYY-MM-DD form,
the review location in `recordedIn`, `verdict` of `PASS` and a `findings`
list. For each finding, record `finding` and `resolution`.

In format 2, add an `execution` object to each model actor. Set `provider`
to `anthropic`, `databricks`, `openai` or `by-hand`. Give `assistant`,
`model`, `model_version` and `endpoint`. For `by-hand`, supply the
assistant name and leave the endpoint empty. Record the model and version
if known. For a provider call, supply the model name and an HTTPS endpoint
without credentials, query or fragment. Leave the assistant field empty.

Record `approved_by`, `approved_on` and `asked_on`. Use YYYY-MM-DD dates.
Provider approval comes before or on the day of the call. The call comes
before or on the day of the review. When both actors are models, run the
drafter first and use distinct models or assistants and distinct outputs.
Give each skill's relative `path` and `sha256` under `skills`. Record
`prompt_sha256` and `output_sha256` as operator attestations of the exact
prompt and output bytes. The command checks the record's format, dates
and consistency. The operator attests to the provider, identities,
approval and file digests. The command does not contact the provider or
read the prompt, output or skill files. The mechanical report separately
verifies the five submitted draft files. Human actors use the same three
fields in both formats.

Keep the original review file with the operator's approval records.
Format 2 proposals preserve the actor names, kinds and families and bind
the full review file by SHA-256. The execution details stay in that file.
Keep credentials and raw prompts and outputs out of the review file.

Run the signed new-modelling form check with
`--propose-module-draft "$proposal"` and the three review inputs
`--draft-folder "$draft" --draft-check "$report" --draft-review "$review"`.
The command reruns the mechanical checks. It binds the five file hashes,
the design review and the source selection to the proposal.

Verify the saved proposal with `--verify-module-draft "$proposal"` and the
same inputs. Add `--approval "$approval"` to check the Data Owner,
Architect and Ontology Owner signatures on the exact proposal. Use the
verified proposal and review records in the project's new-module process.

## Prepare a specialist module registration patch

Run the verified specialist draft check with
`--stage-module-draft-registration "$patch"` and the signed approval.
Use a new patch file outside the checkout, package, intake pack and draft
directory. If the checker changes, make a fresh report and have the
reviewer record its new digest before verifying the proposal.

The patch adds the approved model and shapes to the package source.
It adds a projection prefix for the module namespace and registers each
approved question and its expected answers. It keeps
the passing example and the examples that break shapes in the regression
fixtures. From the source checkout, the question runner verifies the
registered question, answer and fixture digests. It checks the examples
against the package.

Review and apply the patch in a clean checkout of the exact source
commit named in the proposal. Then build the package and replay its
competency questions. For reference requests, record the proposal and
approval digests as described in the
[vocabulary registration instructions](#prepare-a-vocabulary-registration-patch).

## Verify a registration after applying its patch

After applying a registration patch, repeat the signed proposal check
with `--verify-module-registration "$checkout"` in place of the patch
output option. Point `$checkout` to the source tree where you applied the
patch. Keep the original package index, form, evidence and approval as
the inputs to the check.

Apply the patch to the source commit named in the proposal. Run this
check before editing registration files or adding files to the module
folder. It compares the registered files with the bytes
generated from the approval and checks the new module directory for
extra files. Then follow the
[project's registration procedure](../ontology/MODULES.md#register-an-approved-module)
to finish the release checks.

Use `--verify-module-source "$checkout"` to check the same approved
module after other registrations have changed the shared files. Use the
original signed proposal and its inputs. This check compares the model,
shapes and module regression files. Run it with the combined package
checks to validate the current manifests and registry.

## Rehearse a module registration

Use a marked preview built from a source commit that renders a new
module's README. Prepare a module plan and a training approval as in the
registration steps above. Repeat the verified proposal command with the
same form, pack, evidence and approval. Add
`--rehearse-module-registration "$work"`. Use a new operator directory
outside the checkout and bundle. Include `--with pyyaml==6.0.3` and
`--with pyshacl==0.40.2` in the uv dependencies.

To review the planned files first, stage the registration patch and run
`git apply --stat "$patch"`. The rehearsal applies its patch to a detached
checkout of the selected commit in a private Git repository. It verifies
the installed registration and builds the guides. It checks the generated
guides and verifies every approved registration file again before it
builds the preview and runs the registered competency questions. Keep `registration.patch`, `rehearsal.log` and the preview index
from the work directory with the rehearsal evidence. If the run fails
after creating the work directory, it keeps the partial outputs and
records the failure in the log. Use a new directory for a retry.

For a worked example, use the [training vocabulary form](examples/onboarding/vocabulary.json)
and [source locators](examples/onboarding/evidence.json) with a preview that
contains the EIA glossary citation. Create the approval with scope
`rehearsal`, a training decision ID, and the SHA-256 of the plan generated
from those inputs.

The [specialist training form](examples/onboarding/specialist/form.json)
and [draft files](examples/onboarding/specialist/draft) link three
fictional refinery areas to Core processes. The EIA glossary supplies
context on refinery terminology. The example keeps its fictional rows in
the regression fixtures. The shape checks that each target is a SKOS
concept with a Core process ID in the Core concept scheme.

Run `python -m ds_business_process.intake check-module-draft` with the
draft directory, `--module sample-area --requires core --preview`, and
the selected preview's `--source` and `--index`. Use `--out "$report"`
to save the report. Include `owlrl==7.6.2` among the uv dependencies for
these specialist checks.

Copy the [fictional review record](examples/onboarding/specialist/review.json)
to your operator directory and replace its zero `checkSha256` with the
SHA-256 of the new mechanical report. Keep the sample form's answers
unchanged for this rehearsal. Follow the [specialist review procedure](#bind-a-specialist-design-review-to-its-proposal)
to create the proposal from the report and review.
Create a training approval with scope `rehearsal` and the proposal's
digest. Repeat the verified specialist proposal command with the same
draft inputs, `--preview` and `--rehearse-module-registration "$work"`.

## Practice with a filled form

Run the same check on any of these JSON files. The requests, source descriptions
and signatures are fictional. Choices that refer to the ontology use 1.0 terms.

- [Customer domain activation](examples/customer.domain-activation.json)
- [Blend planning process request](examples/sample-blend-planning.process-map-request.json)
- [Pricing coordinator role request](examples/sample-pricing-coordinator.process-map-request.json)
- [Equipment vocabulary module](examples/sample-equipment-terms.new-module.json)
- [Product reference table module](examples/sample-products.new-module.json)

The built pack also includes two measure examples in JSON and Excel. Open
`examples/crack-spreads-pricing.xlsx` to see a market benchmark. Open
`examples/rm-margin-per-barrel.xlsx` to see a financial measure. The renderer reads
their definitions and classifications from the selected KPI package. The
[example specification](examples/examples.toml) supplies the fictional deployment answers.

The financial example shows how Finance uses a result that measures Refining.
Section 1 checks the area that uses the measure. Section 4 records the work the
measure evaluates. [EIA financial terms](https://www.eia.gov/finance/performanceprofiles/terms.php) · [CVR Energy results](https://www.sec.gov/Archives/edgar/data/0001376139/000137613923000044/exhibit991-cviq22023earnin.htm)

For a replica request, enter the new table's `catalog.schema.table` name and select its source system, its exact source table and the document that records the replica. Those choices are absent from the company-neutral preview. If the choices are unavailable, send the table and source details to the deployment maintainer. [Databricks Unity Catalog object hierarchy](https://docs.databricks.com/aws/en/data-governance/unity-catalog/securable-objects)

## Use the intake command from the source checkout

The intake command groups the existing build, check and shared-folder tools.
Use `python -m ds_business_process.intake build` with the same source,
index and output options as the pack builder. Use the `check` command
with the same source, index, pack and file options as the answer checker.
Use `folders` with a shared directory and `--pack`. Add `--help`
after a command to see its options. Use the dependencies shown above
for the operation you run. The 1.0 build uses `--verify` to check an existing pack.

To save a check report, first copy the filled form to the operator directory.
Run `check` with `--report`. The command saves the report beside the
answer file. A JSON file named `request.json` produces
`request.check.txt`. A workbook report also includes the selected
form and the word `workbook` in its name. Use the same pack, index and
local settings as the original request. The exit status still records
whether the form is complete, needs work, or could not be verified.

## Change the form

Edit `catalogue.toml` to change the shared questions and routing. Give each
question a unique identifier and choose the answer type that fits its choices.
Use `help` for instructions that belong beside the answer. For a deployment's
choices and display labels, copy the supplied `settings.toml` to the operator
directory. Keep the shared catalogue in the source checkout. Set `settings`
to the path of your local settings file and `pack` to a new directory.

For a rehearsal, set `preview` to your verified preview and use the commands
below from its source checkout. Add the same `--deployment` option to each
command if the answers depend on deployment records. Supply pyshacl as shown
in the deployment build instructions when you add that option.

```sh usage=ds_business_process/intake/render_pack.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/render_pack.py \
  --source "$preview" --index "$preview/preview-index.json" --out "$pack" --preview --settings "$settings"
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/render_pack.py \
  --source "$preview" --index "$preview/preview-index.json" --out "$pack" --preview --settings "$settings" --verify
```

```sh usage=ds_business_process/intake/check_answers.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python ds_business_process/intake/check_answers.py \
  --source "$preview" --index "$preview/preview-index.json" --pack "$pack" --preview --settings "$settings" \
  "$pack/examples/sample-blend-planning.process-map-request.json"
```

The checker requires the settings file used to build the pack. If its bytes
change, rebuild the pack in a new directory before using the changed choices.
Keep the previous settings file and pack with requests already in progress. The pack omits a sample KPI if its example domain or visibility choice is missing from the local settings.
Distribute the customized pack only to its intended deployment users.

To hide a role, add its exact displayed name to `hide` under
`[pick_list.roles]`. The next pack leaves it out of the choices and measure
examples. A saved answer that uses it still resolves, and the checker reports
that the role is hidden. Rebuild and verify the pack before distributing it.
