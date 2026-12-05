# Organization module

The Organization module defines organization role types and the terms for assigning responsibility to a Core process. A responsibility assignment names the process, the role and a RACI level: Responsible, Accountable, Consulted or Informed. A role type describes a function that an organization can use in its own design.

The reference graph lists the role types and their public sources. The candidate records typical process assignments as [outstanding](../../batches/B31-organization-module/owed-raci.csv). Until those assignments land, use the role type query to inspect coverage. Use a company's own assignment graph to answer who is accountable in that company.

## Files and checks

| File | Use |
|---|---|
| [organization.ttl](organization.ttl) | Read the role types, control relationships and responsibility assignment terms. |
| [organization-shapes.ttl](organization-shapes.ttl) | Validate records with Core loaded. |
| [manifest.json](manifest.json) | Check dependencies, questions and pending decisions. |
| [Organization migration batch](../../batches/B31-organization-module/README.md) | Trace the generalized roles, evidence and worked RACI tests. |

[Question 60a](../../regression/queries/q60a-role-types.rq) returns each retained role type and its supporting source, plus an O*NET match where one is recorded.
