# system: system capabilities

The System module defines the kinds of system capability that can support downstream processes. Follow the support links from a capability to the Core processes it supports. The links describe typical support where the cited source justifies it. A company supplies its own evidence for deployed systems. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/system`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names one dependency, core. Its manifest lists the competency queries for questions 6 and 69. The [regression cases](../../regression/cases.json) also use the module for other questions.

The module uses ISA-95 levels where the source supports a placement. For example, process control is at Level 2 and manufacturing execution is at Level 3. Some capabilities, such as SCADA, have no level assignment in this reference. Product names can appear as examples of a capability. Read each example with its source and stated scope.


## Files and checks

| File | What |
|---|---|
| [system.ttl](system.ttl) | Read system kinds, capabilities, levels, support links and examples. |
| [system-shapes.ttl](system-shapes.ttl) | Validate these records with Core loaded. |
| [manifest.json](manifest.json) | Find the working dependency and competency queries. |
| [CHANGELOG.md](CHANGELOG.md) | The working change log since the predecessor's system module. It still has its pre-release heading and does not list every later decision. |
| README.md | This page. The HTML builder makes README.html from it. |

The [System migration batch](../../batches/B30-system-module/README.md) traces how the predecessor inventory maps to reference capabilities.

[Question 6a](../../regression/queries/q06a-systems-for-process.rq) asks which system capabilities support each process. [Question 6b](../../regression/queries/q06b-processes-for-system.rq) asks which processes depend on one capability, here terminal loading automation. [Question 69](../../regression/queries/q69-capability-examples.rq) asks which off-the-shelf products are examples of each system capability, and which public page supports each.

## Structural evidence under review

NIST CSF 2.0 outcome ID.AM-02 calls for maintaining “inventories of software, services, and systems managed by the organization.” It documents the inventory purpose. Its list of assets does not specify which codes the project should assign to a deployed system. NIST's application glossary, drawing on SP 800-137, defines an application as “a software program hosted by an information system.” That definition supports the software meaning. DSBP-DEC-0382 clarifies Application at the deployment inventory level. A managed database, dashboard or integration service can qualify if the inventory treats it as a system. A file or report needs its own artifact record. [Application scope and sources](../../batches/B242-system-application-kind/README.md) Use the procurement vocabulary below to test the Office tool meaning. [NIST CSF 2.0, February 2024, Appendix A](https://nvlpubs.nist.gov/nistpubs/CSWP/NIST.CSWP.29.pdf) · [NIST application glossary](https://csrc.nist.gov/glossary/term/application)

The Open Group's ArchiMate 3.2 reference cards define Capability as an “ability that an active structure element, such as an organization, person, or system, possesses.” The Serving relationship means that an element “provides its functionality to another element.” These are comparisons for recording an ability of a system and how functionality can support work. They do not establish a particular process-support link. Such a link still needs a source that names relevant work and capability. The cards give no ontology IRI to map the local relations to. If the System graph cites this PDF, reuse the bibliography record in Core, which DSBP-DEC-0321 moved there from Value Stream. System already depends on Core. [The Open Group, document N221, PDF pages 2 and 5](https://www.opengroup.org/sites/default/files/docs/downloads/n221p.pdf) · [Decision DSBP-DEC-0321](../../registers/decision-register.md)

| Structural term | Boundary to review |
| --- | --- |
| SystemKind and systemKind | Record one choice from the local system kind code list on a system in the deployment layer. The code assignment is separate from OWL class membership. Use NIST CSF 2.0 as evidence for the inventory context and record why the local list is useful. |
| Application and Office tool | Record Application for a deployed software system that supports a specific function. Use Office tool for general-purpose productivity or workplace communications. Apply the rule at the inventory level the company uses for that deployment. |
| systemCapability | Record capabilities a deployed system provides. Compare ArchiMate's ability and serving concepts with the local usage. A capability neither names an installed product nor states which work uses it. |
| capabilityUsedIn | Retain source-backed typical use of a capability in a Core process. The assertion establishes no deployment, recommendation, required use or inherited link to a child process. The published serving concept is a design comparison. Check each use against the evidence of the work. |


#### Office tool definition and procurement vocabulary

Annex I of Commission Regulation (EC) No 213/2008 describes the objects of procurement contracts. It lists Office automation software package (48920000-3), Presentation software package (48316000-6), Spreadsheet software package (48991000-1), E-mail system (48811000-6) and Communication software package (48510000-6). These entries support the general office productivity and communication scope. The list describes products and systems in procurement. The model records which kind a deployed system serves in the company layer. The checked National Archives XML has SHA-256 `15d04540dcf9089e1ef0014a803eef4943edc9e3bfa025a456e22642d0970289`. [Commission Regulation (EC) No 213/2008, Annex I, Main Vocabulary](https://www.legislation.gov.uk/eur/2008/213/annex/I)

DSBP-DEC-0310 applies the definition “General-purpose software used for office productivity or workplace communication, such as email, presentations or spreadsheets.” Retain one local kind per deployed system. A company can classify a general office suite as Office tool and a deployment dedicated to a business workflow as Application where its deployment evidence supports that choice. The procurement entries provide design evidence for the examples. The code remains a local kind for the deployed system. The kind still leaves deployment identity, capabilities, use and approval authority to their own records.


Check that a sample deployment accepts one code and rejects two codes. Query a process and its child with different capability links. Require evidence for the link returned for each process. SystemKind, systemKind, systemCapability and capabilityUsedIn still cite only Goodea's ArchiMate 3.2 reference, a secondary copy of the specification's definitions. SystemCapability also cites the ISA-95 standards page. Keep the owed-source treatment for those terms until their citation scope or local decision clears review. Application (DSBP-DEC-0382) and Office tool (DSBP-DEC-0310) already cite their public sources.


## Trace the earlier vendor guide

The predecessor guide collected vendor descriptions, training material and a regulator's notice for systems considered in a particular company deployment. The [migration ledger](../../migration/process-and-system-reference-files.csv) traces the guide to the capability reference. Keep product names, vendor identities and deployment hypotheses with the implementation evidence.

| Evidence | What it supports |
| --- | --- |
| Vendor product description | Record the published product, edition if given, and the action the publisher says it supports. A measurement product page supports an advertised measurement capability. Verify installation, configuration and use through the deployment's evidence. [Vendor measurement description](https://www.quorumsoftware.com/solutions/flowcal/) |
| Training material or vendor portfolio | Use the material for the functions it actually describes. For a portfolio with no identified product, retain the vendor as a lead until a product can be verified. |
| Inspection notice or deployment record | Record the operator, location, inspected practice and applicable date. A regulator's notice attributes a named scheduling practice to its operator. The notice supports the practice described. A product or supplier attribution needs its own source. [PHMSA notice of amendment, item 7](https://primis.phmsa.dot.gov/enforcement-documents/32024055NOA/32024055NOA_Notice%20of%20Amendment_09262024_%2823-264547%29_text.pdf) |

Use the [System build evidence](../../batches/B30-system-module/README.md) for reference definitions and process-support links. The capability identifies what a system can do. Product identity, installation and actual process support are separate deployment claims.

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest. The [change log](CHANGELOG.md) in this folder is the working draft. It does not list every decision applied before the release. The manifest lists the decision IDs.
