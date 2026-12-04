# B57 Order to Cash public evidence

B57 continues VS-3 on the frozen B34 value-stream build. DSBP-DEC-0137 through DSBP-DEC-0144 cover the Order to Cash stream, its stages, capabilities and processes. The builder updates definitions, scope notes and source annotations. The tests check that labels, identifiers, stages, relations, mappings and the two Q10 answers are conserved.

## Order and Fulfilment

| Term | Basis | Scope boundary |
|---|---|---|
| Stage and capability | Model interpretations informed by the six processes. | The applicable agreement and seller's controls determine the activities for a particular order. Forecasts are communicated by the buyer. |
| Capture and Validate Order | OASIS UBL 2.3 §§ 3.2.46 and 3.2.49 describe the buyer's order and the response. | A specific validation policy or credit check is outside the definition. |
| Allocate and Release Order | Model grouping. World Fuel Services' Refined Products General Terms and Conditions, p. 1, makes supply subject to applicable allocation programs. CHS's Branded Refined Fuels terms, p. 1, and CITGO's distributor agreement, § 8, give other operator examples. | Allocation depends on the applicable terms or program. Commercial release is a model term. Dispatch instructions, reservation and terminal permission are separate. |
| Change / Cancel Order | OASIS UBL 2.3 §§ 2.3.3.4.5–6 describe the buyer's order change and cancellation under the agreement. | The sources do not establish cutoffs, fees or a seller-initiated action. |
| Manage Fulfillment | Model grouping. OASIS UBL 2.3 §§ 2.3.5.1.1 and 2.3.5.1.3 and X12 945 support the despatch, receipt and quantity distinctions. | Coordinating fulfilment and reconciling quantities are in scope. Physical execution and exception remedies have separate decisions and owners. |
| Manage Returns | Model grouping. UNECE RETANN and RETINS D.11A § 1.1 distinguish announcing goods for return from the decision whether and how they are to be returned. | The sale terms must allow a return. Physical return and disposition remain with their accountable processes. |
| Track and Forecast Order | Model grouping. X12 869 and 870 support inquiry and reporting. X12 830 supports forecast exchange. UNECE DELFOR D.17A § 1.3.1 separates firm delivery dates and quantities from forecast requirements. | Keep order status and buyer-communicated forecasts distinct. No seller-side estimation method is established. |

The cited standards and operator terms were checked on 2026-12-04. The [source register](../../registers/sources.csv) records editions and dates. The [evidence ledger](order-and-fulfilment-passages.md) records the exact passages used for the definition review. The first OASIS forecasting lead pointed to its vendor-managed inventory introduction. The applicable forecasting passage is § 2.3.2.1.1. It leaves the seller's own forecast method open.

The release, revision of stage order, new links and placement of dispatch instructions are outside DSBP-DEC-0137. Return windows, refunds and freight terms have no general rule in this batch. APQC stays in the crosswalk.

## Master Data Management

DSBP-DEC-0138 applies the rewrite to the stage, capability and five processes. PARTIN and PRODAT identify party and product reference data. PRICAT describes catalogue pricing, discounts and tax fields. BPMN describes activities and flow. The model groups the maintenance of this data and these workflow definitions. The [evidence ledger](master-data-passages.md) gives the clauses and their scope.

## Billing and Receipt

DSBP-DEC-0139 applies the rewrite to the two stages and capabilities and their nine processes. The model distinguishes invoices from self-billed invoices, receipt of funds from remittance advice, and transaction-level reconciliation from the accounting close. Settlement in Receipt covers reconciliation of payment and settlement records with recorded receipts and receivable transactions. The [evidence ledger](billing-and-receipt-passages.md) gives the applicable standards and the limited scope of individual agreements, procedures and payment rails.

## Collection

DSBP-DEC-0140 applies the seven definitions and scope notes. The model groups analysis of receivables by age, goal-setting, follow-up, terms to resolve an overdue balance, and referral for legal action. The [evidence ledger](collection-passages.md) gives the scoped agency, regulatory and trade association examples.

## Dispute and Close

DSBP-DEC-0141 applies thirteen definitions and scope notes. Dispute validates claims and deductions, instructs authorized billing and plans corrective action for substantiated issues. Close groups revenue and credit-loss accounting with receivables and tax reconciliation. The [evidence ledger](dispute-and-close-passages.md) records the scope of each standard and example.

## Quote and Sale and Credit and Risk

DSBP-DEC-0142 applies sixteen definitions and scope notes. Financing stays conditional on the commercial offering. A credit classification can be reviewed where policy provides for it. Restoring credit eligibility requires approval. The [evidence ledger](commercial-and-credit-passages.md) ties public passages to the parts of the definitions they support.

## Order to Cash stream

DSBP-DEC-0143, as amended by DSBP-DEC-0144, applies the stream definition, scope, trigger and outcome. The [stream evidence ledger](order-to-cash-passages.md) records why one transaction trigger is insufficient. The tests pin all 65 reviewed terms, verify their public provenance and conserve the existing topology and both Q10 answers.

The [term decision ledger](definitions.csv) records the approved wording, scope and source attribution for all 65 terms. For the public sources behind each stage, use the separate passage ledgers linked above. The tests pin definitions independently and compare the written scope notes and provenance with the approved ledger.
