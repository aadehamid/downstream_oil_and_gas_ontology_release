# Historical process proposal trace

The source packets remain at their original paths in the protected 1.2 commit. The migration ledger records the Markdown text and its HTML rendering separately. The current workflow uses the neutral Core and its migration map. This trace records where the decisions took effect and where later decisions changed their scope. Final exclusions await the release owner's approval.

| Predecessor proposal | Scope and disposition in the reference |
|---|---|
| P02 Refining identifiers | The old notations RF 1 and RF 1.2 trace to Refining (DSBP-P-000684) and Refinery Asset Reliability and Turnaround Coordination (DSBP-P-000688). The five turnaround children trace to DSBP-P-000703 through DSBP-P-000707. The former RF 1.1 process was excluded after its work moved under DSBP-DEC-0027. The neutral Core uses its own identifiers. [Core process map](core-process-map.csv) |
| P03 Inter-refinery transfers | Movement loss and gain reconciliation remains in DSBP-P-000114. Quality for transferred intermediates used as refinery feed remains in DSBP-P-000360. The Core's transfer scope records the wider steps from physical distribution scheduling through settlement. [Core process map](core-process-map.csv) · [Core graph](../ontology/core/core.ttl) |
| P04 Renewable feedstock evidence | The feedstock evidence control traces to DSBP-P-000365. The reference moves it under DSBP-P-000864 according to DSBP-DEC-0129. The predecessor had parked renewable fuel production. B49 broadens production coverage on later industry evidence and records how the credit lifecycle remains linked. [Core process map](core-process-map.csv) · [Renewable fuel decisions and sources](../batches/B49-renewable-fuels/README.md) |
| P12 Shared process names | The twenty-five affected identities each have a Core migration row. The neutral Core carries the retained steps under their applicable names and excludes the two steps for the company system. The names and identity dispositions are in the Core graph and map. [Core process map](core-process-map.csv) · [Core graph](../ontology/core/core.ttl) |

The customer-lifecycle and customer-system proposals still need a disposition. Their historical decisions include company bindings as well as process design.
