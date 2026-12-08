# Party module

The Party module describes people and organizations, the dated roles they hold and the agreements, accounts and sites that give those roles context. A party can act as buyer on one account, supplier in another transaction and exchange counterparty under a separate agreement. A transaction association identifies the role involved in that transaction.

The module links customer lifecycle stages to Core processes. Its code lists distinguish party roles, customer classes, site types and other classifications. For example, a loading-authorized party holds permission to load at a terminal. A Ship-To identifies a site. The Shipper role retains the identifier `throughput-holder`.


## Structural evidence and local rationale

OASIS UBL 2.3 supplies separate aggregates for Party, Customer Party, Supplier Party, Party Legal Entity and Contract. Its Party type describes an “organization, sub-organization, or individual fulfilling a role in a business process.” The Customer Party type separates the Party aggregate from optional identifiers assigned by the customer or supplier. The Supplier Party type carries a separate Party aggregate and a customer-assigned identifier. The Contract type can carry multiple document references. Customer Party can also carry a third-party account identifier. These are message structures. They provide evidence for keeping identity, party role in a transaction, account reference and contract distinct. The Party module also models independent accounts, date rules and relationships across roles. Those choices need their own rationale. The checked aggregate schema has SHA-256 `9ff2b3cc1ad590f3fd7ee5c43f3556b4f12347c3d1672965b18c72958c054d65`. [OASIS UBL 2.3, Common Aggregate Components](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd)

W3C Organization §5.3.4 represents an agent's organizational membership as a relation with its own identity. The optional `org:memberDuring` interval records when the membership is valid. Use it as a comparison for a role related to a party in a temporal context. It concerns organizational membership. The reference model also records commercial and operational roles. For each party role, the local model requires a start date and allows the end date to be absent. The checked Recommendation has SHA-256 `929fa2bdb305853cbe387fb200757d795813b18152b1e298be42202aa650f906`. [W3C Organization Ontology, §5.3.4](https://www.w3.org/TR/vocab-org/#org:Membership)

| Local term | Evidence and scope for review |
| --- | --- |
| Party, Organization and Person | Use UBL to corroborate the range of parties recorded in business transactions. Retain the reference model's stable identity across roles. The UBL role in a message and the model's exclusive identity categories have different scopes. |
| PartyRole and PartyRelationship | Keep a role on its own dated record. Use the W3C interval pattern as a comparison. The source does not define the local relationships between a guarantor, contact, supplier and their counterparts or determine their validity. |
| PartyTransactionAssociation and forAccount | Use the customer and supplier message structures to compare how a document identifies a party in context and can carry an account identifier. The reference model separately identifies the transaction and keeps an account as a record with its own scope. Keep the decision about separate account attribution in the local model. |
| Agreement | Use the UBL Contract aggregate as a comparison for the commercial terms and document reference. A message structure gives no basis for determining legal enforceability, approval authority or which commercial terms every agreement includes. |
| validFrom and validTo | Use the W3C interval as a comparison. The local calendar dates, inclusive endpoints and open-ended convention come from the model. |

Test one organization with two roles that start on different dates. Record an account reference for one transaction and a separate applicable agreement. Check the existing queries for party versus account and dated roles. Exercise an overlap and an expired role. DSBP-DEC-0311 records the approved limits of these comparisons. The terms and shapes retain their existing constraints.


## Files and checks

| File | Use |
|---|---|
| [party.ttl](party.ttl) | Read definitions, code lists and process links. |
| [party-shapes.ttl](party-shapes.ttl) | Validate dated roles, code lists and related records with Core loaded. |
| [manifest.json](manifest.json) | Find the working dependency and the reference competency queries. |
| [examples.ttl](examples.ttl) | Load five synthetic organizations and a person in a separate test graph. |
| [Party migration batch](../../batches/B32-party-module/README.md) | Trace the sources, predecessor term dispositions and checks. |

Run [question 24a](../../regression/queries/q24a-one-party-many-roles.rq) with both the module and the synthetic examples. The [expected answer](../../regression/answers/q24a-one-party-many-roles.csv) identifies the trader's three role records. [Question 19](../../regression/queries/q19-party-vs-account.rq) checks the distinction between a party and its account.

[Question 26](../../regression/queries/q26-one-role-per-order.rq) returns a role and party for each order reference and role type that resolve uniquely. Use a graph scoped to the source that issued the order references. Ask for a specific role, such as Buyer, Invoicee or Payer. If that role is missing or ambiguous, the query leaves that order and role type out of the result.

The package replay checks each Party fixture before merging it with the reference graph. Fixture records use their declared local namespace and can refer to published terms. The Party shapes check assigned code values against the published lists, including assignments whose subject has no declared type. Customer class assignments use the assignable classes. [SHACL list membership](https://www.w3.org/TR/shacl/#InConstraintComponent) · [SKOS Reference](https://www.w3.org/TR/skos-reference/)
