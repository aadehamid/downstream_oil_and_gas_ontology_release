# Batch B30: the system module

This batch brings 1.2's system module across to the new namespace, through the ontology skill's `references/new-module.md`, the path batch B29 proved on the lane module. In 1.2 the module listed one company's systems; here it becomes a list of system capabilities, each defined from a public source, with no members.

Round 1 of the independent review (`/mnt/project-files/ds_business_process/reviews/B30/round1.md`, kept outside the repository) asked for the changes this README now records: ERP held, SCADA out of the levels, the ISA-95 wording, the structural terms' evidence stated, and the shape described as what it does.

Status: applied as a candidate, DSBP-DEC-0105 (decided, delegated under DSBP-DEC-0040, after two review rounds and two quick checks; the reviews are in `/mnt/project-files/ds_business_process/reviews/B30/`). The fix for decision pack 7 (the kinds' path and the office capability, below) came after that approval, in 2571f15. Quick check of 2571f15 (Claude Fable 5.2, 2026-12-02): approved, with four smaller findings left as they are (listed in the README): "I agree with DSBP-DEC-0105 at 2571f15: the eight cherry-picks carry the reviewed changes, the fix applies TECH-S-1 and TECH-S-2 of decision pack 7 as written, and no check is weakened." On 2026-12-02, 027b3ac (batch B32) changed `build_candidate.py` so that the approved list leaves out excluded terms, from 136 items to 60, under decision pack 8, Part 8 (DSBP-DEC-0104). Stack quick check of bcb0828 (2026-12-02), with B32: approved: "I agree with DSBP-DEC-0105 and DSBP-DEC-0107 at bcb0828: the rebased commits carry the reviewed changes, V2 now fails an excluded term that comes back, the system approved list lost only excluded terms, and the rows and BUILD-STATUS agree apart from one sentence owed in the 0105 row." The next commit leaves out the excluded source records' 1.2 IRIs, the two vendor records the module re-points to the vendor's page and the 1.2 header too, from 60 items to 32, since check V3 approves each of those removals by the module's map. Quick check of 09132fc (Claude Fable 5.2, 2026-12-02) approved it, with four smaller findings left as they are and listed in B32's README: "I agree with DSBP-DEC-0105 and DSBP-DEC-0107 at 09132fc: the system and party approved lists hold no 1.2 IRI or vendor path, check V3 approves by the map only removals that V2 or the list still guards, and the rows record the stack check and the 027b3ac change." After 09132fc, only the record of this review changed. There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/system/`, the module's map, its approved list and its files map under `../../migration/`, and competency questions 6 and 69's queries and answers under `../../regression/`.

## The decision it applies

The stand-in, set up to decide in the owner's place (DSBP-DEC-0104), decided the module's split in decision pack 1, decision 3; the owner's card of 2026-12-02 lets the stand-in decide module splits. The reference keeps "one `System` class with no members", "a capability list ... aligned to ISA-95 levels", "each capability entering only with a public source for its definition", "each off-the-shelf product as `skos:example` on its capability, cited to the vendor's page" and "a system-kind list without "document"". Capability-to-process links are "rebuilt only where a public source ties the capability to the process's work". Pack 2 adds three rules: one name, one meaning in the flat namespace (TECH-Q-5), unsourced capabilities out of 1.0 and recorded as gaps (TECH-Q-6), and a "vendor example only" tier for pages that support an example and nothing else (TECH-Q-4).

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/system/1.5.0/`, which check V1 guards. Of its 58 terms, 5 stay; the rest leave with a map row each.

| Baseline term | New IRI | Status |
|---|---|---|
| `system:System` | `dsbp:System` | modified: a new definition from NIST, and no members |
| `system:SystemKind` | `dsbp:SystemKind` | modified: the kinds without "document" |
| `system:systemKind` | `dsbp:systemKind` | modified: its range is the two kinds left |
| `system:kind/application` | `dsbp:system-kind/application` | retained, with 1.2's definition and no source; path renamed by meaning |
| `system:kind/office-tool` | `dsbp:system-kind/office-tool` | retained, with 1.2's definition and no source; path renamed by meaning |

The 49 systems leave: 16 off-the-shelf products, 28 systems built or run by the company and 5 working documents. Each off-the-shelf product's row names the capability it would exemplify. The company's systems and documents are company layer (pack 1, decision 3; DSBP-DEC-0006, 0007 and 0034). The terms that only served the list of systems leave too: the code list of systems, the document kind, `namedBy` and `supports`, whose meaning (a named system supports a process) the capability links replace.

Of its 25 source records, 2 move: the vendor pages of the AVEVA PI System and of LexisNexis Bridger Insight XG, each re-opened on 2026-12-02 and now cited only by the product's example. The others are internal or name the company's systems, and leave.

The links go too: all 306 of 1.2's supports links leave. The stand-in counted 285 that pointed at processes already out of the core; the other 21 were leads, not evidence. 1 of the 21 came back on a public source, LexisNexis Bridger Insight's link to the KYC process, now sanctions screening to DSBP-P-000624; the other 3 links below are new. The other 20 leads were not searched one by one; they stay leads, listed by the baseline's `supports` statements on retained processes.

The module's own IRI is `https://w3id.org/ds-bp/ontology/modules/system`, for now. It is provisional, as the lane module's is: the release batch settles it with the core's own IRI. The title becomes "Downstream Oil and Gas Business Process Ontology: System". The module records its pre-release status in `dcterms:rights`. CC BY 4.0 applies on release (DSBP-DEC-0009, decision pack 2, H-4).

## What is new

The module adds 8 capabilities, 2 of them under 3 ISA-95 levels, 4 capability-to-process links and 2 off-the-shelf products as labelled examples. The 3 levels are Levels 2, 3 and 4 of the ISA-95 model's five, as ISA's overview describes them; process control sits under Level 2, manufacturing execution under Level 3, and Level 4 groups nothing until ERP is sourced. Of the 8 capabilities, 4 have a link. The structural terms are new: `SystemCapability`, the code list `SystemCapabilities`, `systemCapability` (a system has a capability, for a company's own layer) and `capabilityUsedIn` (a capability is used in a process of the core).

The names follow the naming rule. The value-stream module (batch B34) already uses `dsbp:Capability` for a business capability, which means something else, so the system module names its terms `SystemCapability` and `system-capability/<slug>`. A subclass link between the two would add a dependency between modules; it is listed for the integration module.

| Capability | ISA-95 level | Defined from |
|---|---|---|
| Process control | Level 2 | NIST glossary (DCS, from SP 800-82r3) and ISA's overview of ISA-95 |
| Manufacturing execution (MES) | Level 3 | ISA's overview of ISA-95 |
| Supervisory control and data acquisition (SCADA) | none | NIST glossary (SCADA, from SP 800-82r3); 49 CFR 195.446 supports its link only |
| Data historian | none | NIST glossary (Data Historian, from SP 800-82r3) |
| Laboratory informatics | none | ASTM E1578-18 |
| Terminal loading automation | none | California Type Evaluation Program certificate 5521-07 |
| Sanctions screening | none | OFAC's SDN list FAQs |
| Retail point of sale and back office | none | Conexxus POS/Back Office standards page |

The levels and placements come from ISA's overview page of the standard, not from the text of ANSI/ISA-95.00.01, which was not opened; the definitions say "as ISA's overview of the standard describes it". A capability sits under a level only where that page places it. The page puts SCADA at Level 3 in one sentence, while its own Level 2 heading, "Monitoring and supervising control", covers supervisory control, so SCADA is a top concept rather than resting a placement on that sentence. The code list holds the 3 levels beside the capabilities, so a query for its members returns 11 concepts, of which 8 are capabilities.

The eCFR section is a source of the SCADA concept only because it supports SCADA's link to Manage Pipeline Control Room; the definition rests on NIST.

`quotes.csv` holds each term's passage word for word, from pages re-opened on 2026-12-02, with how each was read. The `System` definition comes from NIST's glossary, which takes it from 44 U.S.C. 3502.

### Capability-to-process links

Each link rests on a public source that ties the capability to the process's work (`links.csv`):

| Capability | Process | Label | Source | Passage |
|---|---|---|---|---|
| Terminal loading automation | DSBP-P-000427 | Terminal Loading | CDFA certificate 5521-07, page 2 | "The terminal automation system is comprised of two versions of loading rack terminal operations." |
| SCADA | DSBP-P-000737 | Manage Pipeline Control Room | 49 CFR 195.446(a) | "This section applies to each operator of a pipeline facility with a controller working in a control room who monitors and controls all or part of a pipeline facility through a SCADA system." |
| Sanctions screening | DSBP-P-000624 | Perform KYC Due Diligence | OFAC FAQ 23 | "Is your customer located in the same general area as the SDN or another entry on one of OFAC's sanctions lists?" |
| Retail point of sale and back office | DSBP-P-000714 | Retail | Conexxus, document categories, Site | "A retail site is a physical location in which products and services are offered for sale to the public." |

DSBP-P-000714 and DSBP-P-000737 are newer core processes with no row in the core's process map, so the build checks a linked process against the working core and the map's exclusions instead. SCADA's link went to Pipeline Transportation Services (DSBP-P-000690) until 2026-12-02, when the bug-finding review of the pull request found that batch B37's Manage Pipeline Control Room is defined on the same section, 49 CFR 195.446, and that the link, which children do not inherit, left that process out of question 6's answers; the link's quote of paragraph (a) names the control room's work, not pipeline transportation, so the link moved, in 1742cc9. The quick check of 1742cc9 (2026-12-02) approved it: "All six problems are fixed, and the fix adds no overclaim. There are no blocking findings." After 1742cc9, only the record of this review changed.
### Products as examples

The examples are the AVEVA PI System on data historian and LexisNexis Bridger Insight XG on sanctions screening; SAP S/4HANA leaves with ERP and returns as its example when ERP is sourced. Each page has tier "vendor example only" in `sources.csv` (TECH-Q-4). The module holds no tiers, so the shipped shape checks what it can see: a page that is a product's example is never also a cited source. A vendor page that is nobody's example would pass the shape; the batch test catches it from `sources.csv`.

## The held capabilities

15 capabilities are held: out of 1.0 until a source meets the evidence rule, each with its search and leads in `held.csv` (TECH-Q-6). The searches the `searched` column names are the technical research of 2026-12-01, which sits in the project's research files, not in the repository. This batch opened nothing new for fuel pricing or market price data, two of TECH-Q-6's first six.

| Capability | Status | Why |
|---|---|---|
| Enterprise resource planning (ERP) | held | ISA's overview places ERP at Level 4 but does not say what it is or does; NIST's glossary gives the abbreviation only |
| Energy or commodity trading and risk management (ETRM/CTRM) | held | only vendor pages; the analyst glossary pages were blocked from the cloud |
| Refinery planning (linear programming) | held | only vendor pages |
| Refinery scheduling | held | only vendor pages |
| Supply and distribution planning | held | the page found describes the distribution network, not the software |
| Fuel pricing | held | carried from the research of 2026-11-24 and not re-opened |
| Market price data management | held | no source opened |
| Customer relationship management (CRM) | held | vendor pages only |
| Contract lifecycle management | held | vendor pages only |
| Financial planning | held | vendor pages only |
| Master data management | held | one analyst page and an upstream-led standard: below the evidence rule |
| Data platform | held | one practitioner article: below the evidence rule |
| Data quality management | held | W3C's vocabulary defines a quality measurement, not a system capability |
| Reporting and analytics | held | named in pack 1's list, not in the technical research's, so not searched |
| Office and collaboration software | held | no public source defines it; the kind office tool, kept without a source by pack 1, is a lead, not a definition (decision pack 7, TECH-S-2) |

## Where this differs from the decision pack

- **Levels, not six groups.** Pack 1 names six groups aligned to ISA-95. The module uses only Levels 2, 3 and 4 of the five that ISA's overview page describes, and places a capability in one only where the page does; a group no source defines would be a modelling interpretation.
- **Office tools.** Pack 1 asks for an "office and collaboration software" capability with no process links. No public source defines it, and pack 1 lets a capability enter only with one, so it is held. The kind office tool stays: pack 1 kept the kinds as structural vocabulary, and a kind is not a capability (decision pack 7, TECH-S-2).
- **Retail point of sale is in.** Pack 1 lists it among the unsourced capabilities; the Conexxus standards page now sources it.
- **The example-only shape.** TECH-Q-4 asks for a shape on the tier. The module holds no tiers, so the shape rejects a page that is an example and a source; the test checks the tier from `sources.csv`.
- **ERP is held.** Pack 1 names enterprise business as a group; the only source found names ERP without defining it (SG-39's test).
- **Reporting is held, unsearched.** It is in pack 1's list but not in the technical research's nine, so this batch records it as a gap rather than drop it.

## Decision pack 7

The stand-in answered the two questions this batch left open (decision pack 7, 2026-12-02):

- **TECH-S-1, decided by stand-in under DSBP-DEC-0104: the kinds' path is `system-kind/`.** In 1.2 the data-product, placement and system modules each put a code list under a bare `kind/`; the flat namespace drops the module segment, so `kind/` would hold three unrelated lists (TECH-Q-5, rule 4). The two kinds move to `dsbp:system-kind/application` and `dsbp:system-kind/office-tool`, and their map rows stay "retained", with the note that the local path was renamed by meaning. Check V2 reads the rename from `RENAMED_PATHS` in `validation/dsbp_checks.py`, and the batch test fails on any term of the core or a built module under a bare `kind/`.
- **TECH-S-2, decided by stand-in under DSBP-DEC-0104: the office capability is held, not merged.** Rule 2 joins terms with the same name and meaning; a kind classifies a system, while a capability says what it does. No source defines the capability, so it is held, and the office products' map rows stay excluded, typed by the kind.

### The quick check's smaller findings, left as they are

- The check that no term sits under a bare `kind/` lives in B30's test, so the data-product and placement batches must carry it, or it moves into `validation/dsbp_checks.py` later.
- The rebuilt commits before 2571f15 fail `test_check_sh_runs_this_test`, since that test still looked for B30's own line in `scripts/check.sh` until 2571f15.
- `system-kind/document` in `migration/system-approved.txt` was harmless: it is the moved IRI of the excluded kind "document", which the module does not declare. Since batch B32 applied decision pack 8, Part 8 (under DSBP-DEC-0104), the approved list names no excluded term or source record at its moved IRI, this one included: check V3 approves each by its excluded row in the map. Since the stack check, it names no 1.2 IRI and no vendor record either.
- The status text of the README and the decision row is pinned by the batch test, so a change to it needs the test changed too.

## The files map

`migration/system-files.csv` holds the module's 27 rows: 10 migrate-generalized, 6 superseded and 11 exclude, in the columns, disposition values and kinds of the full files map's draft (wave 1). Of those, 12 rows name what this batch built, 2 wait for the module's first release, and 7 are 1.2's release history, excluded under the owner's card HC-3 of 2026-12-02 ("Exclude, note the predecessor"). The new change log opens with one line naming system 1.5.0 and the migration map. The 4 other exclusions are the company's own system lists and wording.

### Where the targets differ from the draft

| File | The draft | B30 |
|---|---|---|
| the two question 6 queries | `validation/regression/queries/` | `regression/queries/`, beside the core's and the lane module's |
| release 1.4.0 and the system change log | superseded | exclude, under HC-3 |
| release 1.5.0's `shapes.ttl` | ontology/system/shapes.ttl | `ontology/system/system-shapes.ttl`, the name `new-module.md` gives |
| `system/README.md` and `README.html` | `ontology/system/source/README.*` | `ontology/system/README.*`, rendered by the documentation builder |
| `systems.ttl`, `vocabulary.ttl`, `shapes.ttl`, `sources.csv`, `build_systems.py`, `test_systems.py` | migrated under `ontology/system/source/` | superseded: the module, its shapes, and this batch's sources, script and test replace them |
| `definitions.csv`, `other-systems.csv`, `systems.csv` | migrated under `ontology/system/source/` | exclude: one company's systems (pack 1, decision 3) |

## The map

`migration/system-term-map.csv`: the map has 83 rows, one per baseline term and source record. Nothing is deprecated (pack 1, decision 5).

## What stays open

- **The held capabilities**, above, for the coverage table.
- **The module IRI and the pin to the core**, as for the lane module (SG-34).
- **A tier 1 source for six structural terms.** `SystemKind`, `systemKind`, `systemCapability` and `capabilityUsedIn` cite only a secondary copy of ArchiMate 3.2's definitions (goodea.eu), registered at tier 3; The Open Group's own page needs a sign-in. The passage quoted for the two kind terms defines an application component, which does not support a list of kinds. The kinds application and office tool keep 1.2's definitions with no source, and S-2 checks that they still cite none, so a source added later is a reviewed change. All six are kept by pack 1, decision 3, with a tier 1 source owed; NIST's glossary defines "application" as "A software program hosted by an information system" (from SP 800-137), a lead.
- **A firmer source for manufacturing execution.** ISA's overview says MES "manage manufacturing operations", which passes the names-or-defines test narrowly; ISA-95 Part 1's own text is owed.
- **A second source for terminal automation.** The regulator's certificate supports the loading-rack use. The scope note identifies printing and temperature correction as certified implementation features. A second source is owed (pack 1 names ILTA).
- **The owed-source exception.** The build and test allow the four structural terms in `SOURCE_OWED` to cite tier 3 sources only (today the ArchiMate copy is the batch's one tier 3 source), and fail once one cites a source of any other tier, so a term that gains a tier 1 source must leave the list. The module does not mark which of a capability's sources backs its definition and which its link; this README and `links.csv` do.
- **Two shape gaps.** No shape asks a level for a label, definition and source, or stops a capability from being both under a level and a top concept; the batch test checks both.
- **The cross-module test.** On this branch it sees the core and the lane module only; the claim that value-stream uses `dsbp:Capability` is checked when the modules meet.
- **A link between `SystemCapability` and value-stream's `Capability`**, for the integration module.

## Tests

`test_b30_system_module.py`, written before the module was built (DSBP-DEC-0011). Each test has a broken copy it must fail on:

- S-1: no `w3id.org/mpc` IRI and no company term in the module, its shapes, manifest or change log.
- S-2: `System` has no members, and the kinds are application and office tool only.
- S-3: each capability, level and structural term has a label, a definition and a public source, a tier 1 source among them except the four structural terms kept with one owed, no vendor page, and a passage from a cited source in `quotes.csv`. The two kinds are retained terms and are not checked here.
- S-4: the capabilities and their levels are exactly those of the build's data, and no held capability is in the module.
- S-5: each capability-to-process link is in `links.csv`, on a process of the working core.
- S-6: each product is a labelled example on its vendor's page, and no vendor page in `sources.csv` is cited as a source.
- S-7: the shapes conform on the module and the core together, and reject a product example's page cited as a source, a company system typed as a working document, a link to something that is not a process, and an example with no page record.
- S-8: questions 6 and 69 return what `links.csv` and the examples give.
- S-9: one map row per baseline term and source; the module passes checks V1 to V9 in module mode; no IRI it declares is declared by the core or another module.
- The README, the decision row and BUILD-STATUS state the figures, each computed from the data, and the written files are what the script writes, byte for byte.
