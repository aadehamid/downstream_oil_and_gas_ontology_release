# Batch B42: logistics operations additions, with trims T12, T13 and T27 (DSBP-DEC-0117)

Decided (delegated under DSBP-DEC-0040), after the independent review (`reviews/B42/` in the project files: round 1, round 2 and a quick check).

## What the owner approved

* The card of 2026-12-02 02:19 UTC in the project thread, "Add the 29 ready ones now", to the question "Add the missing
  processes across trading, finance, HR, IT, logistics and retail?". This batch builds the balance sweep's ready rows
  21 to 27 (`wave1/balance/COMBINED.md`, section 2), the logistics operations area, batch C7.
* The card of 02:20 UTC, "Merges and lifts; moves one by one". This batch carries trims T12 and T13, both merges or
  renames inside one area. It builds no move of its own.
* Card HC-8 of 02:21 UTC, "Move it under truck transport": the one move this batch makes (trim T27 of the sweep), Manage Fleet (Own/Third Party)
  under the new Truck Transportation Services, keeping every specific term of the process.
* The owner's fidelity rule of 02:21 UTC: each merge carries every removed process's downstream-specific content into
  the process that stays, shown in the fidelity table below and checked by the batch test.

The stand-in's decision pack 7 settles two questions this batch applies: Q-OM-1, Terminal Services keeps marine dock
transfers, including those at a refinery's own docks, and Q-OM-2, Storage Services is widened to operating and
maintaining the tanks.

## What it changes

The batch adds 7 processes, with IDs from the range the integrator reserved for it, DSBP-P-000795 to DSBP-P-000809, in
the file's order (DSBP-P-000795 to DSBP-P-000801 are used):

| ID | Label | Parent | Level |
|---|---|---|---|
| DSBP-P-000795 | Rail Transportation Services | DSBP-P-000682 Midstream & Logistics | 2 |
| DSBP-P-000796 | Manage Railcar Fleet | DSBP-P-000795 Rail Transportation Services | 3 |
| DSBP-P-000797 | Load and Unload Rail Tank Cars | DSBP-P-000795 Rail Transportation Services | 3 |
| DSBP-P-000798 | Truck Transportation Services | DSBP-P-000682 Midstream & Logistics | 2 |
| DSBP-P-000799 | Transfer Cargo at Marine Docks | DSBP-P-000694 Terminal Services | 3 |
| DSBP-P-000800 | Operate and Maintain Storage Tanks | DSBP-P-000700 Storage Services | 3 |
| DSBP-P-000801 | Load Products at the Loading Rack | DSBP-P-000395 Terminal Operations Management | 4 |

It also:

* moves Manage Fleet (Own/Third Party), DSBP-P-000397, from Terminal Operations Management to Truck Transportation
  Services (level 4 to 3), its texts unchanged; its map row turns `modified` and names the move (card HC-8);
* merges 2 inventory-policy processes into the third (trim T12): Develop Intermediates Inventory Policy, DSBP-P-000115,
  and Develop Finished Product Inventory Policy, DSBP-P-000116, merge into DSBP-P-000110, renamed from Develop
  Crude/Feedstock Inventory Policy to Develop Inventory Policy. Material class becomes a dimension of the survivor with
  three values: crude oil and feedstock; intermediates and blendstocks; finished products. The merged processes' map
  rows turn `excluded`, each with a note naming DSBP-P-000110, and their labels stay as alternative labels;
* renames Manage Inventory Re-brands, DSBP-P-000121, to Re-designate Inventory (trim T13), since the rule that
  governs the documents, 40 CFR 1090.1110(a)(2) with 1090.1010, calls the product's stated kind its designation;
  converting unbranded stock to branded stock, which the industry calls a re-brand, stays in its scope note as a
  commercial re-designation, and "Inventory Re-brand" is an alternative label. T13 was listed as
  a merge or rename; this batch reads it as a rename, a delegated label change on that evidence, for the stand-in to
  confirm;
* applies 60 rows of `edits.csv` on 11 processes: the survivor's merged texts, the re-designation wording in its
  neighbours' notes, the fleet passages Terminal Operations Management and its neighbours no longer hold, and Q-OM-1's
  and Q-OM-2's sentences.

The batch adds 14 new source records (13 eCFR sections and API's booklet "Mechanical Integrity: Fixed Equipment
Standards & Recommended Practices", which describes API Standard 653), all tier 1, each with its version and access
date. The 41 quotations in `evidence.csv`, from 7 refiners' annual reports and the regulators' and API's pages, were
each matched word for word on the page that was opened; the refiners' words come from their own 10-K filings on
sec.gov (the owner's card HC-7). No ISO text is quoted. Each new process meets the evidence rule: every one has a
tier-1 rule or standard, and each is also named by 3 or more refiners: 6 for rail transport, 3 for the railcar fleet,
4 for rail tank car loading, truck transport, dock transfers and storage tanks, and 5 for the loading rack.

The core goes from 590 processes to 595. Checks V2 to V4 and V6 to V8 pass, V5 stays at 3, and `check_taxonomy.py`
fails only where B28's `taxonomy-known.csv` says.

## How it is built

`build_candidate.py` applies the batch's CSV files to the previous core batch's build, named once in `PREVIOUS`, so
the integrator re-chains it in merge order by changing that line. Its test takes the byte comparison of the release
files over from B39's (DSBP-DEC-0050). A merge is refused when the process merged away has children or is the object
of any statement, an edit whose passage is not there or whose label is wrong is refused, and a new process beyond the
reserved range is refused.

## Fidelity table

Each row is a distinctive item of a process this batch removes, renames or moves content out of, and the words that
carry it in the process that has it now. The batch test checks that each row's words are in that field, and that each
merged process's map row points to its survivor.

| Removed or moved process | Distinctive item | Where it now lives (field: words) |
|---|---|---|
| DSBP-P-000115 Develop Intermediates Inventory Policy | material class: intermediates and blendstocks | DSBP-P-000110 skos:scopeNote: "intermediates and blendstocks" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | unfinished streams between processing stages and blending | DSBP-P-000110 skos:scopeNote: "unfinished streams held between refinery processing stages and blending" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | working-level ranges | DSBP-P-000110 skos:scopeNote: "working-level ranges" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | trigger: unit outages and campaign changes | DSBP-P-000110 skos:scopeNote: "buffer unit outages and campaign changes" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | segregation that protects intermediate quality | DSBP-P-000110 skos:scopeNote: "segregation rules that protect intermediate quality" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | review cadence tied to unit campaigns and turnarounds | DSBP-P-000110 skos:scopeNote: "review cadence tied to unit campaigns and turnarounds" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | boundary: production decisions that generate intermediates | DSBP-P-000110 skos:scopeNote: "the production decisions that generate intermediates, owned by Refinery Planning and Optimization" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | boundary: intermediate tank and transfer operation | DSBP-P-000110 skos:scopeNote: "physical tank, transfer, storage and terminal operation" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | purpose: decouple conversion and blending | DSBP-P-000110 skos:definition: "conversion and blending operations are decoupled" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | label | DSBP-P-000110 skos:altLabel: "Develop Intermediates Inventory Policy" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | alternative label | DSBP-P-000110 skos:altLabel: "Intermediates & Blendstock Inventory Policy" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | input: blending requirements | DSBP-P-000110 dsbp:keyInputFlow: "blending requirements" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | input: intermediate tankage constraints | DSBP-P-000110 dsbp:keyInputFlow: "intermediate tankage constraints" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | input: quality-segregation requirements | DSBP-P-000110 dsbp:keyInputFlow: "quality-segregation requirements" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | input: unit campaign and turnaround plans | DSBP-P-000110 dsbp:keyInputFlow: "unit campaign and turnaround plans" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | output: approved intermediates policy | DSBP-P-000110 dsbp:primaryOutputFlow: "intermediates and blendstocks" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | source: EI HM 31 | DSBP-P-000110 dcterms:source: "hm-31" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | APQC crosswalk 10346 | DSBP-P-000110 dcterms:references: "element/10346" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | material class: finished products | DSBP-P-000110 skos:scopeNote: "finished products" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | refinery rack, terminal and depot level | DSBP-P-000110 skos:scopeNote: "refinery rack, terminal and depot level" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | service-level-driven safety stocks | DSBP-P-000110 skos:scopeNote: "service-level-driven safety stocks" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | seasonal and regulatory grade-transition stock rules | DSBP-P-000110 skos:scopeNote: "seasonal and regulatory grade-transition stock rules" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | branded versus unbranded segregation | DSBP-P-000110 skos:scopeNote: "segregation of branded versus unbranded stock" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | boundary: Plan Finished Goods Inventory plans within the policy | DSBP-P-000110 skos:scopeNote: "Plan Finished Goods Inventory plans within" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | boundary: Manage Inventory Replenishment operates within the policy | DSBP-P-000110 skos:scopeNote: "within which Manage Inventory Replenishment operates" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | boundary: sales and offer decisions | DSBP-P-000110 skos:scopeNote: "sales and offer decisions" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | network-wide scope, customer supply reliability | DSBP-P-000110 skos:definition: "customer supply reliability" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | brand segregation | DSBP-P-000110 skos:definition: "brand segregation" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | label | DSBP-P-000110 skos:altLabel: "Develop Finished Product Inventory Policy" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | alternative label | DSBP-P-000110 skos:altLabel: "Finished Goods Inventory Policy" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | alternative label | DSBP-P-000110 skos:altLabel: "Product Inventory Policy" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | input: demand forecast and service-level requirements | DSBP-P-000110 dsbp:keyInputFlow: "demand forecast and service-level requirements" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | input: seasonal and regulatory grade calendars | DSBP-P-000110 dsbp:keyInputFlow: "seasonal and regulatory grade calendars" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | input: terminal tankage constraints | DSBP-P-000110 dsbp:keyInputFlow: "terminal tankage constraints" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | output: approved finished-product policy | DSBP-P-000110 dsbp:primaryOutputFlow: "finished products" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | source: EI HM 32 | DSBP-P-000110 dcterms:source: "hm-32" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | APQC crosswalk 16801 | DSBP-P-000110 dcterms:references: "element/16801" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | material class: crude oil and feedstock | DSBP-P-000110 skos:scopeNote: "crude oil and feedstock" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | refinery and terminal storage | DSBP-P-000110 skos:scopeNote: "refinery and terminal storage" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | strategic stock | DSBP-P-000110 skos:scopeNote: "strategic stock" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | quality segregation by grade | DSBP-P-000110 skos:scopeNote: "quality-segregation requirements by grade" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | boundary: Manage Feedstock Inventory owns day-to-day positions | DSBP-P-000110 skos:scopeNote: "owned by Manage Feedstock Inventory in Supply & Trading" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | boundary: crude purchasing | DSBP-P-000110 skos:scopeNote: "crude purchasing" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | purpose: feedstock supply to refineries | DSBP-P-000110 skos:definition: "feedstock supply to refineries" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | old label | DSBP-P-000110 skos:altLabel: "Develop Crude/Feedstock Inventory Policy" |
| DSBP-P-000110 Develop Crude/Feedstock Inventory Policy | alternative label | DSBP-P-000110 skos:altLabel: "Crude & Feedstock Inventory Policy" |
| DSBP-P-000121 Manage Inventory Re-brands | old label | DSBP-P-000121 dsbp:priorPreferredLabel: "Manage Inventory Re-brands" |
| DSBP-P-000121 Manage Inventory Re-brands | converting unbranded stock to branded through additive treatment | DSBP-P-000121 skos:definition: "converting unbranded stock to branded through additive treatment" |
| DSBP-P-000121 Manage Inventory Re-brands | branded and unbranded as a kind of re-designation | DSBP-P-000121 skos:scopeNote: "Converting unbranded stock to branded stock, which the industry calls a re-brand, is a commercial re-designation" |
| DSBP-P-000121 Manage Inventory Re-brands | regulation: designation under 40 CFR 1090.1010 | DSBP-P-000121 skos:scopeNote: "40 CFR 1090.1010" |
| DSBP-P-000121 Manage Inventory Re-brands | physical work by the operating asset | DSBP-P-000121 skos:scopeNote: "additive injection, blending, laboratory testing" |
| DSBP-P-000395 Terminal Operations Management | fleet management (CM-1-2-7-2-2) | DSBP-P-000395 skos:scopeNote: "Fleet management (Manage Fleet (Own/Third Party)) belongs to Truck Transportation Services" |
| DSBP-P-000395 Terminal Operations Management | own and contracted fleet capability and compliance | DSBP-P-000397 skos:scopeNote: "Plan fleet capacity across own and contracted resources" |
| DSBP-P-000395 Terminal Operations Management | fleet and asset condition data | DSBP-P-000397 dsbp:keyInputFlow: "vehicle condition and compliance data" |
| DSBP-P-000395 Terminal Operations Management | road-delivery fleet | DSBP-P-000397 skos:definition: "road-delivery fleet" |
| DSBP-P-000395 Terminal Operations Management | fleet safety and compliance | DSBP-P-000397 dsbp:primaryPurpose: "A safe, compliant, available fleet" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | purpose: without trapping excess working capital | DSBP-P-000110 skos:definition: "without trapping excess working capital" |
| DSBP-P-000115 Develop Intermediates Inventory Policy | open follow-up: operational accountability for intermediates | DSBP-P-000110 skos:editorialNote: "Operational accountability for intermediates, Refining or the planning domains" |
| DSBP-P-000116 Develop Finished Product Inventory Policy | boundary fixed with Plan Finished Goods Inventory (2026-09-18) | DSBP-P-000110 skos:editorialNote: "The boundary with Plan Finished Goods Inventory was fixed on 2026-09-18" |
| DSBP-P-000121 Manage Inventory Re-brands | industry term: re-brand | DSBP-P-000121 skos:altLabel: "Inventory Re-brand" |
| DSBP-P-000121 Manage Inventory Re-brands | industry term: re-brand, as converting unbranded to branded stock | DSBP-P-000121 skos:scopeNote: "which the industry calls a re-brand" |
| DSBP-P-000395 Terminal Operations Management | operational accountability for the fleet | DSBP-P-000798 skos:scopeNote: "that operator runs them" |

## Left for the integrator

* Load Products at the Loading Rack sits where the sweep's ready row placed it, under Terminal Operations Management,
  so it covers racks at terminals the marketing and distribution business operates; its scope note says that a
  midstream or logistics operator runs its own racks within Terminal Services. Most of the rack evidence is from
  refiners' logistics and midstream segments. Whether the process should sit one level up, under Terminal Services, so
  that it covers every operator's racks, is a placement question for the stand-in.
* Five held relationship facts in `migration/core-fact-map.csv` have an end at a merged process (four at Develop
  Finished Product Inventory Policy, one at Develop Intermediates Inventory Policy). A relationship batch that restores
  one re-points that end to DSBP-P-000110.
* Rail scheduling: Rail Transportation Services' scope note sends it to Planning, Scheduling & Optimization, while
  Perform Railcar Actualization and Settle Rail send rail contracting and fleet management to "logistics processes".
  Rail contracting has no process of its own yet.
* Pointers to C1 and C2 processes not yet in the core: Operate and Maintain Storage Tanks' boundary with spill
  prevention (C1) and refinery unit operations (C2, the tank line-up); Load Products at the Loading Rack's boundary with
  blending and certifying fuels (C2); Manage Safety (DSBP-P-000396), whose scope should point at C1's occupational
  safety, process-safety and spill processes (trim T28, not done here), and whose definition still says "terminal and
  fleet operations"; Terminal Operations Management's editorial note also still lists "fleet assets" among the assets
  1.2 asked about.
* Manage Fleet (Own/Third Party) keeps its `commercial` business domain and its responsible domain, Commercial &
  Marketing, unchanged under card HC-8; whether they follow it to Midstream & Logistics is a tag question for the
  integrator.
* The KPI measure list links days-of-supply and minimum operating inventory to DSBP-P-000116, which now maps to
  DSBP-P-000110; the truck crash and fatality measures linked to DSBP-P-000397 still hold.
* Batch C4 (B39) merges settlement and actualization processes that the new processes' scope notes name as boundaries
  (Perform Railcar, Truck and Vessel & Barge Actualization; Settle Rail; Settle Trucks); whichever batch merges second
  updates those sentences.
* Batch C3 should confirm it does not change Inventory Management (DSBP-P-000109), whose notes this batch edits.
* Skill gap SG-37 (renumbered on a clash): a scope note's "Includes" list should name the process's children.

Under DSBP-DEC-0162, Transport Mode cites the 49 CFR 195.2 record supplied by Organization and the 26 CFR 48.4081-1 record supplied by Party. The working manifest declares both dependencies. The package builder pins their selected versions. The B46 source lists and passages retain the evidence trail.

B87 builds on this batch and verifies the working Core and its migration files. The B42 tests retain a byte digest of the Core generated immediately before B87. [Nomination batch](../B87-nomination-information-flow/README.md)
