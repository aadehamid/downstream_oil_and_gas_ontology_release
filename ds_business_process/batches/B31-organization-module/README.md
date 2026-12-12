# Batch B31: the organization module

This batch brings 1.2's organization module across to the new namespace, through the ontology skill's `references/new-module.md`. It was built as the second module after the core, after the lane module (batch B29), and beside the system module (batch B30) and the party module (batch B32), which were built at the same time.

Status: applied as a candidate, DSBP-DEC-0106 (decided, delegated under DSBP-DEC-0040, after the independent review). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/organization/`, the module's map, its approved list and its files map under `../../migration/`, and competency question 60's query and answer under `../../regression/`.

## Who decided the split

The stand-in decides the reference/company split of each module in the owner's place (the owner's delegation of 2026-12-01, widened by the owner's card of 2026-12-02, 00:42 UTC; the build thread records it in the register). For this module that is decision pack 1, decision 1, and decision pack 2, ORG-S-1 to ORG-S-9 (`stand-in/decision-pack-1.md` and `stand-in/decision-pack-2.md` in the project files). In short, the reference layer, which any downstream company can reuse, keeps the pattern: how a role is given a responsibility on a process, and how one legal entity controls another. A company's own job titles, positions and RACI rows (who is Responsible, Accountable, Consulted or Informed for each process) go to its company layer.

| Decision | What it says | What this batch does |
|---|---|---|
| ORG-S-1 | The source's own wording of a role is company data | `sourceRoleText` and its shape leave |
| ORG-S-2 | 17 CFR 23.600, a CFTC rule for swap dealers, may define terms but not typical duties | 4 terms rest on it, each with a scope note saying whom the rule binds; the RACI rows it alone supports are owed |
| ORG-S-3 | Role types resting on job postings wait until the postings are archived | commercial scheduler and refinery planner are held |
| ORG-S-7 | The core gains process-safety processes in a separate batch; the organization module builds the role and unit types now | 3 types from 29 CFR 1910.119 are built; their RACI rows are owed: their processes are now in the core (batch B36), and linking the rows is owed to a follow-up batch |
| ORG-S-8 | The UK data roles need their source re-opened | the UK Government Digital Service's data ownership model (published 16 April 2026) was opened and quoted |
| ORG-S-9 | The Accountable-role check belongs to the company layer | question 4 stays informational; no shape asks every process for an Accountable role |

ORG-S-4 to ORG-S-6 are about the party module, not this one.

## What changes

The baseline is 1.2's release `business_architecture/ontology/releases/organization/2.2.0/`, which check V1 guards. Its 14 vocabulary terms move to `https://w3id.org/ds-bp/ontology/` with their local paths, the module segment dropped (DSBP-DEC-0091):

| Baseline term | New IRI | Kind |
|---|---|---|
| `orgm:ResponsibilityAssignment` and `orgm:ControlRelationship` | `dsbp:ResponsibilityAssignment`, `dsbp:ControlRelationship` | class |
| `orgm:forProcess`, `orgm:assignedRole`, `orgm:raciLevel`, `orgm:controllingEntity`, `orgm:controlledEntity` | `dsbp:forProcess` and so on | object property |
| `orgm:asOf`, `orgm:ownershipShare` | `dsbp:asOf`, `dsbp:ownershipShare` | datatype property |
| `orgm:RaciLevel` | `dsbp:RaciLevel`, relabeled "RACI levels" | code list |
| `raci:accountable` and the other 3 levels | `dsbp:raci-level/accountable` and so on | code-list value |

No definition, notation or range changes. The code list's label changes from "RACI level" to "RACI levels", because the property `raciLevel` has the label "RACI level" and one name has one meaning. The citations that named 1.2's working files (its ontology playbook and its process map) name them in words, each date kept. `assignedRole` keeps 1.2's definition, whose second sentence calls a role "a position people hold"; in this module a position is a company's `org:Post`, so a scope note now says the role is a role type of the reference or a company's own post, never a person.

What leaves:

- the property `sourceRoleText` (ORG-S-1);
- 1.2's 60 company role titles: each map row names the title's generic successor, a role type of this batch, a held one, or "none found" (`role-successors.csv`);
- 1.2's 940 RACI rows: every one is on a process the core's process map excludes, and each map row names that process;
- 1.2's internal process map, which the titles and rows cited;
- the title "MPC Organization Module", which becomes "Downstream Oil and Gas Business Process Ontology: Organization". The module's own IRI becomes `https://w3id.org/ds-bp/ontology/modules/organization`, provisional in the manifest until the release batch settles it with the core's own IRI. As in the lane module's map, the ontology's own IRI has no row in the term map, since check V2 maps the module's terms and source records, not its header.

## What is added

The batch adds 15 role types and 4 unit types. A role type is the kind of role a person can take, such as credit analyst; it is an `org:Role` of the W3C Organization Ontology (2014). A company's own position, such as its credit manager for a region, is an `org:Post` in its company layer. A unit type is a kind of organizational unit a regulation names, such as a process hazard analysis team, used to classify a company's own units. Each sits in its code list (`dsbp:RoleTypes` or `dsbp:OrganizationalUnitTypes`) with one label, one definition, its local path as notation (DSBP-DEC-0100's rule) and a tier 1 public source that defines it or names it as the one who does the work. Where O*NET, the U.S. Department of Labor's occupational standard, has the occupation, the role type has a `skos:closeMatch` to it: close, not exact, since O*NET describes a U.S. occupation and the role type a role in a company. The chief compliance officer's match is to O*NET's compliance managers; that page is a mapping target, not a source of its definition, which rests on 17 CFR 3.3 alone.

There are 2 role families. A role type joins a family only through a process of the core below the L1 area whose definition covers the role type's work, named in `role-types.csv` (`family_basis`) and in the family's scope note, and the family is that process's L1 area: a `skos:Collection` named after the area, such as "Midstream & Logistics roles", with the area as `dcterms:subject`. Each match is this module's reading of the two definitions, and each family's scope note says so. The chief compliance officer matches Develop Compliance Policies & Procedures, the credit analyst Perform Counterparty Credit Reviews and the logistics analyst Distribution Planning & Scheduling and Inventory Management, all in Commercial & Marketing; the pipeline controller matches Pipeline Transportation Services in Midstream & Logistics. The other 12 areas of the core have no family yet: Refining, Petrochemicals, Lubricants & Specialties, Environment, Health & Safety, Procurement & Supply Chain (Goods and Services), Finance, Human Resources, Information Technology, Legal & External Affairs, Strategy & Business Development, Enterprise Risk Management and Business Process Excellence. No built role type is placed under one of their processes yet; decision 1 asks for families named after the areas, and a family with no member would say nothing. (Note of 2026-12-02: B49 and DSBP-DEC-0129 add Renewable Fuels. It has no B31 role family.) (Note of 2026-12-06: B95 and DSBP-DEC-0221 move New Product & Service Development to Level 1. It has no B31 role family. The counts above describe B31's original areas.) 11 role types sit in no family. The rule is the same for each: the refinery operator has none because the core's Refining area has planning and turnaround processes but no process for running the units; the process safety compliance auditor and the purchasing agent have none because, when this batch was decided, Environment, Health & Safety had no process safety process and Procurement & Supply Chain had no process below the area; the core now has Audit Process Safety Compliance (DSBP-P-000728, batch B36) and, below Procurement & Supply Chain, Source and Contract Goods and Services (DSBP-P-000822) and Manage Suppliers and Contractors (DSBP-P-000823), so whether their definitions cover these two role types' work, and the families that follow, is owed to a follow-up batch; and the laboratory chemist (Crude/Feed Quality Management keeps quality data, it does not analyse samples), the compliance officer (O*NET's licences and permits, not the core's trading compliance) and the tank car, truck and ship loader (Terminal Loading controls who may lift, not the physical loading) have none because no process's definition covers their work.

10 role types are held, and stay out of the module until their evidence is in. The trader and the internal auditor are among them: 17 CFR 23.600 sets limits on traders and says who tests the risk management program, but it defines neither role, and no other source opened in this batch does.

The full list, from `role-types.csv`:

| ID | Kind | Label | Status | Source | Family and the core process it rests on, or why it is held |
|---|---|---|---|---|---|
| R01 | role type | governing body | built | 17 CFR 23.600 and FRC governance guidance | none: no process of the core matches its work yet |
| R02 | role type | senior management | built | 17 CFR 23.600 and FRC governance guidance | none: no process of the core matches its work yet |
| R03 | role type | chief compliance officer | built | 17 CFR 3.3 | commercial and marketing, through DSBP-P-000340 |
| R04 | role type | internal auditor | held | none yet | held: no public source defines the role; 17 CFR 23.600 only says who performs the annual testing of the risk management program, which is a duty of a swap dealer's staff, not a definition (review round 1, finding 1); enters when a tier 1 source defines it or 3 or more downstream companies describe it |
| R05 | role type | trader | held | none yet | held: no public source defines the role; 17 CFR 23.600 only sets limits on traders and defines the business trading unit, which is a duty of a swap dealer's staff, not a definition (review round 1, finding 1); enters when a tier 1 source defines it or 3 or more downstream companies describe it |
| R06 | role type | credit analyst | built | O*NET 13-2041.00 | commercial and marketing, through DSBP-P-000265 |
| R07 | role type | commercial scheduler | held | none yet | held by stand-in decision ORG-S-3: rests on job-posting snippets for 3 companies; enters when each posting is opened in full and archived |
| R08 | role type | refinery planner | held | none yet | held by stand-in decision ORG-S-3: rests on job-posting snippets for 5 companies; enters when each posting is opened in full and archived |
| R09 | role type | refinery operator | built | O*NET 51-8093.00 | none: no process of the core matches its work yet |
| R10 | role type | pipeline controller | built | 49 CFR 195.2 | midstream and logistics, through DSBP-P-000690 |
| R11 | role type | process safety compliance auditor | built | 29 CFR 1910.119 | none: no process of the core below its area matches its work yet |
| R12 | role type | data owner | built | UK GDS data ownership model | none: no process of the core matches its work yet |
| R13 | role type | data steward | built | UK GDS data ownership model | none: no process of the core matches its work yet |
| R14 | role type | data custodian | built | UK GDS data ownership model | none: no process of the core matches its work yet |
| R15 | role type | head of finance | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R16 | role type | head of legal | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R17 | role type | head of refining | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R18 | role type | head of commercial, supply and trading | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R19 | role type | head of logistics | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R20 | role type | head of human resources | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R21 | role type | purchasing agent | built | O*NET 13-1023.00 | none: no process of the core below its area matches its work yet |
| R22 | role type | logistics analyst | built | O*NET 13-1081.02 | commercial and marketing, through DSBP-P-000087 |
| R23 | role type | laboratory chemist | built | O*NET 19-2031.00 | none: no process of the core below its area matches its work yet |
| R24 | role type | tank car, truck and ship loader | built | O*NET 53-7121.00 | none: no process of the core below its area matches its work yet |
| R25 | role type | compliance officer | built | O*NET 13-1041.00 | none: no process of the core below its area matches its work yet |
| U01 | unit type | business trading unit | built | 17 CFR 23.600 | (unit types have no family) |
| U02 | unit type | risk management unit | built | 17 CFR 23.600 | (unit types have no family) |
| U03 | unit type | process hazard analysis team | built | 29 CFR 1910.119 | (unit types have no family) |
| U04 | unit type | incident investigation team | built | 29 CFR 1910.119 | (unit types have no family) |

## Evidence

Each term rests on the passages of its source, copied into `quotes.csv` from pages read on 2026-12-02 or 2026-12-04, with how it was read and whether the passage is the page's whole paragraph or one unbroken run of text from a longer one. A paragraph is one as the fetch tool's text of the page gives it. That is 37 passages from 14 sources: the eCFR pages of 17 CFR 23.600, 17 CFR 3.3, 29 CFR 1910.119 and 49 CFR 195.2, the GOV.UK page of the data ownership model, 7 O*NET occupation pages, the W3C Organization Ontology for the two code lists and the unit type class, and the UK Financial Reporting Council’s Corporate Governance Code Guidance for the governing body and senior management responsibilities. `quote-hashes.csv` holds a SHA-256 hash of each passage as read, so a later edit of a passage fails the test. `definition-terms.csv` splits each definition into its phrases, checks each phrase's content words against the passage it rests on (a word the passage lacks, such as "organization" for 17 CFR 23.600's "registrant", is listed on its row with the reason, and the term's scope note names it), and records the actor the passage names: the term itself (by its definition, or as the one the passage names as doing the work) or someone else, such as the employer who certifies the compliance audit, whom the definition must then name too. Together the phrases cover every content word of each definition, so a clause with a content word that no checked phrase holds fails the test. A passage in a list, such as a duty of 17 CFR 3.3(d) or a member of the governing body's definition, is read with its lead-in ("The chief compliance officer's duties shall include, but are not limited to:"; "Governing body. This term means:"), which is quoted too. Where a definition says "the organization" for 17 CFR 23.600's "registrant", the term's scope note says so. The chief compliance officer's close match, O*NET's compliance managers, is recorded in `match-targets.csv` with its title and the date it was opened. The eCFR pages' dates come from eCFR's versions of each title. ISO's online browsing platform was not used.

## O*NET occupation mappings

The eight role lookups point to O*NET's published `ceterms:Occupation` identifiers. `match-targets.csv` records each occupation code and its summary report URL. The definitions, source citations and role identifiers stay the same. Question 60 returns the occupation identifier in its `closeMatch` column.

The [SSSOM mapping table](../../ontology/organization/mappings.sssom.tsv) records the scope of each match. Use these matches to retrieve occupational profiles. A match gives no official occupation assignment or regulatory obligation. For example, the refinery operator role describes operation of refining units. The O*NET occupation also covers pump-system operators and gaugers. The designated chief compliance officer's reporting and annual duties come from the regulation cited by the role. [SKOS mapping semantics](https://www.w3.org/TR/skos-reference/#mapping) · [O*NET-SOC 2019 taxonomy](https://www.onetcenter.org/taxonomy.html)

The occupational records come from the O*NET 31.0 Database, published by the U.S. Department of Labor, Employment and Training Administration. The database licence is CC BY 4.0. This module records its own mappings to the occupation identifiers. [Database](https://www.onetcenter.org/database.html) · [Licence](https://www.onetcenter.org/license_db.html)

## RACI rows owed

No typical RACI row is in the module. 12 typical RACI rows are owed, each in `owed-raci.csv` with its duty, roles, target process, source section, decision and what it waits for:

- 7 rest on 17 CFR 23.600 alone. They enter when 3 or more downstream companies disclose the same arrangement (ORG-S-2). 6 of them also wait on an interpretation or a held role type, as each row says: where the rule does not give a role the letter the row gives it, the row marks that letter as an interpretation (evidence class I).
- 4 rest on 29 CFR 1910.119 and name a process-safety process (ORG-S-7). The core now has each of them (batch B36: DSBP-P-000718, DSBP-P-000721, DSBP-P-000726 and DSBP-P-000728), so each row names its process, and linking the rows is owed to a follow-up batch; 1 of them also waits for the party module's contract employer.
- 1 rests on 49 CFR 195.2 and names control room management (ORG-S-7), now in the core as Manage Pipeline Control Room (DSBP-P-000737, batch B37) under Midstream & Logistics; its link is owed to the same follow-up batch.

The predecessor has 6 RACI queries. The batch runs 5 of them from the saved files on the new namespace, against a worked example of 3 rows. Separate checks cover a missing accountable role and invalid assignment targets. The live reference graph contains the role types. Add an organization's assignments to answer who holds a responsibility. Question 49 joins a deployed object to its design, the data product, the producing Core process and its accountable role. The [Technical Graph example](../B62-technical-graph/README.md#deployed-object-accountability) shows the deployment assertions it requires. Question 60's final part uses `q04a` once the typical rows land.

## Owed

The manifest's `owed` list names what the module still owes: the mapping of `ControlRelationship` to the situation of the OMG Commons Parties and Situations ontology, which decision 1 names, and a public source for the RACI pattern, such as ISA-95 or B2MML, neither opened in this batch, so the pattern and the control relationship keep 1.2's definitions and citations for now; the third part of question 60; the owed RACI rows; the held role types; the decision on `asOf`'s range `xsd:date` (check V8 passes on the module as written, as the Checks section says); and the CC BY 4.0 grant, which waits for the release (decision pack 2, H-4). Until then the module's rights statement is H-4's "Pre-release working copy. On release this module is licensed under CC BY 4.0." The companion modules also use this pre-release wording.

Follow-up batch: the processes of the 5 ORG-S-7 rows of `owed-raci.csv` are now in the core (DSBP-P-000718, DSBP-P-000721, DSBP-P-000726, DSBP-P-000728 and DSBP-P-000737), so their RACI links are owed, with the role-family placement of the process safety compliance auditor and the purchasing agent against the core's process safety and procurement processes. This batch adds neither.

## The maps

`migration/organization-term-map.csv` has 1,016 rows: 14 kept and 1,002 excluded. The kept rows are the 13 retained terms and the relabeled code list. The excluded rows are the 940 RACI rows, the 60 titles, `sourceRoleText` and the process map.

`migration/organization-files.csv` holds the module's 33 rows, in the columns, disposition values and kinds of the full files map's draft (wave 1): 14 migrate-generalized, 9 superseded, each with its successor, and 10 excluded: 3 company-only files and 7 files of release history, 1.2's cumulative change log and release 2.1.0, excluded by the owner's card HC-3 ("Exclude, note the predecessor"). The module's new change log opens with one line naming organization 2.2.0 and the map. Where its targets differ from the draft's:

- 1.2's builders, source tables, source Turtle files (`vocabulary.ttl`, `roles.ttl`, `shapes.ttl`) and tests are superseded by this batch's script, `role-types.csv`, module, shapes and test, where the draft migrated them to a `source/` folder;
- the 2 README files go to `ontology/organization/`, not `ontology/organization/source/`;
- the 5 Organization queries go to `regression/queries/` alongside the cross-module question 49;
- the release's shapes file becomes `organization-shapes.ttl`, as the lane's did;
- the 7 release-history files are `exclude` rows, where the draft has them `superseded` with no successor, which the stand-in's F-6 reads as an exclusion.

## Checks

Check V2's module mode takes the organization baseline (`MODULE_BASELINES` in `validation/dsbp_checks.py`). The module passes checks V1 to V7 and V9, and adds no failure to `check_taxonomy.py`. `asOf` keeps 1.2's range `xsd:date`, which is outside OWL 2's datatype map (the OWL 2 Structural Specification, Second Edition, 11 December 2012, section 4, https://www.w3.org/TR/owl2-syntax/#Datatype_Maps). The batch keeps the range, since it is 1.2's meaning and `check_taxonomy.py` asks each datatype property for exactly one concrete range. Batch B32 (DSBP-DEC-0107, SG-40) taught check V8 to read such a range as `rdfs:Literal` for the reasoner only, a weaker axiom that can miss a clash of date values but never reports a false one. So, where Java works, V8 runs on the module as written and finds nothing wrong, and it finds nothing wrong on a copy without that one range either. The decision on `asOf`'s range stays owed: whether that weaker reading settles it, or the range changes, is a separate decision (SG-49). `test_b31_organization_module.py` checks O-1 to O-12 of the module research, the naming rule (no term declared twice across the core, the lane module and this one, and no preferred, alternative or RDFS label shared among them), the role families, the passages and their hashes, the figures in this README, the decision row and BUILD-STATUS, and that each written file is what `build_candidate.py` writes, byte for byte (DSBP-DEC-0050). Each of these checks is shown failing on a broken copy, except the byte comparison, which compares two runs. B29's question 9 test runs only the lane's queries, which the lane's manifest lists, so question 60 in the shared query folder does not reach it.

## Skill gaps

SG-45 to SG-49 in `registers/skill-gaps.csv`. SG-44 is batch B40's, reserved for it while it was built in parallel on the core, so this batch's gaps start at SG-45. They are: which layer keeps a role's source text, evidence from a rule that binds a neighbouring industry, job postings as evidence, the Accountable-role question in a reference layer, and a date range that both the taxonomy check and an OWL 2 reasoner accept.

## Reviews

The independent reviewer's rounds are in `reviews/B31/` in the project files: round 1 and round 2 requested changes, and the quick checks of d9e1923 and bb4de46 approved the batch, as DSBP-DEC-0106 records. On integration, the quick check of a8276ad (`quick-integration.md`) requested one change, the skill-gap IDs of batches B30 and B32 in BUILD-STATUS, taken up with five smaller points in 6d1ea88, and the quick check of 8ce8cac (`quick-integration2.md`) approved it: "I agree with DSBP-DEC-0106 as integrated at 8ce8cac: the organization module's nine built files are byte-identical to a fresh run of `build_candidate.py`, the approved list names no excluded term and check V3 passes on it, check V8 passes on the module as written by DSBP-DEC-0107's reading with the decision on `asOf`'s range stated as owed, the skill gaps of batches B30, B31 and B32 carry their register IDs in every record, and the tests of B30, B31, B32 and B37, the validator's tests and `dsbp_graph.py check` pass." After 8ce8cac, only the rebase, the record of this review, the skill-gap count in BUILD-STATUS (48 rows to 49, with a test of it, c05cc21) and the frozen list's refresh after the rebase (f815925) changed. The quick check of c05cc21 and f815925 (Codex GPT 6.1 Sol, 2026-12-02, reviews/B31/quick3-codex.md in the project files) approved them with no findings: "I agree with DSBP-DEC-0106 as integrated at f815925: the supplied count correction, assertion, and reported freeze refresh are sound." After f815925, only the record of this review, in this row, the batch README and its test, the frozen list, and the merge of the base branch changed. PR review note (2026-12-02): the PR reviewer's seven findings were fixed in 2030ca7 (tests) and f628f02: three definitions (the risk management unit, the process hazard analysis team and the incident investigation team) are now worded within their quoted passages, the unit type name shape asks for the language tag "en", the definition-term check asks that each phrase's own content words be in its passage, SG-49 describes the check V8 runs, and the five owed ORG-S-7 RACI rows now name their processes, which are in the core, with their links owed to a follow-up batch. The quick check of 23f1d4a..f628f02 (reviews/B31/pr123-quick.md in the project files) asked for two smaller fixes, made in 2d57659 (tests) and 7be3f71. The quick check of f628f02..7ad74a3 (Codex GPT 6.1 Sol, 2026-12-02, reviews/B31/pr123-quick2.md in the project files) approved them with no findings: "I agree with DSBP-DEC-0106 as fixed at 7ad74a3: both new tests reject the old definitions restored in memory, in_order() correctly checks contiguous words and all 90 current rows pass, the README and dated review notes accurately describe 2030ca7, f628f02, 2d57659 and 7be3f71, and added text contains no person or login, hash followed by digits, or number directly before "held"." After 7ad74a3, the README's ORG-S-7 status row was corrected to name batch B36 alone (ca51aec), and the record of this review was added here, in the README and in its test.

## Left open

What the manifest's `owed` list names, the provisional module IRI and the module's 1.0.0 release, which is the owner's.

Under DSBP-DEC-0161, Organization cites Core's bibliography records for 17 CFR 23.600 and 29 CFR 1910.119. The Organization evidence tables record the dates and excerpts used for its role definitions.
