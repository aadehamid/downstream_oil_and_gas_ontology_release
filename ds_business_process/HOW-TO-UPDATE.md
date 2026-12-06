# Change the downstream ontology

Use a clean checkout and a checked file preview. Keep the starting commit and preview index available for comparison. Keep local source extracts, filled forms, credentials and store settings outside the checkout. [Operator handout](HANDOUT.md)

## Route the request

| Change | Start with |
| --- | --- |
| Add a KPI | Use KPI intake. Identify the process the measure evaluates, the calculation and population where applicable, and its source. List processes that use the result separately. |
| Change a measure | Use Term change for its name, definition, aliases or processes it informs. Send changes to the measured process, formula or population to the KPI maintainer for review. |
| Add a business area, process, step or role | Select that kind on Process map request. For a responsibility assignment, give the process, role and RACI level. Keep company assignments with the deployment. |
| Request a deployed system or table | Use Reference item with a deployment pack built from the deployment records. For a replica, enter the new table name and select its source system and source document. A derived table or view goes to a specialist. With the 1.0 reference preview, send a replica request and its source-system and source-table details to the deployment maintainer. |
| Activate a domain for a deployment | Use Domain activation. The deployment maintainer applies accepted choices to the deployment's settings and rebuilds its pack. |
| Add a vocabulary, reference table or new modeling | Use New module. Select vocabulary, reference table, or new modeling for a class, property or rule. Check whether an existing module owns the shared meaning first. |

The intake checker validates the request and its signatures. Save the checked answers with the proposal. Review requests for a shared system capability or logical concept with the reference maintainer. Deployment details go to the deployment maintainer. The assembled pack includes KPI examples in JSON and Excel. Its process, domain and new-module examples use JSON. [Forms, answer checker and examples](intake/README.md)

## Classify the change before editing

| Change class | Examples |
| --- | --- |
| Patch | Correct a typo, clarify wording while preserving meaning, or add an example or scope note. |
| Minor | Add a concept, alias, reference or constraint the existing content already meets. |
| Major | Change what an existing term means or deprecate it. A module's first release also requires the ontology owner's approval. |

Compare the proposed meaning with the answers and integrations that depend on the current term. Keep existing identifiers stable. If a term is deprecated, keep its statements, mark it deprecated, identify its successor and record the reason. Identify the decision and approval required for the change. The 1.0 build applies the version and deprecation policy in DSBP-DEC-0036. [Decision register](registers/decision-register.md)

## Change the owning graph

1. Find which module owns the term and inspect the module dependencies. Check references to the term in the owning graph, its dependent modules and saved competency cases. Use the consistency graph for decisions, competency questions and files affected by the edit. [Module guide](ontology/MODULES.md) · [Consistency graph](validation/README.md)
2. Record the proposed meaning, its public evidence and the decision that authorizes the change. For a new class or property, write a definition that names the broader kind and the difference that sets it apart. For a controlled list, record how terms are collected, reviewed and mapped. [Decision register](registers/decision-register.md) · [Controlled vocabulary guide](best-practices/controlled-vocabulary.md)
3. Write the expected competency answer or shape result before editing. Include a case that would fail if the change were wrong. Update the graph and its shapes, references and migration trace where affected. [Competency regression guide](regression/README.md) · [Shape checks](validation/SHACL.md)
4. Regenerate the batch outputs that produce the edited graph. Update each changed non-Core module's working manifest, including the ontology and shape hashes. Then run the package dependency report to identify the affected modules. [Package dependency report](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change)
5. Commit the changes and assemble the next preview. Compare its graphs and competency answers with the starting preview. Run the module checks, the rights check with the preview index and the saved questions. Review any unexpected changes and run the repository checks before submitting the pull request. [Assembly and replay](batches/B72-release-package-inputs/README.md) · [Rights check](batches/B75-release-rights/README.md) · [Release checks](validation/README.md)

## Keep deployment changes with the deployment

When a deployed table, column or view changes, resolve the impact in that deployment's logical or technical mapping. Propose a reference ontology change only if the shared meaning or reference contract also changes. Keep the original extract and the mapping evidence with the deployment so the correction can be reproduced. [Logical Model](ontology/logical-model/README.md) · [Technical Graph](ontology/technical-graph/README.md)

To prepare a new environment, keep its settings and data in that environment's operator directory. Use the verified preview packages for a rehearsal. Build the form pack from the same verified reference index and the deployment records. Use the same deployment Turtle file to check filled requests. The working preview has instructions for file-only projection and local Neo4j and Fuseki rehearsals. Target-environment loads require the approved operating instructions. [Build a deployment pack](intake/README.md#build-a-pack-for-a-deployment) · [Projection and Fuseki procedures](projection/README.md)

## Refresh the preview

Build and verify the viewers and intake pack against the new preview index. Keep the earlier index with forms already in progress. The issued release build and target-environment runbook are pending. The release owner runs the first Databricks load after release approval. [Viewer build and verification](batches/B69-offline-viewer/README.md) · [Intake build and verification](intake/README.md)
