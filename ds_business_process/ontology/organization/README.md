# Organization module

The Organization module defines organization role types and the terms for assigning responsibility to a Core process. A responsibility assignment names the process, the role and a RACI level: Responsible, Accountable, Consulted or Informed. A role type describes a function that an organization can use in its own design.

Accountable means that a role answers for the process outcome. The applicable procedure establishes who signs off. A control record names the controlling and controlled entities, the source and the date the source describes. It includes an ownership share when the source supports that share for those entities and that date. [Organization evidence and decisions](../../batches/B186-organization-evidence/README.md)

The reference graph lists the role types and their public sources. The candidate records typical process assignments as [outstanding](../../batches/B31-organization-module/owed-raci.csv). Until those assignments land, use the role type query to inspect coverage. Use a company's own assignment graph to answer who is accountable in that company. Load it with Organization and Core.

## Responsibility queries

| Query | Result |
|---|---|
| [Question 3a](../../regression/queries/q03a-raci.rq) | Lists the recorded role and level for each assignment. |
| [Question 3b](../../regression/queries/q03b-assignments-resolve.rq) | Finds assignments whose process or named role cannot be resolved, or that point to a structural anchor. |
| [Question 4a](../../regression/queries/q04a-no-accountable.rq) | Lists live Core processes without an accountable assignment. |
| [Question 4b](../../regression/queries/q04b-raci-has-accountable.rq) | Finds records with at least one assignment but no accountable role. |
| [Question 5](../../regression/queries/q05-roles.rq) | Lists the roles recorded for each process. |

## Files and checks

| File | Use |
|---|---|
| [organization.ttl](organization.ttl) | Read the role types, control relationships and responsibility assignment terms. |
| [organization-shapes.ttl](organization-shapes.ttl) | Validate records with Core loaded. |
| [manifest.json](manifest.json) | Check dependencies, questions and pending decisions. |
| [Organization migration batch](../../batches/B31-organization-module/README.md) | Trace the generalized roles, evidence and worked RACI tests. |

[Question 60a](../../regression/queries/q60a-role-types.rq) returns each retained role type and its supporting source, plus an O*NET match where one is recorded.
