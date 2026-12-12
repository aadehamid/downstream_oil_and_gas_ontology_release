# Lane module

The Lane module classifies selected commercial processes by the office function that performs the work. It defines four lanes: Front Office, Middle Office, Operations and Back Office. A process can carry at most one office lane. An unassigned process has no placement in this module.

## Files and checks

| File | Use |
|---|---|
| [lane.ttl](lane.ttl) | Read the lane definitions and placements. Follow each process IRI into Core. |
| [lane-shapes.ttl](lane-shapes.ttl) | Validate the lane codes and process placements with Core loaded. |
| [manifest.json](manifest.json) | Find the dependency and competency queries. |
| [Lane migration batch](../../batches/B29-lane-module/README.md) | Trace the placements, evidence and build inputs from the predecessor. |

[Question 9a](../../regression/queries/q09a-lane-processes.rq) lists the placed processes by lane. [Question 9b](../../regression/queries/q09b-thin-lanes.rq) counts placements in each lane, with the smallest counts first.
