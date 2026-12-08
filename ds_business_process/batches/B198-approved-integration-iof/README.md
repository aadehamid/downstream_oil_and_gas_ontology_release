# Integration term trace and Core IOF mappings

The [Integration term map](../../migration/integration-term-dispositions.csv) records nine successors and 24 exclusions. The release check compares it with the published Integration vocabulary and the selected successor graph. The bibliography remains in the [source replay](../B88-source-tier-replay/).

The [Core mapping table](../../ontology/core/mappings.sssom.tsv) records four reviewed associations as package metadata under DSBP-DEC-0330 in the [decision register](../../registers/decision-register.md). Validation checks each local process against packaged Core and each external class against its publisher's graph.

The two evidence files preserve the publisher bytes from IOF release 202603 at commit `a25de29`. The check decompresses the files, verifies their SHA-256 digests and parses the graphs locally. The evidence stays in this batch. [Supply Chain source](https://raw.githubusercontent.com/iofoundry/ontology/a25de29/supplychain/SupplyChain.rdf) · [Maintenance source](https://raw.githubusercontent.com/iofoundry/ontology/a25de29/maintenance/Maintenance.rdf) · [IOF license](IOF-LICENSE.txt)
