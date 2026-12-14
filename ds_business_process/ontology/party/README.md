# party: parties, roles and accounts

The Party module describes people and organizations, the dated roles they hold and the agreements, accounts and sites that give those roles context. A party can act as buyer on one account, supplier in another transaction and exchange counterparty under a separate agreement. A transaction association identifies the role involved in that transaction. The module's ontology IRI is `https://w3id.org/ds-bp/ontology/modules/party`, which the manifest marks as provisional, and its terms use the namespace `https://w3id.org/ds-bp/ontology/`. Its manifest names two dependencies, core and organization. Its manifest lists the competency queries for questions 19, 20, 21, 22, 23, 24, 25 and 26. The [regression cases](../../regression/cases.json) also use the module for other questions.

The module links customer lifecycle stages to Core processes. Its code lists distinguish party roles, customer classes, site types and other classifications. For example, a loading-authorized party holds permission to load at a terminal. A Ship-To identifies a site. The Shipper role retains the identifier `throughput-holder`.


## Files and checks

| File | What |
|---|---|
| [party.ttl](party.ttl) | Read definitions, code lists and process links. |
| [party-shapes.ttl](party-shapes.ttl) | Validate dated roles, code lists and related records with Core loaded. |
| [manifest.json](manifest.json) | Find the two working dependencies and the reference competency queries. |
| [examples.ttl](examples.ttl) | Load five synthetic organizations and a person in a separate test graph. |
| [mappings.sssom.tsv](mappings.sssom.tsv) | 19 SSSOM rows of reviewed Party and product correspondences: 14 state a match, and 5 set `predicate_modifier` to `Not` to record a rejected match. All are kept as metadata under DSBP-DEC-0287, DSBP-DEC-0289 and DSBP-DEC-0333. |
| README.md | This page. The HTML builder makes README.html from it. |

The [Party migration batch](../../batches/B32-party-module/README.md) traces the sources, predecessor term dispositions and checks.

Run [question 24a](../../regression/queries/q24a-one-party-many-roles.rq) with both the module and the synthetic examples. The [expected answer](../../regression/answers/q24a-one-party-many-roles.csv) identifies the trader's three role records. [Question 19](../../regression/queries/q19-party-vs-account.rq) returns the definitions of Party and Customer Account. It returns them only when `transactsThrough` runs from Party to Customer Account and Customer Account is not a subclass of Party.

[Question 26](../../regression/queries/q26-one-role-per-order.rq) returns a role and party for each order reference and role type that resolve uniquely. Use a graph scoped to the source that issued the order references. Ask for a specific role, such as Buyer, Invoicee or Payer. If that role is missing or ambiguous, the query leaves that order and role type out of the result.

The package replay checks each Party fixture before merging it with the reference graph. Fixture records use their declared local namespace and can refer to published terms. The Party shapes check assigned code values against the published lists, including assignments whose subject has no declared type. Customer class assignments use the assignable classes. [SHACL list membership](https://www.w3.org/TR/shacl/#InConstraintComponent) · [SKOS Reference](https://www.w3.org/TR/skos-reference/)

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



## Identity and contact definitions

UBL 2.3 distinguishes a party identifier from a location identifier. `PartyIdentificationType/cbc:ID` means “An identifier for the party.” `LocationType/cbc:ID` means “An identifier for this location, e.g., the EAN Location Number, GLN.” The identifier datatype distinguishes a value within its scheme. The optional scheme agency name is “The name of the agency that maintains the identification scheme.” Issuing a specific identifier and maintaining its scheme can be different functions. GLEIF identifies Local Operating Units as LEI issuers and describes the registration and identity verification services they offer. The page describes registration services for legal entities seeking an LEI. [UBL 2.3, Common Aggregate Components](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd) · [UBL 2.3, Common Core Components, IdentifierType](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/BDNDR-CCTS_CCT_SchemaModule-1.1.xsd) · [GLEIF, Get an LEI](https://www.gleif.org/en/about-lei/get-an-lei-find-lei-issuing-organizations)

UBL distinguishes a party's postal address from its physical location and records a location's address separately. Its contact aggregate has telephone, fax and email fields. RFC 6350 gives the delivery address, telephone and email definitions in §§6.3.1, 6.4.1 and 6.4.2. The telephone type can specify fax. These sources support what the address describes and how a party can be contacted. They leave local address usage, contact categories and validity dates to the model. UBL defines the optional Party Legal Entity registration name as “The name of the party as registered with the relevant legal authority.” That definition supports the registered-name meaning. It does not require every party, including every individual, to have a registry entry. [IETF RFC 6350, August 2011](https://www.rfc-editor.org/rfc/rfc6350.html#section-6.3.1) · [UBL 2.3, Common Aggregate Components](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd)

The checked CCTS schema has SHA-256 `dd546e4809df86b6445589f69f0d6c9df162840ae386574ddfc1da7638103e15`. The GLEIF page has SHA-256 `de84d8041af361971a4cb0aac638a97aa31407b95676ebb5bdfd55c0486e34f9`. The RFC 6350 text has SHA-256 `763c63b28fb9050111ee4878ea605e9e61ba2cb9f3c316bbbba936eda0dd1980`. The UBL aggregate schema hash is recorded in the preceding review.

| Local term | Definition and evidence scope |
| --- | --- |
| External identifier | “An identifier assigned to a party or site by an authority, an industry body or a source system.” Its type is required. Its issuer is recorded when available. This matches the current Party-to-identifier and Site-to-identifier links. Evidence is still owed for a standalone role identifier and its relationship to the role. |
| Issuer | Keep the meaning of who assigned the identifier. Use GLEIF as a documented example. UBL's agency attribute describes who maintains a scheme. The local issuer field remains optional. |
| Address | “A record of a party's physical or postal address, such as a registered office, mailing address, billing address or operating address.” Keep the local usage and validity notes and support more than one address at a time. UBL models distinct IDs on LocationType and AddressType. This distinction gives a schema comparison for the address record. |
| Contact point | Retain the existing definition for telephone, email and fax and its local usage and validity. Cite the communication fields and the RFC telephone and email sections. The contact aggregate in UBL can describe a person or department. The local ContactPoint describes the way to reach a party. |
| Legal name | Retain the registered-name meaning and cite the UBL registration field for the legal-entity case. The current Party shape requires one name. Review how deployments handle people who lack a separately recorded registry name before changing that constraint. |

Test the existing party and site identifier paths separately, using an issuer where known and omitting it where unknown. Treat a role identifier as a separate design question. A use of `identifiedBy` on a role would infer Party from its domain. The [identifier path test](../../batches/B32-party-module/test_b32_party_module.py) finds a party identifier with an issuer in the examples. It then adds a site identifier with no issuer in memory. The shapes accept that identifier, and reject it without its class or with an unlisted identifier code.

## Release

Release 1.0.0 issued this module as package 1.0.0, from the tag `downstream-ontology-1.0.0`. In the release bundle, the package folder holds the package's own manifest and change log. The working manifest in this folder still marks the package as a release candidate. The package assembly writes the issued manifest.
