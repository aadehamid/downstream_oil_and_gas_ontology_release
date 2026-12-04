# Order to Cash evidence

DSBP-DEC-0143 approves a model interpretation. It groups the seller's Order to Cash work. A transaction can start a quotation or an ordering exchange. Reference data, credit policy and period close can support several transactions. The applicable agreements and accounting rules determine which activities apply.

| Claim | Evidence and scope |
|---|---|
| Reference data | UNECE PARTIN, PRODAT and PRICAT support identity, product, price, discount and tax information. The model groups its maintenance. |
| Commercial exchanges | OASIS UBL 2.3 §§ 2.3.3.3–4, 2.3.5.1 and 2.3.7.1 distinguish quotation, ordering, fulfilment and invoice exchange, including self-billing. |
| Payment and application | The FedNow flow illustrates funds becoming available separately from notification. The SUNY procedure illustrates posting and resolving unmatched payments. |
| Credit, Collection and Dispute | NACM guidance illustrates credit policy. GSA rules illustrate authorized collection actions in their jurisdiction. UNECE COMDIS and X12 812 evidence dispute and adjustment exchanges. |
| Period accounting | AASB 15 and AASB 9 illustrate revenue and credit loss accounting in one framework. California and HMRC guidance illustrate receivables subledger reconciliation and VAT reporting reconciliation. |

The [batch evidence tables](README.md) identify the source records, accepted distinctions and holds for the individual stages.

## Public counterexample to a single order trigger

The GCE and ExxonMobil renewable diesel agreement, filed with the SEC, § 3.1(a) requires one party to provide a quarterly estimate and the buyer to give notice “nominating the volume of Product for each of the three months of delivery”. § 3.1(b) provides for a monthly delivery schedule and states “Products shall be considered sold and transferred to ExxonMobil hereunder when delivery is made pursuant to Section 3.2 below.” This is a single agreement's contract-and-schedule pattern. It gives a counterexample to an assumption that a new purchase order must start each delivery in every arrangement. It does not mandate nominations, a planning cadence, or contractual title transfer at a single point across the industry. [SEC exhibit](https://www.sec.gov/Archives/edgar/data/748790/000152013821000283/gceh-20210331_10qex10z1.htm)

## Preserved limits

The model preserves the accounting focus of the inherited outcome. Delivery and transfer are covered in Order and Fulfilment. The Treasury or processor funds-movement outcome remains separate. An open item can remain recorded at period close. The definition and metadata record a reference expectation, with no universal processing sequence or revenue trigger. The credit and commercial policies can start separately as a model interpretation of supporting work, with reference-data maintenance and period accounting supported by their own source clauses.
