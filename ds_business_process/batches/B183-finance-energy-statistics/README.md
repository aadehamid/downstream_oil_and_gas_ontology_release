# Energy statistics reporting boundaries

DSBP-DEC-0315 retains File Energy Statistics Reports as a Level 2 Finance process. It widens the facility and operator scope using the approved EIA instructions. The reporting program sets the population, period, cutoff and due date. Operators and accounting functions supply figures under their assigned responsibilities. [Finance evidence](../../research/module-coverage-review.md#finance-settlement-and-inventory-reporting)

Q105 checks pipeline fill and stocks on EIA-812, separate terminal stocks on EIA-815, and the annual plant-operation fuel and feedstock data on EIA-819. Reconciliation to operating records is an accounting practice. The filing remains separate from trade settlement, payment authorization and financial recognition.

The scenario uses one operator for a pipeline and terminal and a third-party owner for terminal stock. The question must return the terminal record only for EIA-815. It also rejects a monthly period on the annual plant inputs and leaves a site with unassessed applicability unclassified. The test removes the terminal citation to check that the expected answer fails. The current Core test checks the revised Finance definition and operator inputs. B40 retains its historical tests. [Question](../../regression/queries/q105-energy-reporting-scope.rq) · [Expected answers](../../regression/answers/q105-energy-reporting-scope.csv)

The B183 replay checks its reviewed snapshot. B184 checks the working Core and migration outputs. [B184](../B184-core-relationship-bibliography/README.md)

## Operator returns in Canada and the United Kingdom

Current Canadian and UK instructions support the existing activity scope. Statistics Canada's Monthly Refined Petroleum Products instructions name refinery, upgrader and terminal operators. They identify the reporting establishment and require the return within ten calendar days after the report month. The instructions distinguish physical receipt, stocks held at the establishment, blending and reclassification. Use the applicable survey assignment to establish which facilities a return covers. [Statistics Canada instructions](https://www.statcan.gc.ca/en/statistical-programs/document/2150_D3_V17)

The UK Downstream Oil Reporting System collects monthly company returns. The detailed form covers refiners and major importers. The methodology lists source functions separately for refinery production, imports and exports, stocks, and final deliveries. It identifies potential double counting when multiple companies report the same shipment. Page 12 distinguishes the government's submission to the IEA. Preserve the company return and government submission as separate obligations. [DESNZ methodology, pp. 1–2, 4–5 and 12](https://assets.publishing.service.gov.uk/media/68875ac5b0e1dfe5b5f0e445/Oil___oil_products_methodology_note.pdf)

Perplexity identified both original documents. Their instructions support the population and period boundary in the process definition. The local Finance placement follows the recorded decisions. The current hierarchy and Q105 case retain their existing scope.
