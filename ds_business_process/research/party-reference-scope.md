# Party identifiers, contacts and transaction scope

Perplexity located the GLEIF issuer and reporting definitions, EPCIS and CBV transaction fields, and the vCard contact and address distinctions. The checked publisher copies support separate decisions about an identifier's type and original issuer, a contact's purpose and method, and a transaction's type and reference. Keep the existing Party code lists under their own governance.

## Published evidence

- GLEIF's Become an LEI Issuer page starts with “An organization authorized to issue Legal Entity Identifiers (LEIs) to legal entities”. In the LEI-CDF 3.1 schema, `Registration/ManagingLOU` names the LOU “responsible for administering this LEI registration.” The `TRANSFERRED` description says “transferred to a different LOU as the managing LOU.” A change of manager does not establish a new issuance. Use the original assignment record to identify the issuer. The schema also separates `EntityStatus` from `RegistrationStatus`. [GLEIF issuer page](https://www.gleif.org/en/organizational-identity/become-an-lei-issuer) · [GLEIF LEI-CDF 3.1 schema](https://www.gleif.org/lei-data/access-and-use-lei-data/level-1-data-lei-cdf-3-1-format/2021-03-04_lei-cdf-v3-1.xsd)
- UBL's CCTS identifier type defines `schemeID` as “The identification of the identification scheme.” It defines `schemeAgencyName` as “The name of the agency that maintains the identification scheme.” The Party Identification and Location identifiers have distinct scopes. These fields support recording type and scheme administration separately. The issuing body may also administer the scheme. [Party identity source record](party-definition-evidence.md#publisher-copy-record) · [UBL 2.3 aggregate schema](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd)
- RFC 6350 §5.6 says TYPE describes “class characteristics of the associated property”, with `work` and `home` as tags. §§6.3.1, 6.4.1 and 6.4.2 define ADR, TEL and EMAIL, and TEL includes the `fax` use. UBL Party Legal Entity has a separate Registration Address. The local registered-office, billing and operating-location purposes are separate choices. [IETF RFC 6350](https://www.rfc-editor.org/rfc/rfc6350.html) · [UBL 2.3 aggregate schema](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd)
- EPCIS 2.0.0 §7.3.6.3 distinguishes a “specific type of business transaction” from an identifier that “denotes a specific business transaction.” CBV §7.3 lists common transaction types. EPCIS's example transaction IDs use organization-scoped URIs. The local transaction reference is a source-scoped string. Preserve its connection to the source graph when resolving it. [GS1 EPCIS 2.0.0](https://ref.gs1.org/standards/epcis/2.0.0/) · [GS1 CBV 2.0.0](https://ref.gs1.org/standards/cbv/2.0.0/)

## Publisher copy record

| Copy | Retrieved UTC | SHA-256 |
| --- | --- | --- |
| GLEIF issuer page | 2026-12-08 18:44:35 | `64c71cd5a72a61f6404d515cc0623b9673fbe4964110fdcb52023d917b6b0efd` |
| LEI-CDF 3.1 schema | 2026-12-08 18:46:02 | `1c896df8b093b6c3418772179c6e4b489014a57bd0e9606aef0ec3825d5937e6` |
| GS1 EPCIS 2.0.0 | 2026-12-08 18:15:30 | `6c9b2b51b41cd2cf169f6723001cac56a31c574e9c79ec8d4d52d2bf505f8eaa` |
| GS1 CBV 2.0.0 | 2026-12-08 18:15:30 | `e7003e4ef71096e91cd366775f5efb2158fc72c3229d5d513b41d7499229586e` |
| UBL aggregate schema | 2026-12-08 15:48:15 | `9ff2b3cc1ad590f3fd7ee5c43f3556b4f12347c3d1672965b18c72958c054d65` |
| UBL CCTS schema | 2026-12-08 15:55:36 | `dd546e4809df86b6445589f69f0d6c9df162840ae386574ddfc1da7638103e15` |
| RFC 6350 | 2026-12-08 15:54:43 | `763c63b28fb9050111ee4878ea605e9e61ba2cb9f3c316bbbba936eda0dd1980` |

## Proposed wording

| Term | Proposed definition | Source and boundary |
| --- | --- | --- |
| `issuer` | Records the authority, industry body or source system that assigned the external identifier. | GLEIF issuer and LEI-CDF 3.1 distinguish original assignment from ongoing administration. CCTS identifies the scheme and its maintaining agency. Omit issuer if the source only identifies the scheme or the current manager. |
| `identifierType` | Links an external identifier to its category in the identifier-type list. | Use UBL identifier scopes and CCTS scheme metadata as a comparison. The local category distinguishes what the identifier denotes. A scheme code does not supply the original issuer. |
| `contactType` | Links a contact point to its communication method in the contact-type list. | RFC 6350 supplies telephone, fax and email examples. The local values stay governed, independent of address use. |
| `addressUsage` | Links an address to a purpose for which it is used, from the address-usage list. | RFC 6350 ADR and TYPE illustrate use. UBL provides the legal registration address field. Keep the local billing and operating purposes distinct. One address can have several uses. |
| `partyType` | Links a party to its person or organization category. | OMG Commons Parties and Situations defines Party as “person or organization.” Local class and code agreement are checked by the Party shapes. Preserve the two types. |
| `roleType` | Links a party role record to its kind in the governed party-role list. | OMG Commons Parties and Situations gives buyer, customer and supplier as contexts for PartyRole. Its comparisons do not adopt the local code list. Carrier, consignee and transferee continue to depend on the underlying role source. |
| `transactionKind` | Links a transaction association to the kind of transaction it describes. | EPCIS BusinessTransactionTypeID and CBV §7.3. Retain the local kind list and the separately approved transfer evidence scope. |
| `transactionReference` | Records the identifier assigned by the source system to the transaction described by the association. | EPCIS BusinessTransactionID supports an identity distinct from type. Use the recorded reference within its source context. The literal alone cannot identify records across all systems. |
| `partyStatus` | Records the source-stated activity status of a party. | The LEI-CDF EntityStatus example applies to legal entities. It is distinct from LEI registration or the standing of a particular role or account. The generic Party status list remains open. |

## Scoped reference test

On assembled `6e3018b1`, two SHACL-conforming source graphs each contain an order recorded as `ORDER-42`. One buyer holds the sold-to role in each graph, and the buyers differ. Q26 returns the correct buyer for each source. Combining the two contexts makes that reference and role pair ambiguous, so Q26 returns no row. A graph consumer must preserve source context before using the result as a transaction identity. The test uses synthetic evidence and asserts no additional source model.

These are research proposals. Resolve the applicable Party code-list, vocabulary and scope decisions before changing the ontology.
