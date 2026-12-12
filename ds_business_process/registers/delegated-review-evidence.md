# Delegated review evidence

The decision register holds the decisions. These excerpts preserve the relevant review verdicts. Retrieve the two historical snapshots and full reports from the private delegated-review archive for the 1.0 acceptance review.

The file `review-snapshots.bundle` has SHA-256 `edd845b01006cdc434575fc565cf27eceb662c1b170d51ef0d0772855dbe8a51`. Use a checkout that contains prerequisite commit `44dd9ad9aefad1f334542399caa4597d730885f3` to verify the bundle, then fetch its `placement-review` and `strategy-review` refs. The archive includes `placement-review.txt`, `strategy-review.txt` and a checksum list. The historical snapshot refs live in that archive. The release repository carries their integrated evidence and decision records below.

## Seven inherited placements

The delegated reviewer examined snapshot `32f2b63b0b6827e95c0b529e3911c16a78d03943`. The reviewer wrote, “Every ID, label, level and parent matches the card exactly.” The seven individual verdicts were **APPROVE** for DSBP-P-000676, 000677, 000679, 000680, 000684, 000687 and 000632. [Decision DSBP-DEC-0292](decision-register.md) · [Evidence by process](../research/peer-hierarchy-evidence.csv)

The same report returned **FIX** on the implementation. It identified the stale Enabling Functions definition, the missing B161 tests and the Core replay mismatch. The placement approval did not adopt the stale description. [Root definition corrections](../batches/B163-root-definitions/README.md) · [External Affairs replay](../batches/B161-external-affairs/README.md)

## Strategic opportunity evaluation

The delegated review of snapshot `01ecf3584b4f6d6b3ccbc8158990f1f091762e0f` returned **READY** for the submitted evidence and approved the exact process scope. The reviewer wrote, “add one new Level 2 process, "Evaluate Strategic Business Opportunities", as a sibling of Develop Strategic Business Plan (DSBP-P-000144) under Strategy & Business Development (DSBP-P-000710), with the parent and strategic-plan scope notes as written in "Candidate process boundaries"”. [Decision DSBP-DEC-0294](decision-register.md) · [Reviewed scope and evidence](../research/module-coverage-review.md#enterprise-strategy-and-business-opportunities)

The reviewer checked the activity distinction in original issuer material from Shell, Phillips 66 and Valero. The local hierarchy follows the delegated placement decision. The assigned authorities retain commitment approval and transaction execution. [Implementation and placement check](../batches/B164-strategic-opportunities/README.md)

## Four process placements

The delegated reviewer of `6a21245e` independently confirmed four exact placements under DSBP-DEC-0104. The review gave **APPROVE** in each case. DSBP-DEC-0298 records the confirmation. [Decision register](decision-register.md) · [Evidence by process](../research/peer-hierarchy-evidence.csv)

| Process | Confirmed parent | Activity evidence and limit |
| --- | --- | --- |
| Refinery Production Planning and Scheduling (DSBP-P-000213), Level 2 | Refining (DSBP-P-000684) | Engen, KNPC and Petrobras distinguish plan targets from executable schedules. The placement follows DSBP-DEC-0022. DSBP-DEC-0299 records the later definition and utility boundary decision. |
| Marketing (DSBP-P-000399), Level 2 | Commercial & Marketing (DSBP-P-000001) | Suncor, Murphy USA, ARKO and Sunoco cover several routes to market. DSBP-DEC-0219 records the placement. DSBP-DEC-0221 moves technical development to a separate branch. |
| New Product & Service Development (DSBP-P-000492), Level 1 | Downstream Operations (DSBP-P-000676) | Shell, Chevron Oronite, TotalEnergies and bp corroborate development activities distinct from designing a commercial offer. DSBP-DEC-0221 and its amendments provide the placement. |
| Manage Suppliers and Contractors (DSBP-P-000823), Level 2 | Procurement & Supply Chain (Goods and Services) (DSBP-P-000686) | Valero, Shell, bp and OSHA evidence distinguishes supplier review from assigned site responsibilities. DSBP-DEC-0220 and DSBP-DEC-0224 keep those boundaries. |

These are confirmations of names and hierarchy. The independent review also flagged the historical archive and build-status findings, which the corresponding records address.

## Eight Level 2 placements

The delegated review of `8b6c525f` verified each label, parent and level and returned **APPROVE** for all eight placements. Its separate implementation finding on the predecessor description count was addressed in `eebf2bd7`. The eight confirmations retain earlier group decisions. [Decision DSBP-DEC-0307](decision-register.md) · [Public evidence and decision links by process](../research/peer-hierarchy-evidence.csv)

| Process | Confirmed parent | Boundary checked |
| --- | --- | --- |
| Pipeline Transportation Services (DSBP-P-000690) | Midstream & Logistics (DSBP-P-000682) | Pipeline carriage is distinct from shipper nominations and capacity booking. |
| Marine Transportation Services (DSBP-P-000697) | Midstream & Logistics (DSBP-P-000682) | Vessel carriage is distinct from marine-terminal operations and shipper chartering. |
| Storage Services (DSBP-P-000700) | Midstream & Logistics (DSBP-P-000682) | Physical storage is distinct from contracted capacity, throughput charges and ownership. |
| Visioning And Implementation Planning (DSBP-P-000493) | New Product & Service Development (DSBP-P-000492) | Innovation priorities and plans inform later feasibility and approval. |
| Concept & Feasibility Study (DSBP-P-000497) | New Product & Service Development (DSBP-P-000492) | Feasibility evaluates a concept and keeps approval with the assigned authority. |
| Manage Licensing & IP (DSBP-P-000505) | New Product & Service Development (DSBP-P-000492) | The branch handles business-side licensing and stewardship. Legal retains filings, legal decisions and enforcement. |
| Lifecycle Management (DSBP-P-000512) | New Product & Service Development (DSBP-P-000492) | The branch assesses existing offerings and recommends changes, including retirement. Approval stays with the assigned authority. |
| R&D Collaboration (DSBP-P-000517) | New Product & Service Development (DSBP-P-000492) | Joint research is distinct from acquisition of technology or routine supplier services. |

## Business Process Excellence coverage

The delegated review of `4e5a3e35` returned **APPROVE** for readiness for the owner's coverage-table review under DSBP-DEC-0104. It closed the Repsol source title and scope finding and confirmed the conclusion rests on traceable evidence. The prior round ran Q87 and checked the two approved children and the specialist boundaries. The area remains open pending the owner's ruling on the coverage table. [Sources and cases](../research/module-coverage-review.md#coverage-review-for-business-process-excellence) · [Coverage register](coverage.md)

## Regional planning and System structure

The follow-up review of `ee3e6e4f` returned **READY** for coverage review of the regional planning outputs. The evidence supports testing different outputs for network optimization, refinery planning, site scheduling and product movements. Approval authority and standalone-refinery evidence remain open. [Sources and cases](../research/module-coverage-review.md#planning-outputs-and-approval-authority)

The review of `4dcde7d7` returned **READY** for the System evidence assessment at its stated limits. The NIST inventory outcome supports the context for the local system kind list. The glossary supports the software meaning of Application. ArchiMate supplies comparisons for ability and serving. Term-level citation and local design decisions are still open, including the source for Office tool. Tests confirmed one kind per deployment and that capability use stays on the linked process. [System evidence assessment](../ontology/system/README.md#structural-evidence-under-review)
