# Supplier invoices and payments

Finance covers customer invoicing, receivables, financial planning, reporting, Treasury and tax. Operational Accounting covers customer revenue and receivables. Procurement records purchase orders, goods receipts and service confirmations. DSBP-DEC-0295 adds Process Supplier Invoices and Payments (DSBP-P-000906) under Finance.

The process is a Level 2 child of Finance. APQC Downstream Petroleum 7.2.2 distinguishes 9.6.1 Process accounts payable from 9.3 Perform general accounting and reporting. The original Combined worksheet has accounts payable at row 1473. Rows 1474, 1476, 1477, 1480 and 1481 distinguish the order and vendor master check, invoice review, payment approval, exceptions and payment. The local grouping follows that activity boundary. [Pinned edition and its attribution](../../foundations/survey-register.md#reference-framework)

## Proposed scope

**Process Supplier Invoices and Payments.** Validate and record supplier invoices and credits, including self-billed documents where used. Resolve or refer exceptions. Obtain required payment authorization and process amounts due under applicable terms and controls.

Match invoices to the order and receipt or service confirmation where the applicable procedure calls for those records. Apply the supported invoice route when a purchase reference is absent. Purchase order changes, physical receipt and service confirmation stay with the relevant procurement processes. Treasury manages cash, liquidity and banking. Trade settlement stays with the commercial processes that settle trades. Bank execution and payment approval follow assigned authorities.

Update Finance's definition to include processing supplier invoices, credits and payments. Add a scope note to Finance naming the new child. Add reciprocal scope notes to Issue and Maintain Purchase Orders and Receive Goods and Confirm Services. Their outputs can supply evidence to payable processing where the applicable procedure uses them.

## Source evidence

| Publisher and location | Observed practice and limit |
| --- | --- |
| Shell, General terms & conditions for the purchase of goods and services, US version, 2 January 2026, clauses 10–14 | Clause 11.1 requires that Shell can “reasonably verify the legitimacy or accuracy of the invoice” and that the supplier supplies required supporting documentation. Clause 14.1 allows withholding of the disputed part. The terms describe a purchase-order channel and give no common matching algorithm. [Original terms](https://www.shell.com/business-customers/powering-progress-in-supply-chain/purchase-order-general-t-s-and-c-s/_jcr_content/root/main/section/simple_527886378/link_list_1194403900_206307521/links/item0.stream/1766738601010/cd13e420cacd7cc839acf689aaaac83769c241f7/usa-january-second-2026-po-form-complete.pdf) |
| Chevron Australia Downstream Fuels, DSC 100, section 2 | The company pays each undisputed invoice within 30 days unless the order states otherwise. Paying a disputed invoice can preserve the right to resolve the disputed amount later. This is a contract rule for the named purchaser. [Original terms](https://www-eproc.chevron.com/Public/GDS%20Documents/Chevron%20Australia%20Downstream%20Fuels%20Pty%20Ltd%20%E2%80%93%20Purchase%20Order%20Terms%20and%20Conditions.pdf) |
| ExxonMobil, Invoice channels and requirements, Minimum invoice requirements and Vendor frequently asked questions | Under evaluated receipt settlement, an invoice is created “as soon as the Goods Receipt / Service Acceptance is booked.” Its published instructions also call for a company contact when no purchase reference is present. The credit guidance asks for a negative balance and reference to the original debit and purchase order. These are examples for the applicable channel. They give no universal matching procedure. [Original supplier page](https://origin-corporate.exxonmobil.com/procurement/exxonmobil-for-suppliers/payables) |
| Marathon Petroleum, goods and services terms revised 18 March 2022, section 8 | The buyer pays undisputed invoices after receipt of a correct invoice by its accounts payable department. For services entered in its cost control system, the buyer's approved timesheets form the basis for electronic payment and count as an invoice. The procedure allows the supplier to substantiate, modify or withdraw a disputed charge. The timesheet route applies to the specified system. [Original terms](https://www.mpcsupplierrelations.com/content/documents/about_marathon/GP/TermsandConditions_Eff_03_18_2022.pdf) |

The 8 December 2026 Perplexity app review said “APPROVE, with a self-billing clarification”. It supported one Finance child and recommended expressly including self-billed documents. The native app displayed no request identifier. The project checked the clauses and passages above in supplier originals and read the original APQC workbook independently.

## Expected results

| Scenario | Process that owns the next action |
| --- | --- |
| A supplier disputes an order price before delivery. | Issue and Maintain Purchase Orders refers an authorized change if needed. |
| The buyer receives only part of an order. | Receive Goods and Confirm Services records what arrived and the discrepancy. |
| The applicable rules require invoice matching. | Process Supplier Invoices and Payments uses the approved order and receiving records, and resolves or refers discrepancies. |
| The buyer creates a payables document from a booked service confirmation. | Process Supplier Invoices and Payments recognizes the self-billed document after the applicable service control. |
| A supplier issues a credit or the buyer disputes part of its invoice. | Process Supplier Invoices and Payments applies the credit or dispute procedure. |
| A trader settles an approved commodity trade. | The trading settlement process retains the settlement activity. |
| Treasury manages cash reserves and banking facilities. | Manage Treasury, Liquidity and Debt retains those responsibilities. |

The delegated review of `2bcade87` approved the exact candidate under DSBP-DEC-0104. Q94 verifies the seven Finance children in the packaged preview. Read the scope cases above with the [Procurement and Finance handoff evidence](../../research/module-coverage-review.md#reviewed-procurement-and-finance-handoff).
