# Core structure competency questions

The four queries carry forward the Core structure checks from 1.2. They use the neutral Core scheme and process IDs. The expected answers come from an independent traversal of the hierarchy.

- Question 1 lists each active parent and child. Its path query follows two selected processes to their roots and includes the root-only case.
- Question 2 identifies processes with missing or invalid parent links, including disconnected cycles. It also lists planned child notes on processes that have no active child.

This replay expects two declared roots. The saved parent-child answer lists the current direct links. The orphan query expects `none`. The planned-children query expects 12 rows. The file rehearsal translates the Core scheme IRI to its neutral form before matching the answers. Run the queries against the exact final package and reconcile any answer changes with the approved hierarchy.

The [Core identity and taxonomy report](../../migration/core-structure-report.md) gives the current counts of process identities, roots, hierarchy links and labels. Regenerate it with `core_structure_report.py` when Core changes. The predecessor replay verifies the 707 curated identities and traces all 683 nodes in the earlier SKOS taxonomy to the migration map. The Step 2 file also records prior names, parent and level details, and notes from the original build. The [identity trace](trace_predecessor_identity.py) verifies the frozen fields and joins each original record to its current disposition. The checker joins fields, nested notes and historical parents in memory. It prints the verified count and the protected source SHA-256. The protected predecessor remains the source of the original records. The neutral Core and its process migration map carry the current identities. The report verifies the earlier and curated identity snapshots against the frozen normalization report and the current migration map. It also compares the two archived Step 3 Turtle files and recomputes the original taxonomy and workbook overlay counts. The protected Git commit holds the original authoring notes and identifiers.

Run the identity trace from a Git checkout that contains the pinned predecessor. Perplexity Context opened the canonical W3C and Library of Congress references in request `a7e7ccbd-07ea-4735-a251-64bfa6ffa2da`. The trace identifies the source and records a digest so its original bytes can be checked. [W3C PROV-O](https://www.w3.org/TR/prov-o/) · [PREMIS Data Dictionary 3.0, object fixity](https://www.loc.gov/standards/premis/v3/premis-3-0-final.pdf)

```sh usage=ds_business_process/batches/B78-core-structure-regression/trace_predecessor_identity.py
python3 ds_business_process/batches/B78-core-structure-regression/trace_predecessor_identity.py
```

## Historical builders and file dispositions

The [Core structure file ledger](../../migration/core-structure-regression-files.csv) proposes eight supersessions under DSBP-DEC-0276. The [archive receipts](../../migration/core-structure-report.md#archived-inputs) give each path, byte count and digest at the pinned commit. Keep both Step 3 Turtle paths. The legacy facts helper reads the historical build output. The historical scoped-sequence builder reads the copy under Step 4. The files have identical bytes. The current Core comparison reads both files from Git. Current Core packaging stages the neutral graph and its shapes. [Core staging](../B70-core-release-shapes/README.md) · [W3C SKOS](https://www.w3.org/TR/skos-reference/)

The original Step 2 program minted slugs from local process IDs and labels. A replay with the earlier process map produces the same 683 IRIs as the earlier snapshot. A replay with the later process map produces the same 707 IRIs as the curated snapshot. Parsed comparisons found different names on 95 and 120 rows, respectively. Both replays omit the archived curation fields for prior names, name-change notes, historical alias markers, R1 changes and placements. Preserve both snapshots and the report with its dated amendments. The current Core process map records each legacy identity's disposition, and the export uses neutral IDs from Core. [Core process map](../../migration/core-process-map.csv) · [Process map export](../../process-authority/build_process_map.py)

The Step 3 program builds the older SKOS scheme from the earlier Step 2 snapshot and the selected descriptions and definition sources. The replay reproduced the 14,496-triple Turtle file and taxonomy report byte for byte. Extract `business_architecture` from the pinned commit into a scratch directory. Run the command there with `replay_output` set to an empty scratch output directory.

```sh usage=business_architecture/ontology/build/step3-skos-taxonomy.py
uv run --no-project --with rdflib==7.6.0 --with openpyxl==3.1.5 python \
  business_architecture/ontology/build/step3-skos-taxonomy.py \
  --identity-map business_architecture/ontology/step4/baseline/step2-identity-map.json \
  --src business_architecture/ontology/release/frozen/b75fd991e243-downstream_process_map.json \
  --adoptions business_architecture/ontology/build/output/step3b-adoptions.json \
  --workbook business_architecture/ontology/build/output/step3c-definition-authoring-workbook.xlsx \
  --out-dir "$replay_output"
```

Perplexity reviewed the proposed file treatment using PROV-O and SKOS. It distinguished the builders' operational replacements from the snapshots and reports that still serve as historical evidence. The proposed rows exclude the eight paths from the shipped reference bundle. The original files remain available for the archive checks and legacy consumers. The owner approved the exact exclusion list in DSBP-DEC-0365.

## Process authority integrity tests

The [predecessor replay](test_predecessor_process_authority.py) runs the ten original process-authority integrity tests against files from the protected Git commit. It traces every process node and every value-stream gap target through the Core migration map. It uses exact Core notations for numbered JSON nodes and unique frozen labels for the structural nodes without a JSON ID.

The current [process map test](test_process_map_export.py) checks identity, direct hierarchy, office lane codes and the saved parent-child answer. The [Value Stream export tests](../B34-value-stream-module/test_authority_exports.py) check the current schema, process and capability references, flow endpoints and product references. The [Data Product tests](../B60-data-product/test_b60_data_product.py) cover the reference profile. The predecessor replay still validates the company portfolio and its original schema.

The Core report and process-map export share the active hierarchy check. The report also checks deprecated and unmapped process identities, and verifies the archived Step 3 language tags, APQC references and definition sources before reporting counts.

The [file ledger](../../migration/process-authority-test-files.csv) links the predecessor process map to the current Core and Lane export. The replay inventories the field names in the frozen process map and checks the cohort-specific traces below. The export supplies active names and levels from Core, follows its asserted parent links and takes approved office lane codes from Lane. The predecessor keeps the original process identifiers and field values.

The replay checks all 207 archived descriptions. The 153 descriptions of moved planning steps stay in the predecessor under DSBP-DEC-0069. One emptied grouping was excluded under DSBP-DEC-0017. The other 53 descriptions point through the process map to their current Core definitions. Ten match the original text. The other 43 use the current wording, while the predecessor keeps the original text. The seven office lane codes match the approved export. The predecessor's one retired node remains excluded under DSBP-DEC-0043. The current export validates names, levels and direct parents against current Core. The replay checks the decision and both parent identities for each of the 12 changed direct links. The historical basis for changed names, levels and definitions still needs a separate trace.

### System assignments in the predecessor process map

The [system field ledger](../../migration/process-authority-system-fields.csv) traces 165 `systems` lists and 20 `salesforce` lists in `business_architecture/business_process/downstream_process_map.json` at protected commit `ddf6b68b614c8ae5cdaeb935fe435562bf2678d0`. The first field includes systems, working documents and manual or unresolved entries. The second field holds candidate implementation options from more than one vendor. The ledger names the JSON pointer, archived process and current Core process when available. The original values stay in the protected file.

DSBP-DEC-0105 governs the System module's treatment of `systems`. A public source supports the definition of each reference capability. A public source tying the work to the capability supports adding a process link. DSBP-DEC-0034 supplies the general rule for the `salesforce` entries. The reference uses off-the-shelf products as labelled examples of generic capabilities.

The KYC row traces an archived product assignment and a related reference capability. The independently justified reference link connects sanctions screening to KYC. The capability cites OFAC's published guidance. The System graph uses the vendor page as the labelled product example. [System migration decision](../B30-system-module/README.md)

### Responsibility assignments

The 153 predecessor nodes with RACI lists are the 153 planning steps moved to the company layer under DSBP-DEC-0069. The replay joins each archived JSON node to [the planning decision's map row](../B8-planning-cycle/map-rows.csv) through its frozen process identity. It checks all four assignment lists on each node and counts 913 list entries across the archived JSON. This counts entries in the process map. The Organization module's predecessor RDF has a separate assignment inventory.

DSBP-DEC-0106 retains the generic assignment pattern in the reference Organization module. The archived lists remain available as company context. Add a reference assignment when public evidence establishes a generic role's responsibility for a reference process. [Organization migration decision](../B31-organization-module/README.md)

### Regional operating notes and job-aid flags

The predecessor map carries 20 regional operating notes and 40 job-aid flags. They belong to the company planning steps moved under DSBP-DEC-0069. The regional notes describe local system handoffs, meetings, team assignments, inventory constraints and forms. The job-aid fields are requests for company procedures, including two entries recorded as text. The frozen process map preserves the wording. The replay verifies each field's parent process against the planning decision's map.

Carry broader practices, such as inventory constraints, into the reference process where the evidence supports them. The local flag alone neither describes the procedure nor establishes that other operators perform it.

### Finance and renewable scope flags

The [classification ledger](../../migration/process-authority-classifications.csv) traces the four finance flags and 14 renewable scope flags. Core places the four finance processes under Operational Accounting in Finance. The ledger records that parent as the evidence for each finance flag. The placement follows DSBP-DEC-0079 and DSBP-DEC-0115.

The predecessor renewable flags cover renewable fuels, environmental instruments, power and emissions. The ledger identifies the current process and points to the relevant wording in its definition or scope note. A broader scope includes other work, such as transmission service or cogeneration. The former power settlement node shares the physical-commodity settlement process under DSBP-DEC-0114. DSBP-DEC-0129 establishes a separate Renewable Fuels area and puts renewable feedstock traceability there. The published reference expresses these contexts through the current hierarchy and scope.

### Material and operating variants

The [variant ledger](../../migration/process-authority-variants.csv) traces the 47 lists from the predecessor map. It names the relevant material, commodity or agreement scope in each current Core process. Six records resolve to merged processes under DSBP-DEC-0114 and DSBP-DEC-0117. Inventory policy distinguishes crude and feedstocks, intermediates and blendstocks, and finished products. The settlement scope distinguishes bilateral power outside ISO markets from the separate ISO and power pool process.

The two legacy marine labels for Demurrage Management remain transport and contract context for the delay-claim process. The governing terms determine the clock, evidence and charges. Published tanker and barge materials describe particular forms and services, so the company labels alone do not establish distinct reference processes. [BIMCO tanker charter form](https://www.bimco.org/contractual-affairs/bimco-contracts/contracts/asbatankvoy-2025/) · [Ingram towing terms](https://ingrambarge.com/wp-content/uploads/sites/2/2026/03/standardtowingterms.pdf)

### Suppliers, inputs, outputs and customers

The archived SIOC records sit on the 153 company planning steps moved under DSBP-DEC-0069. The replay traces each record through its process ID and the planning decision's map, and counts 264 supplier, 362 input, 219 output and 367 customer entries. The records describe handoffs in that implementation. They include model-specific files and steps, meeting actions, planning data and organizational assignments. The frozen JSON preserves the full field contents.

DSBP-DEC-0007 calls for evidence before promoting a planned input or output into a reference information object. Assess the meaning of the item and its relationship to a reference process together. The shipment nomination, operator schedule and conditional allocation in B87 illustrate that evidence path. The original SIOC lists remain a source of leads for the broader review. [B87 flow decisions and evidence](../B87-nomination-information-flow/README.md)

### Earlier classification questions

The predecessor's `openDecisions` list under Commercial & Marketing asks where to place Renewables, Supply & Trading and Marketing, and whether material differences warrant process variants. The migration trace points to DSBP-DEC-0020 and DSBP-DEC-0028 for the Commercial and Trading names, DSBP-DEC-0129 for the Renewable Fuels area, and DSBP-DEC-0114 and DSBP-DEC-0117 for the applied commodity and material rules. The [variant ledger](../../migration/process-authority-variants.csv) traces the resulting scopes. [Decision register](../../registers/decision-register.md)

The frozen builder replay runs the six original source and package tests from the protected Git commit. It also verifies that the replay fails when one of the four committed process-map inputs is absent. Current consumers verify exact package and dependency pins with the release index. [Frozen builder replay](test_predecessor_process_authority.py) · [Indexed package tests](../B72-release-package-inputs/test_b72_release_package_inputs.py)
