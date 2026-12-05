# System module

The System module defines the kinds of system capability that can support downstream processes. Follow the support links from a capability to the Core processes it supports. The links describe typical support where the cited source justifies it. A company supplies its own evidence for deployed systems.

The module uses ISA-95 levels where the source supports a placement. For example, process control is at Level 2 and manufacturing execution is at Level 3. Some capabilities, such as SCADA, have no level assignment in this reference. Product names can appear as examples of a capability. Read each example with its source and stated scope.

## Files and checks

| File | Use |
|---|---|
| [system.ttl](system.ttl) | Read system kinds, capabilities, levels, support links and examples. |
| [system-shapes.ttl](system-shapes.ttl) | Validate these records with Core loaded. |
| [manifest.json](manifest.json) | Find the working dependency and competency queries. |
| [System migration batch](../../batches/B30-system-module/README.md) | Trace how the predecessor inventory maps to reference capabilities. |

[Question 6a](../../regression/queries/q06a-systems-for-process.rq) finds capabilities for a process. [Question 6b](../../regression/queries/q06b-processes-for-system.rq) follows the same relationship from capability to process. [Question 69](../../regression/queries/q69-capability-examples.rq) returns the named examples.
