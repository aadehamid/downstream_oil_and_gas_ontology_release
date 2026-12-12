# Review and adoption of definition sources

Evidence tiers tell a reviewer which sources to examine first. A definition source becomes authoritative for a term when a recorded decision selects that citation and gives the reason. An official wording publication tells readers where to find the wording the project provides. A derived copy records where else that wording appears. These are four separate records or relationships. [Decision register](../../registers/decision-register.md)

## Review the source

Open the cited publication and check the passage, edition or issue date, and scope. Log the bibliography before using it in a definition. A regulation or market methodology supports the part of the definition that it actually addresses. Compare relevant peer evidence when a claim describes industry-wide practice. Use an explicit tier when the evidence policy assigns one. Leave the tier absent when the sources have not received a tier assignment. [Release checks and source records](../../validation/README.md)

The downstream evidence policy gives standards and sector bodies the first review tier and treats company disclosures as peer evidence (DSBP-DEC-0002). The four tiers below are the current Integration scheme. They replace the company-specific order of the predecessor.

| Rank | Evidence tier |
|---|---|
| 1 | Standards and sector bodies |
| 2 | Public company disclosures |
| 3 | Sector-specific sources |
| 4 | Generic reference frameworks |

Assignments in the graph use `dsbp:evidenceTier`. The Integration shapes check that an assigned tier is part of the declared scheme, has an integer rank, and applies to a named bibliographic resource. This check covers recorded assignments. The Integration package carries explicit assignments for selected sources, including DCAT 3. Use the citation reports for the wider source inventory. A source without an assignment has no recorded rank.

## Record the choice and the publication

For a term with one or more `dcterms:source` links, use `dsbp:sourceDecision` only when the review has chosen a definition source. Give the decision one `dsbp:adoptedSource` pointing to a citation of the term. Record the reason in English with `dcterms:description`. The source can be lower in the review order when it fits the term's scope better. Several citations can support different parts of the same definition.

Use `dsbp:officialWordingPublication` to link the term to its designated catalog resource. Use `prov:wasDerivedFrom` to trace a copy back to that resource. A copy has its own resource identifier and landing page. Multiple copies can share a copy landing page. The official landing page is distinct from every copy landing page, and copy derivation is acyclic.

Dublin Core describes citations, DCAT describes catalog resources, PROV-O describes derivation, and DQV describes quality metadata. The order of review and the decision to adopt a citation are local policy. [DCMI Metadata Terms](https://www.dublincore.org/specifications/dublin-core/dcmi-terms/) · [DCAT 3](https://www.w3.org/TR/vocab-dcat-3/) · [PROV-O](https://www.w3.org/TR/prov-o/) · [DQV](https://www.w3.org/TR/vocab-dqv/)

## Verify what an answer can claim

Use Q44 to list citations. Use Q44b to list cited sources and their recorded review priority. The saved replay includes the selected packages and a synthetic fixture. An empty tier means the loaded graphs have no tier triple for a source. An empty rank with a visible tier means the loaded graphs lack a rank for that tier. The source register records its own source classifications. Use Q44a for a conformant adopted-source decision and its reason. Use Q44c to inspect terms with multiple citations and whether a decision exists. Use Q40 to find the official wording and its copies. The source fixture has a higher-priority source and a separate adopted source. Replay it with the Integration shapes and the selected reference modules. [Integration checks](../../batches/B63-integration/README.md) · [Competency regression](../../regression/README.md)
