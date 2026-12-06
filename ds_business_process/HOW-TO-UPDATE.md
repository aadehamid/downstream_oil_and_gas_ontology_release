# Change the downstream ontology

Use a clean checkout at the approved source commit. Keep that copy and its package index available so you can compare the change with the version people use. Keep local source extracts, filled forms, credentials and store settings outside the checkout. [Operator handout](HANDOUT.md)

## Route the request

| Change | Start with |
| --- | --- |
| Add a KPI or change a measure | Use the KPI intake or term-change form. Identify the measure, the process it evaluates, the calculation and population where applicable, and the source. List a process that uses the result separately. |
| Add a process, step or responsibility | Use the process map request. Give the proposed parent, scope and evidence. For a responsibility, identify the process and role. |
| Add a system or a table | Use the reference-item form. A deployment records its own product, workspace and table identifiers. Propose a reference capability or logical concept only when the request needs shared meaning. |
| Activate a domain for a deployment | Use the domain activation form. Record the deployment's choices. |
| Add a vocabulary or reference table | Use the new-module form. Check whether an existing module owns the meaning before proposing a new one. |

The intake checker validates the request and its signatures. Save the checked answers with the proposal. The maintainer reviews the evidence and applies accepted changes in the owning module. For example answers in both browser and workbook formats, use the examples in the assembled intake pack. [Forms, answer checker and examples](intake/README.md)

## Classify the change before editing

| Change class | Examples |
| --- | --- |
| Patch | Correct a typo, clarify wording while preserving meaning, or add an example or scope note. |
| Minor | Add a concept, alias, reference or constraint the existing content already meets. |
| Major | Change what an existing term means or deprecate it. A module's first release also requires the ontology owner's approval. |

Compare the proposed meaning with the answers and integrations that depend on the current term. Keep existing identifiers stable. If a term is deprecated, keep its statements, mark it deprecated, identify its successor and record the reason. Use the release rules to identify who approves the change and which comparisons to run. [Ontology release rules](../skills/ontology/references/release.md)

## Change the owning graph

1. Find which module owns the term and inspect the module dependencies. Before changing what an identifier names, inspect its links in the project consistency graph. [Module guide](ontology/MODULES.md) · [Consistency graph](validation/README.md)
2. Record the proposed meaning, its public evidence and the decision that authorizes the change. For a new class or property, write a definition that names the broader kind and the difference that sets it apart. For a controlled list, record how terms are collected, reviewed and mapped. [Decision register](registers/decision-register.md) · [Controlled vocabulary guide](best-practices/controlled-vocabulary.md)
3. Write the expected competency answer or shape result before editing. Include a case that would fail if the change were wrong. Update the graph and its shapes, references and migration trace where affected. [Competency regression guide](regression/README.md) · [Shape checks](validation/SHACL.md)
4. Run the package dependency report for the changed module. Compare the affected module graphs and their released dependencies with the approved selection. Review any changes in answers that the request did not predict. [Package dependency report](batches/B72-release-package-inputs/README.md#check-the-impact-of-a-module-change)
5. Assemble from the changed commit. Run the module checks and the saved questions against the assembled packages. Run the repository checks required for the pull request. Keep the results with the reviewed commit. [Assembly and replay](batches/B72-release-package-inputs/README.md) · [Release checks](validation/README.md)

## Keep deployment changes with the deployment

When a deployed table, column or view changes, resolve the impact in that deployment's logical or technical mapping. Propose a reference ontology change only if the shared meaning or reference contract also changes. Keep the original extract and the mapping evidence with the deployment so the correction can be reproduced. [Logical Model](ontology/logical-model/README.md) · [Technical Graph](ontology/technical-graph/README.md)

To prepare a new environment, keep its settings and data in that environment's operator directory. Use verified packages from the approved source commit. The working preview includes file-only projection and a local Fuseki rehearsal. Target-environment loads require the approved operating instructions. [Projection and Fuseki procedures](projection/README.md)

## Refresh after approval

Build the viewers and intake pack against the approved package index. Verify them before distribution and keep the earlier index with forms already in progress. The final release and first Databricks load require the release owner's approval. [Viewer build and verification](batches/B69-offline-viewer/README.md) · [Intake build and verification](intake/README.md)
