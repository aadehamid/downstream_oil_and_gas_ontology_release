# Legacy identifiers in Party

DSBP-DEC-0383 narrows Legacy identifier to an identifier retained from a previous system or identification scheme for lookup or continuity. Record the original issuer when known. A receiving system can preserve historical lookup after current transactional use ends.

FHIR R5 describes the `old` use code for identifiers that can still help with searches. The GSA transition FAQ describes continued DUNS reporting until the federal cutover to the Unique Entity ID. USAspending documents searches by DUNS or UEI under its own recipient API. The guidance supports retaining an identifier for a defined use. The FHIR code is narrower than this Party category. [FHIR R5 IdentifierUse](https://hl7.org/fhir/R5/codesystem-identifier-use.html#identifier-use-old) · [GSA transition FAQ](https://www.gsa.gov/system/files/To_Publish_-_FAQs_from_Unique_Entity_ID_Forum.pdf) · [Treasury recipient API contract](https://github.com/fedspendingtransparency/usaspending-api/blob/c754da7f50f48d1e303753d158329a13cff5003d/usaspending_api/api_contracts/contracts/v2/recipient.md)

The [quoted passages](quotes.csv) distinguish retention, lookup and continuity. Retention describes continued use for a specific purpose, as the FAQ calls for before the cutover and the recipient contract permits for search. The stand-in approved the wording with the six-type list and existing notation.

Current UEIs and DUNS numbers are held for a separate decision. The six-type list has no entity registration category for those records. The GSA example illustrates the difference between historical and current use. The synthetic case uses LEI for the current identifier because Party already supports that category. Identifier values, periods of validity and crosswalks are outside this decision.

[Q118](../../regression/queries/q118-party-legacy-identifier.rq) returns two separate records with their types and issuers. The Party shape rejects a second type on one record and rejects a type outside the six-type list. The migration map preserves the original identifier-type path and records the narrower wording.
