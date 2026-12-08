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

## Trace the earlier vendor guide

The predecessor guide collected vendor descriptions, training material and a regulator's notice for systems considered in a particular company deployment. The [migration ledger](../../migration/process-and-system-reference-files.csv) traces the guide to the capability reference. Keep product names, vendor identities and deployment hypotheses with the implementation evidence.

| Evidence | What it supports |
| --- | --- |
| Vendor product description | Record the published product, edition if given, and the action the publisher says it supports. A measurement product page supports an advertised measurement capability. Verify installation, configuration and use through the deployment's evidence. [Vendor measurement description](https://www.quorumsoftware.com/solutions/flowcal/) |
| Training material or vendor portfolio | Use the material for the functions it actually describes. For a portfolio with no identified product, retain the vendor as a lead until a product can be verified. |
| Inspection notice or deployment record | Record the operator, location, inspected practice and applicable date. A regulator's notice attributes a named scheduling practice to its operator. The notice supports the practice described. A product or supplier attribution needs its own source. [PHMSA notice of amendment, item 7](https://primis.phmsa.dot.gov/enforcement-documents/32024055NOA/32024055NOA_Notice%20of%20Amendment_09262024_%2823-264547%29_text.pdf) |

Use the [System build evidence](../../batches/B30-system-module/README.md) for reference definitions and process-support links. The capability identifies what a system can do. Product identity, installation and actual process support are separate deployment claims.
