# Record a process run in a deployment

Use this profile to check an observed process run against the process definition it refers to. The reference package supplies the process definition. The deployment supplies the activity, association, plan and observed times. This profile validates records selected for process-run checking. Use it with the packaged Core graph and that selected deployment graph. Other activities, such as data-build or quality-check runs, use their deployment profiles. [Technical Graph](../../ontology/technical-graph/README.md)

For each run, give one `prov:qualifiedAssociation` with one named `prov:Plan` via `prov:hadPlan`. Use `dcterms:subject` on the plan to identify exactly one active Core SKOS concept of kind process. Keep the plan identifier separate from the Core concept and from the activity. Runs can refer to the same named deployment plan when they followed that same plan. Record the start as an `xsd:dateTime`. Use that datatype for the end if an end is known. Use an IRI for each agent you record.

The subject link says which process the plan is about. A claim of conformance needs its own evidence. The profile leaves a missing agent unassigned. [PROV-O Association](https://www.w3.org/TR/prov-o/#Association) · [PROV-O hadPlan](https://www.w3.org/TR/prov-o/#hadPlan) · [DCMI subject](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/terms/subject/)

## Migrate a direct plan link

When an association points directly to a former Core process, resolve the old process identifier using the [Core migration map](../../migration/core-process-map.csv). Check that the current Core concept has the process kind and is active. Create a distinct deployment plan for the run and put the resolved process IRI on its subject link. Move the association's plan link to the deployment plan. If the concept has no eligible successor, retain the old evidence and resolve the mapping before replay.

The [synthetic example](example-run.ttl) uses the Core definition for Set Up and Maintain Terminal Customer Authorization. The [shapes](run-shapes.ttl) check the activity and its associated plan against the selected Core. Use the exact verified package selection for the deployment release being tested.

Set `bundle` and `index` to the assembled package tree and its verified index. Set `runs` to the selected deployment Turtle file. Run from the source checkout. Add `--preview` for a marked preview index.

```sh usage=ds_business_process/batches/B72-release-package-inputs/check_process_runs.py
uv run --no-project --with rdflib==7.6.0 --with pyshacl==0.40.2 python3 -B \
    ds_business_process/batches/B72-release-package-inputs/check_process_runs.py \
    --release-tree "$bundle" --index "$index" --runs "$runs"
```

The checker reads Core from the index. It checks typed activities and subjects with run timestamps or qualified associations. It also validates records with a plan link in the selected file. It checks the two files together and rejects deployment assertions about Core process identifiers or Core scheme membership, so the deployment cannot supply its own process definition.

The profile ships separately from the reference module shapes. See DSBP-DEC-0187 for its deployment boundary. [Decision register](../../registers/decision-register.md)
