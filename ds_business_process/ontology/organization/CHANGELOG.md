Predecessor: organization 2.2.0 of KPI Store 1.2; `migration/organization-term-map.csv` pairs each of its terms with its new IRI or the reason it left.

# Change log: Downstream Oil and Gas Business Process Ontology: Organization

## 1.0.0 (release candidate, not released)

- Batch B31 (DSBP-DEC-0106): the RACI pattern, the RACI levels and the control relationship move to `https://w3id.org/ds-bp/ontology/`; the RACI list is relabeled "RACI levels"; sourceRoleText leaves (ORG-S-1).
- 1.2's company role titles and RACI rows leave for the company layer; role types and organizational unit types, each from a public occupational standard, a regulation or government guidance, and role families on the core's areas are added.
- No typical RACI row yet: the rows owed are listed in batch B31's `owed-raci.csv` (ORG-S-2, ORG-S-7).
- Reuse the Core bibliography for two federal regulations (DSBP-DEC-0161).
- Use O*NET occupation identifiers for all eight role matches and keep the reports as evidence (DSBP-DEC-0288).
