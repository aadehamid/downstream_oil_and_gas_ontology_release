# Batch B31: the organization module

This batch brings 1.2's organization module across to the new namespace, through the ontology skill's `references/new-module.md`. It is the second module after the core, after the lane module (batch B29).

Status: applied as a candidate, DSBP-DEC-0106 (proposed, delegated under DSBP-DEC-0040, pending the independent review). There is no release: the module's 1.0.0 waits for the owner's approval (`new-module.md`, rule 4). `build_candidate.py` writes the module, its shapes, manifest and change log under `../../ontology/organization/`, the module's map, its approved list and its files map under `../../migration/`, and competency question 60's query and answer under `../../regression/`.

## Who decided the split

The stand-in decides the reference/company split of each module in the owner's place (the owner's delegation of 2026-12-01, widened by the owner's card of 2026-12-02, 00:42 UTC; the build thread records it in the register). For this module that is decision pack 1, decision 1, and decision pack 2, ORG-S-1 to ORG-S-9 (`stand-in/decision-pack-1.md` and `stand-in/decision-pack-2.md` in the project files). In short, the reference layer, which any downstream company can reuse, keeps the pattern: how a role is given a responsibility on a process, and how one legal entity controls another. A company's own job titles, positions and RACI rows (who is Responsible, Accountable, Consulted or Informed for each process) go to its company layer.

| Decision | What it says | What this batch does |
|---|---|---|
| ORG-S-1 | The source's own wording of a role is company data | `sourceRoleText` and its shape leave |
| ORG-S-2 | 17 CFR 23.600, a CFTC rule for swap dealers, may define terms but not typical duties | 7 terms rest on it, each with a scope note saying whom the rule binds; its 7 RACI rows are owed until 3 or more downstream companies disclose them |
| ORG-S-3 | Role types resting on job postings wait until the postings are archived | commercial scheduler and refinery planner are held |
| ORG-S-7 | The core gains process-safety processes in a separate batch; the organization module builds the role and unit types now | 3 types from 29 CFR 1910.119 are built; their 5 RACI rows are owed until those processes exist |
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

No definition, notation or range changes. The code list's label changes from "RACI level" to "RACI levels", because the property `raciLevel` has the label "RACI level" and one name has one meaning. The citations that named 1.2's working files (its ontology playbook and its process map) name them in words, each date kept.

What leaves:

- the property `sourceRoleText` (ORG-S-1);
- 1.2's 60 company role titles: each map row names the title's generic successor, a role type of this batch, a held one, or "none found" (`role-successors.csv`);
- 1.2's 940 RACI rows: every one is on a process the core's process map excludes, and each map row names that process;
- 1.2's internal process map, which the titles and rows cited;
- the title "MPC Organization Module", which becomes "Downstream Oil and Gas Business Process Ontology: Organization". The module's own IRI becomes `https://w3id.org/ds-bp/ontology/modules/organization`, provisional in the manifest until the release batch settles it with the core's own IRI.

## What is added

The batch adds 17 role types and 4 unit types. A role type is the kind of role a person can take, such as trader; it is an `org:Role` of the W3C Organization Ontology (2014). A company's own position, such as its head trader for a region, is an `org:Post` in its company layer. A unit type is a kind of organizational unit a regulation names, such as a process hazard analysis team, used to classify a company's own units. Each sits in its code list (`dsbp:RoleTypes` or `dsbp:OrganizationalUnitTypes`) with one label, one definition, its local path as notation (DSBP-DEC-0100's rule) and a tier 1 public source. Where O*NET, the U.S. Department of Labor's occupational standard, has the occupation, the role type has a `skos:closeMatch` to it: close, not exact, since O*NET describes a U.S. occupation and the role type a role in a company.

There are 9 role families, one for each area of the core that has a role type in it. A family is a `skos:Collection` named after its area, such as "Refining roles", with the area as `dcterms:subject`. The governing body, senior management, data owner and data steward work across the company and sit in no family.

8 role types are held, and stay out of the module until their evidence is in.

The full list, from `role-types.csv`:

| ID | Kind | Label | Status | Source | Family, or why it is held |
|---|---|---|---|---|---|
| R01 | role type | governing body | built | 17 CFR 23.600 | none: enterprise-wide |
| R02 | role type | senior management | built | 17 CFR 23.600 | none: enterprise-wide |
| R03 | role type | chief compliance officer | built | 17 CFR 3.3, O*NET 11-9199.02 | legal and external affairs |
| R04 | role type | internal auditor | built | 17 CFR 23.600, O*NET 13-2011.00 | enterprise risk management |
| R05 | role type | trader | built | 17 CFR 23.600 | commercial and marketing |
| R06 | role type | credit analyst | built | O*NET 13-2041.00, 17 CFR 23.600 | finance |
| R07 | role type | commercial scheduler | held | none yet | held by stand-in decision ORG-S-3: rests on job-posting snippets for 3 companies; enters when each posting is opened in full and archived |
| R08 | role type | refinery planner | held | none yet | held by stand-in decision ORG-S-3: rests on job-posting snippets for 5 companies; enters when each posting is opened in full and archived |
| R09 | role type | refinery operator | built | O*NET 51-8093.00 | refining |
| R10 | role type | pipeline controller | built | 49 CFR 195.2 | midstream and logistics |
| R11 | role type | process safety compliance auditor | built | 29 CFR 1910.119 | environment health and safety |
| R12 | role type | data owner | built | UK GDS data ownership model | none: enterprise-wide |
| R13 | role type | data steward | built | UK GDS data ownership model | none: enterprise-wide |
| R14 | role type | data custodian | built | UK GDS data ownership model | information technology |
| R15 | role type | head of finance | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R16 | role type | head of legal | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R17 | role type | head of refining | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R18 | role type | head of commercial, supply and trading | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R19 | role type | head of logistics | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R20 | role type | head of human resources | held | none yet | held: rests on the project's record of 10-K executive lists, not re-opened in this batch; enters when 3 or more companies' lists are quoted from the filings |
| R21 | role type | purchasing agent | built | O*NET 13-1023.00 | procurement and supply chain |
| R22 | role type | logistics analyst | built | O*NET 13-1081.02 | midstream and logistics |
| R23 | role type | laboratory chemist | built | O*NET 19-2031.00 | refining |
| R24 | role type | tank car, truck and ship loader | built | O*NET 53-7121.00 | midstream and logistics |
| R25 | role type | compliance officer | built | O*NET 13-1041.00 | legal and external affairs |
| U01 | unit type | business trading unit | built | 17 CFR 23.600 | (unit types have no family) |
| U02 | unit type | risk management unit | built | 17 CFR 23.600 | (unit types have no family) |
| U03 | unit type | process hazard analysis team | built | 29 CFR 1910.119 | (unit types have no family) |
| U04 | unit type | incident investigation team | built | 29 CFR 1910.119 | (unit types have no family) |

## Evidence

Each term rests on the passages of its source, copied word for word into `quotes.csv` from a page read on 2026-12-02, with how it was read. That is 38 passages from 15 sources: the eCFR pages of 17 CFR 23.600, 17 CFR 3.3, 29 CFR 1910.119 and 49 CFR 195.2, the GOV.UK page of the data ownership model, 9 O*NET occupation pages, and the W3C Organization Ontology for the two code lists and the unit type class. `definition-terms.csv` splits each definition into its phrases and checks each phrase's key words against the passage it rests on. The eCFR pages' dates come from eCFR's versions of each title, as `ecfr-version-dates` asks. ISO's online browsing platform was not used.

## RACI rows owed

No typical RACI row is in the module. 12 typical RACI rows are owed, each in `owed-raci.csv` with its duty, roles, target process, source passage, decision and what it waits for:

- 7 rest on 17 CFR 23.600 alone. They enter when 3 or more downstream companies disclose the same arrangement (ORG-S-2).
- 5 rest on 29 CFR 1910.119 and name a process-safety process the core does not have yet. They enter when the separate core batch adds those processes (ORG-S-7).

1.2's six RACI queries move to the new prefix in the files map, but this batch does not write them: with no rows they would answer nothing, and check V9 fails a question with an empty answer. The batch test runs five of them, on the new prefix, against a worked example of three rows, and shows that 1.2's own prefixes find nothing in the new graph. The sixth, question 49, also reads the technical modules.

## The maps

`migration/organization-term-map.csv` has 1,016 rows: 14 kept and 1,002 excluded. The kept rows are the 13 retained terms and the relabeled code list. The excluded rows are the 940 RACI rows, the 60 titles, `sourceRoleText` and the process map.

`migration/organization-files.csv` holds the module's 33 rows, in the columns, disposition values and kinds of the full files map's draft (wave 1): 14 migrate-generalized, 16 superseded and 3 excluded. 1.2's release history, its cumulative change log and release 2.1.0, is excluded by the owner's card HC-3 ("Exclude, note the predecessor"), and the module's new change log opens with one line naming organization 2.2.0 and the map. Where its targets differ from the draft's: 1.2's builders, source tables and tests are superseded by this batch's script, `role-types.csv` and test, where the draft migrated them to a `source/` folder; the RACI queries are owed, as above.

## Checks

Check V2's module mode takes the organization baseline (`MODULE_BASELINES` in `validation/dsbp_checks.py`). The module passes checks V1 to V9, with V8 skipped where Java is missing, and adds no failure to `check_taxonomy.py`. `test_b31_organization_module.py` checks O-1 to O-12 of the module research, the naming rule (no term declared twice across the core, the lane module and this one, and no label shared), the role families, the figures in this README, the decision row and BUILD-STATUS, and that each written file is what `build_candidate.py` writes, byte for byte (DSBP-DEC-0050). Each test that can fail is shown failing on a broken copy.

## Skill gaps

SG-37 to SG-40 in `registers/skill-gaps.csv`: which layer keeps a role's source text, evidence from a rule that binds a neighbouring industry, job postings as evidence, and the Accountable-role question in a reference layer.

## Left open

The typical RACI rows owed, the held role types, the provisional module IRI and the module's 1.0.0 release, which is the owner's.
