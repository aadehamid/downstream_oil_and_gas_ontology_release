# Batch B32: the party module

This batch brings 1.2's party module across to the new namespace, through the ontology skill's `references/new-module.md`, as batch B29 brought the lane module. The party module says who the business deals with: a party (a person or an organization), the roles it plays (buyer, carrier, shipper and so on), its customer accounts and classes, its sites, the brands and agreements it works under, and the products it buys. It is the second module after the core.

Status: applied as a candidate, DSBP-DEC-0107 (Decided (delegated under DSBP-DEC-0040)). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes and manifest under `../../ontology/party/`, the module's map, its approved list and its files map under `../../migration/`, the queries and answers of competency questions 19 to 23 and 25 under `../../regression/`, and the two must-be-empty queries under `negative-queries/`. The fix for decision pack 8, Part 8 (the approved list, below) passed its quick check, at ca027d3: "I agree with DSBP-DEC-0107 at ca027d3: the five cherry-picks carry the reviewed changes, the approved list names no excluded term, and check V3 with B32's own tests still fails a wrongly removed term." The follow-up commit took up three of that check's four minor findings, and B32 was rebased onto B30. The stack check of bcb0828 approved both batches: "I agree with DSBP-DEC-0105 and DSBP-DEC-0107 at bcb0828: the rebased commits carry the reviewed changes, V2 now fails an excluded term that comes back, the system approved list lost only excluded terms, and the rows and BUILD-STATUS agree apart from one sentence owed in the 0105 row." Quick check of 09132fc (Claude Fable 5.2, 2026-12-02) approved it, with four smaller findings left as they are and listed in B32's README: "I agree with DSBP-DEC-0105 and DSBP-DEC-0107 at 09132fc: the system and party approved lists hold no 1.2 IRI or vendor path, check V3 approves by the map only removals that V2 or the list still guards, and the rows record the stack check and the 027b3ac change." After 09132fc, only the record of this review changed.

## Where the decisions come from

- **The wave-1 research** read each of the module's items against public sources and gave each a status. `research-dispositions.csv` is its hand-back, copied with its rows unchanged (line endings made LF).
- **The stand-in's decision pack 2** answered the owner-level questions the research raised (the stand-in arrangement the owner set on 2026-12-01, DSBP-DEC-0104): the vendor role merges into supplier (ORG-S-4); the throughput holder becomes the shipper, and a terminal's storage account holder stays the position holder (ORG-S-5); the 14 products with a public definition stay in this module, with no product module (ORG-S-6); a contract-employer role waits for the core's process-safety processes (ORG-S-7); and the module's `governedBy` is renamed `worksUnderAgreement` (TECH-Q-5).
- **Decision pack 1, decision 2** sets what the party module keeps; decision pack 7, PTY-S-1, holds the system stages, below; decision pack 8, Part 8, keeps excluded terms off the approved list (all three under DSBP-DEC-0104).
- **This batch** applies those statuses and decisions term by term. `decisions.csv` holds 67 decisions: each label, definition, scope note and source this batch writes. `new-terms.csv` holds the 12 new terms.

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/party/2.1.0/`, which check V1 guards: its 658 terms and 21 source records. They move to `https://w3id.org/ds-bp/ontology/` with their local paths, the module segment dropped, as batch B20 moved the core's terms (DSBP-DEC-0091). The 19 links from the business lifecycle stages to processes move to the new IRIs the core's process map gives their processes.

In all, the map has 679 rows: 101 retained, 3 relabeled, 45 modified and 530 excluded, of which 31 are held. Most of the excluded rows are one company's own systems, fields and system codes, which leave the reference ontology (DSBP-DEC-0006). A held row is excluded for now and says what would bring it back; each note starts "held: ".

The module records its pre-release status in `dcterms:rights`. CC BY 4.0 applies on release (DSBP-DEC-0009, decision pack 2, H-4). It takes the title "Downstream Oil and Gas Business Process Ontology: Party", and names 1.2's working files in words where 1.2 cited them by file name.

### The party roles

A party role is a function a party performs. The roles now take the names that standards and regulators use, not one company's ERP partner functions:

| 1.2's role | Now | Source |
|---|---|---|
| Sold-To | Buyer (relabeled) | UN/EDIFACT party qualifiers, through GS1 EANCOM (BY) |
| Bill-To | Invoicee (relabeled) | the same list (IV) |
| Surety | Guarantor (relabeled) | FIBO's guaranty ontology |
| Dealer | Retailer | the Petroleum Marketing Practices Act and EIA's glossary |
| Jobber | Distributor, with Jobber kept as an alternative label | the Petroleum Marketing Practices Act |
| Throughput holder | Shipper; a terminal's storage account holder is the position holder | UN/EDIFACT (DEQ, formerly SH) and the IRS's fuel excise rules (26 CFR 48.4081-1) |
| Supplier | widened to goods or services, as UN/EDIFACT's supplier (SU) | UN/EDIFACT |
| Vendor | excluded, merged into Supplier | decision pack 2, ORG-S-4 |
| Sub-jobber | held: only one company names it | - |

Carrier, consignee, payer and position holder keep their 1.2 definitions and gain a public source.

UN/EDIFACT gives shipper as a synonym of consignor. The module keeps both roles and tells them apart in a scope note on each: the shipper is responsible for moving product under a throughput or transport agreement, the consignor sends a consignment with a carrier, and one party often holds both. The IRS's rules also name a throughputter; the shipper takes UN/EDIFACT's name, as ORG-S-5 decided.

The research proposed 13 new roles. This batch adds 8, below; the contract employer waits (ORG-S-7); and 4 are deferred, each owed: payee, since UN/EDIFACT's payee is a banking role ("the credit party when other than the beneficiary") and not the trade role the research meant; obligated party, the Renewable Fuel Standard's term, whose definition sits in a section of 40 CFR part 80 this batch did not read; reseller, which overlaps the distributor role and the reseller customer classes, and needs a definition that keeps them apart; and storage provider, which overlaps the terminal operator.

### The new terms

The batch adds 12 new terms: 8 party roles, 3 customer classes and one property. The roles are Seller, Consignor, Delivery Party and Importer (UN/EDIFACT), Terminal Operator and Refiner (the IRS's fuel excise rules; the refiner also from the Petroleum Marketing Practices Act), and Franchisor and Franchisee (that Act). The customer classes are Sales for resale and Sales to end users, EIA's two sales types, and Dealer tank wagon customer, from EIA's glossary. The property is `worksUnderAgreement`.

### One name, one meaning

The core already declares `dsbp:governedBy`, with another meaning. 1.2's party module had its own `governedBy` (a party role works under an agreement), so moving it would have given one name two meanings. It is renamed `worksUnderAgreement` (decision pack 2, TECH-Q-5), defined from FIBO's contracts ontology, and its shape moves with it. A test fails on any term the module and the core both declare.

### Customer classes

1.2 grouped its customer classes into four groups of its own. The two groupings EIA uses, sales for resale and sales to end users, replace them, and each class now sits under one of them:

| 1.2's class | Now | Under |
|---|---|---|
| Branded jobber | Branded distributor | sales for resale |
| Direct dealer | Branded retailer | sales for resale |
| Independent retailer | Unbranded retailer | sales for resale |
| Unbranded customer | Unbranded reseller | sales for resale |
| Terminal rack customer | Rack customer | sales for resale |
| Wholesale marketing | Bulk customer | sales for resale |
| Commercial and industrial end user | kept, with the fleet-card clause dropped | sales to end users |

The branded classes rest on the Petroleum Marketing Practices Act's franchisee. The unbranded classes rest on EIA's retailer and reseller, which say nothing of brands, together with the OECD Competition Committee's report Competition in Road Fuel (2013), which names "unbranded independent retailers" and retailers (supermarkets) that "buy unbranded fuel", and whose United States contribution names "unbranded wholesale prices", the prices at which resellers buy unbranded product. The unbranded retailer's "not a franchisee" rests on the Act's franchisee. A test checks that each class whose label names a brand quotes a passage that does. The dealer tank wagon customer is a customer whose retail outlets buy at EIA's dealer tank wagon prices.

DSBP-DEC-0279 clarifies Rack customer and Bulk customer. Qualifying resale purchases under the EIA reporting categories can support a dated account classification. DSBP-DEC-0282 clarifies what the account classification says about individual purchases. The [customer purchase evidence](customer-purchase-evidence.md) shows how those categories relate to end-user purchases, distribution roles, brand licensing and transport.

The shape on a customer's class now says a class assignment names a class, never one of the two sales-type groupings.

### Products, sites and agreements

- **Products.** The 14 products with a public definition stay in this module (decision pack 2, ORG-S-6), with definitions from the EIA and the IEA. The Gasoline family follows EIA's Total Motor Gasoline grouping. Distillates follows the IEA Oil Market Report grouping. No. 1 fuel oil uses its own EIA entry. Butane, toluene and xylene are defined only as gasoline blendstocks the IRS's fuel excise rules list, since that list is all the source says; 1.2's "petrochemical feedstock" leaves with no source behind it. They become top concepts, as no defined product is their broader term. The Product class drops the sentence that spoke of "this repository" and takes EIA's petroleum products. 13 products stay held until a public definition is read (asphalt, coke, petrochemicals and renewable diesel among them).
- **Sites.** Station is defined from EIA and EPA; terminal, bulk plant and cardlock keep their definitions and gain public sources. The cardlock ("an unattended fueling site that customers use with a card") rests on three independent companies, PetroCard, Quick Fuel (a World Fuel brand) and C-NRG Fleet, each of whose quoted passages says the site is unattended or unstaffed and used with a fleet card; a test counts company groups, not publisher names. The site definition drops the airport location and the pipeline delivery point, both held.
- **Agreements.** The brand-license agreement type becomes Franchise, with Brand licence kept as an alternative label, from the Petroleum Marketing Practices Act; Brand and `coversBrand` name it. The fuel-supply agreement names the new classes in place of 1.2's ("branded jobber, direct dealer"), and a scope note says how it sits beside the franchise: one branded agreement can be both.
- **Operating models.** COCO, CODO and DODO enter as decision pack 1, decision 2 allows, with a public source: the OECD report defines them, so each takes the spelled-out label ("Company owned, company operated" and so on), keeps the acronym as an alternative label, and is defined from the report. `atSite` names the retailer in place of the dealer. The fleet-card program and offtake agreement types are held.
- **The customer account** drops the company-code assignment, whose property names one ERP product's field and is held, and cites FIBO's `Account` class, which it matches closely (FIBO's own `CustomerAccount` is narrower). Its scope note now says the account is the buyer for sales volume.

### Definitions and evidence

57 definitions or labels are new or changed, counting the new terms. Each cites a public source with a title, publisher, URL, version or issue date, and access date (check V6), and each has a quotation: `quotes.csv` holds 66 passages from the 17 sources the module cites, each word for word from the opened page, with how and when it was read. The source passages support the definitions. Scope notes mark conventions of this reference model. `sources.csv` lists 15 sources. Core supplies the existing bibliography for the petroleum marketing statute and the filing cited by Rack customer and Bulk customer. The evidence rule asks for a standard or regulator (tier 1); the OECD, an intergovernmental body, counts as tier 1 here, as wave 1 counted the IEA. Otherwise it asks for or three or more independent companies, term by term. The three cardlock companies' pages support the cardlock site type. The filing supports the Rack customer and Bulk customer scope examples. The EIA glossary supports both definitions.

The quotations are the sources' text, quoted for citation, not under the module's CC BY 4.0. `quotes.csv` stays in this batch folder, and the manifest lists only `party.ttl` and `party-shapes.ttl` and says so.

The Party graph records section versions from the eCFR history. The source register keeps the date of the evidence read in a separate field. Transport Mode cites the Party record for the taxable-fuel definitions. [26 CFR 48.4081-1](https://www.ecfr.gov/api/versioner/v1/versions/title-26.json?part=48&section=48.4081-1) [40 CFR 63.11100](https://www.ecfr.gov/api/versioner/v1/versions/title-40.json?part=63&section=63.11100) [40 CFR 63.11132](https://www.ecfr.gov/api/versioner/v1/versions/title-40.json?part=63&section=63.11132)

### The shapes

1.2's shapes come across less every shape that names an excluded item. The six shapes that fix each business lifecycle stage's processes were aimed with SPARQL targets, which are advanced SHACL; the shared check runs core SHACL only, so they never fired. Each names one stage, so each now targets that stage directly (`sh:targetNode`), and a test shows one rejecting a stage with a process it does not have. The plain target is slightly stricter: a SPARQL target chose a stage only when it had a link, so a stage whose links were all removed passed, and now it fails. 1.2's prefix declaration served only the SPARQL targets, so it is not copied.

### The reasoner check

Check V8 runs the HermiT reasoner, which refuses `xsd:date`, the range of `validFrom` and `validTo`. V8 now reads a range in a listed set of XML Schema types outside the OWL 2 datatype map (`xsd:date`, `xsd:time`, the `xsd:g...` types and the three duration types) as `rdfs:Literal`, a weaker axiom: it can miss a clash of date values but never reports a false one. A test in `validation/test_dsbp_checks.py` fails without that.

### The questions

The queries of competency questions 19 to 23 and 25 move to the new prefix, and their answers are the baseline's, moved through the maps, with each difference this batch makes named in the test: the account's new definition (19), the new and removed role labels (20), 1.2's file citations in words (21), the credit roll-up left out (23, as the roll-up is held), and the buyer for sales volume (25). Questions 21 and 24 each have a must-be-empty query, which V9 cannot hold, so they stay in `negative-queries/` and the batch test runs them. Question 21's looked for any role label with "ship" in it; since the throughput holder is now the Shipper, it looks for a ship-to role. Question 20b reads the predecessor company's parties and is excluded. Questions 24a and 26 run with the synthetic Party examples in checks V4, V5 and V9. V8 reasons over the Party and Core vocabularies. V4 checks the date assertions in the examples.

## The research's statuses this batch changes

The batch follows the research's status for every item but these:

- **Held to excluded (24).** Each held item is excluded with a "held: " note, as a held item cannot ship in a release.
- **Retained to modified (10).** The customer account, site, Brand, `coversBrand`, `classValue`, the customer-class list, the commercial and industrial end user, the supplier role, the fuel-supply agreement and `atSite`: each definition names something this batch holds, renames or widens.
- **Retained to excluded (2).** `governedBy`, renamed, and `correspondsTo`, held with the system stages it links.
- **Modified to excluded (6).** The system-stage list and its 5 stages are held: each stage's definition names one company's systems, and no public source for a generic set of record stages was read. Decision pack 1, decision 2 kept the stages with definitions that name no system; the stand-in's decision pack 7 under DSBP-DEC-0104, PTY-S-1 (2026-12-02), confirms the hold, as no such definition has a public source and the capabilities they would link to are held in batch B30.
- **Modified to retained (3).** `accountFacet`, `creditTerms` and `stageProcess` keep their definitions; only their notes and links change.
- **Relabeled to modified (3).** COCO, CODO and DODO take the OECD's spelled-out labels, as the research proposed, and the OECD's definitions too.

The later mapping decision also records Party, Person and Organization as modified. Their class definitions stay the same and the external links change.

A test lists these departures and fails on any other, such as a decision that keeps a held item.

## External mappings

[DSBP-DEC-0287](../../registers/decision-register.md) keeps the Party, Person and Organization correspondences in the [Party SSSOM table](../../ontology/party/mappings.sssom.tsv). The graph uses `rdfs:seeAlso` for navigation. The SKOS mapping predicates would infer that both endpoints are concepts. FOAF Agent also covers software and artifacts. FOAF Person supplies the general person class. ORG Organization describes people organized into a community or structure. [SKOS mapping properties](https://www.w3.org/TR/skos-reference/#mapping) · [FOAF 0.99](https://xmlns.com/foaf/spec/) · [W3C ORG](https://www.w3.org/TR/vocab-org/#org:Organization)

OEO v2.14.0 defines LPG as a mixture. EIA groups separately marketed propane and butanes with mixtures. The 2025 CFR names butane as a gasoline blendstock. The table records the rejected broader mappings for butane and consumer-grade propane. Both retain a see-also link to OEO LPG. The product definitions stay the same. [OEO v2.14.0](https://openenergyplatform.org/ontology/oeo/releases/2.14.0/oeo.owl) · [EIA LPG glossary](https://www.eia.gov/tools/glossary/index.php?id=Liquefied%20petroleum%20gases) · [EIA consumer-grade propane](https://www.eia.gov/tools/glossary/index.php?id=Propane#prop_cg) · [2025 CFR](https://www.govinfo.gov/content/pkg/CFR-2025-title26-vol18/xml/CFR-2025-title26-vol18-sec48-4081-1.xml)

DSBP-DEC-0289 records the ten reviewed product correspondences in the same table. The graph publishes see-also links to the OEO classes. The OEO definition of motor gasoline includes gasoline blending components intended for finished fuel. That supports the gasoline close match and the blend-grade broader match in the table. No. 2 fuel oil maps to the broader OEO heating-oil group. Toluene and mixed xylene blendstocks record related matches to the hydrocarbon class. The table keeps the three rejected inherited predicates with their reasons. [OEO v2.14.0](https://openenergyplatform.org/ontology/oeo/releases/2.14.0/oeo.owl) · [EIA product reporting definitions](https://www.eia.gov/dnav/pet/TblDefs/pet_move_wkly_tbldef2.asp)

A package rehearsal found the same rows for Q11, Q11b, Q15b and Q60 after these ten link substitutions. The package check compares the copied SSSOM table with the committed source and the approved preview. [Package verification](../B72-release-package-inputs/README.md)


## The files map

`migration/party-files.csv` holds the module's 48 rows: 20 migrate-generalized, 19 superseded and 9 exclude, in the columns of the full files map's draft (wave 1). 24 of them name what this batch built. The batch also verifies the synthetic Party examples and question 24a. The examples conform to the Party shapes and the query returns the recorded roles for an example trader. The batch test loads the examples separately from the reference graph. The module guide is available in Markdown and HTML. The change log, catalog record and JSON-LD await the first release. Question 26 resolves a unique recorded role of the requested type on an order. The test covers orders with no role and orders with two buyers. The 9 excluded files are one company's customer systems and question 20b. 7 rows are 1.2's release history (the module's change log and release 2.0.0), excluded by the owner's card of 2026-12-02, "Exclude, note the predecessor" (HC-3); the module's change log will name its 1.2 predecessor and the migration map.

In V3's terms, the approved list has 98 items: each item check V3 sees change, with its reason in the batch test (new, decided, cited anew, re-pointed or rewritten). It names no term or source record the map excludes. Listed under the new namespace, those would read as reference terms, and among them were flows named after commercial systems, a property named after one company and `feeds`. Check V3 in module mode approves each one the module removes by its excluded row in the map instead, and a test fails if one comes back. Check V2 fails an excluded term whose new IRI is in the module, even carried over whole, which V3 cannot see, and an excluded row with no note saying why (Part 8 check, decided by stand-in under DSBP-DEC-0104 (decision pack 8)). Nor does it name 1.2's ontology header, whose removal V3 also approves by the map, so it holds no 1.2 IRI (the stack check, minor 2). Party's `feeds` stays excluded, and `party.ttl` declares none (NM-1, settled by decision pack 2, TECH-Q-5 (decision pack 8)).

## Owed

- **The credit roll-up.** The relationship type is held, but `creditTerms`, the party relationship and `fromRole` still mention it in their definitions. They need a public source for the roll-up, or new wording, in a later batch.
- **1.2's practice in kept texts.** The party transaction association still names a case, a transaction kind this batch excludes; the relationship-management and onboarding stages describe one way of working (a customer portal, a territory manager, a customer master that is replicated and enriched). Each needs a public source or new wording.
- **The four deferred roles**: payee, obligated party, reseller and storage provider, above.
- **One name, one meaning, by case.** `dsbp:product` (the code list) and `dsbp:Product` (the class) differ only by case. Both come from 1.2, and renaming either changes an IRI, which the release batch can decide with the module IRI.
- **The held items (31).** 13 products, 4 customer classes, 2 agreement types, 2 site types, the sub-jobber role, the company-code property, the credit roll-up and the system stages with their link. Each note says what would bring it back.
- **The contract-employer role** waits for the core's process-safety processes; the organization batch adds it (decision pack 2, ORG-S-7).
- **The old role names elsewhere.** Locked competency question 25 still asks about the "sold-to", and some of the core's process texts (such as the customer master data process's provenance and definition) name Sold-To, Bill-To and Ship-To. Changing a locked question takes a recorded decision, and the core's texts belong to a core batch; both are left as they stand here.
- **A guard beyond the map row.** V3 approves the removal of an excluded term by its map row, so changing a kept term's row to excluded, with a note, would approve its removal. This batch's test pins each row's status to the research and a listed set of departures; a shared guard for later modules, such as an excluded count in each manifest that the module check compares, is skill gap SG-43.
- **A legitimate reuse that V2's strict rule could fail.** V2 fails an excluded term whose new IRI appears anywhere in the module. A later module that excludes its own copy of a name and then points at another module's term of the same name, as party does with `governedBy` in spirit, though party does not name the core's term, would fail until the rule knows the term is declared elsewhere (the stack check, minor 5). The rule errs on the safe side.
- **The module IRI** is provisional, as the lane module's is; the release batch settles it with the core's own IRI.
- **The kept taxonomy failures.** `check_taxonomy.py` reports two kinds of failure on the module that 1.2 has by design: `validFrom` and `validTo` have no single domain, as they date roles, relationships, accounts and class assignments alike; and each PIDX product family is a one-letter code typed `xsd:string`, which takes no language tag. The test names both and fails on any other.

## Tests

`test_b32_party_module.py`, written before the module was built (DSBP-DEC-0011). Each test fails on a broken copy. No test can compare a quotation with its live page; that rests on the independent review.

- P-1: no old namespace, company term or working file in the module, its shapes or its manifest.
- P-2: one map row for each term and source record, with the status the research and this batch's decisions give, and no departure from the research but the listed ones.
- P-3: classes and properties keep their domains and ranges.
- P-4: the 19 lifecycle links point at the core's new processes.
- P-5: each new or changed definition and relabel has a public source and a quotation.
- P-6: the customer classes and products rest on tier 1 sources; a class whose label names a brand quotes a passage that does; the cardlock rests on three company groups, each passage saying unattended and card; the shipper and consignor are told apart.
- P-7: the role labels are the industry's, not ERP partner functions.
- P-8: the module says nothing, typed or not, about a term the core or the lane module holds.
- P-9: the shapes conform on the module, the core and valid records, use core SHACL targets only, and reject three broken copies.
- P-10: the questions' answers are the baseline's with the named differences, and the must-be-empty queries return nothing.
- P-11: the module passes checks V1 to V9 in module mode, and adds only the two kept taxonomy failures.
- The README, the decision row and BUILD-STATUS state the figures, each computed from the data; the source register lists the module's sources; and the byte checks pin the historical builder output. [Batch B180](../B180-party-identity-details/README.md) checks the current files against a replay of that output with the reviewed patch.

Smaller findings of the quick check of 09132fc, left as they are:
- V3 does not compare the old module header with the new one; the new header is approved by the list. The validator's wording "compared on the new header" should say "approved by the list" at the next change to it.
- The system list still names two vendors' own page addresses, because the module holds those records (DSBP-DEC-0105).
- A source row can be re-pointed onto a record the module already holds and pass V2 and V3; B30's test pins its two re-pointed rows, and the fuller guard belongs with SG-43.
- The lane list still names its 1.2 header and one 1.2 source record; B29 is frozen and outside this change.

### Scope corrections

DSBP-DEC-0136 aligns the gasoline and middle-distillates families with their children and records the EIA and IEA reporting boundaries. The site brand assignment records dates of authorized brand use. The model treats agreement renewal and site conversion as separate outcomes. Section 2802(a) of the U.S. Petroleum Marketing Practices Act provides the example of separate termination and nonrenewal rules for covered franchises.

Under DSBP-DEC-0162, Core supplies the shared 15 USC 2801 bibliography record. Party keeps its citations and evidence passages.

## Nomination and receipt evidence

Load the Party vocabulary with the [synthetic deployment](fixtures/nomination-and-receipt.ttl). Q75a checks the terms of the recorded appointment and every required approval. It leaves authorization unresolved when the evidence conflicts. Q75b reports acceptance, custody and signatures from their own records. A receipt must identify one nomination. Conflicting scalar fields leave the affected details unresolved. A current quantity requires a single received movement and measurement pointer. Every predecessor in its revision chain must identify that movement. Reachable cycles and evidenced later readings for the same movement leave the quantity unresolved. This exercise uses local deployment terms. DSBP-DEC-0173 and DSBP-DEC-0175 set its scope. [Package rehearsal](../B72-release-package-inputs/README.md#run-the-package-questions)
