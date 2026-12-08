# Energy statistics reporting boundaries

DSBP-DEC-0315 retains File Energy Statistics Reports as a Level 2 Finance process. It widens the facility and operator scope using the approved EIA instructions. The reporting program sets the population, period, cutoff and due date. Operators and accounting functions supply figures under their assigned responsibilities. [Finance evidence](../../research/module-coverage-review.md#finance-settlement-and-inventory-reporting)

Q105 checks pipeline fill and stocks on EIA-812, separate terminal stocks on EIA-815, and the annual plant-operation fuel and feedstock data on EIA-819. Reconciliation to operating records is an accounting practice. The filing remains separate from trade settlement, payment authorization and financial recognition.

The scenario uses one operator for a pipeline and terminal and a third-party owner for terminal stock. The question must return the terminal record only for EIA-815. It also rejects a monthly period on the annual plant inputs and leaves a site with unassessed applicability unclassified. The test removes the terminal citation to check that the expected answer fails. The current Core test checks the revised Finance definition and operator inputs. B40 retains its historical tests. [Question](../../regression/queries/q105-energy-reporting-scope.rq) · [Expected answers](../../regression/answers/q105-energy-reporting-scope.csv)

The B183 replay checks its reviewed snapshot. B184 checks the working Core and migration outputs. [B184](../B184-core-relationship-bibliography/README.md)
