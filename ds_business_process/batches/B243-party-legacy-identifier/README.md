# Legacy identifiers in Party

DSBP-DEC-0383 narrows Legacy identifier to an identifier retained from a previous system or identification scheme for lookup or continuity. Record the original issuer when known. A receiving system can preserve historical lookup after current transactional use ends.

FHIR R5 describes the `old` use code for identifiers that can still help with searches. The GSA transition FAQ describes continued DUNS reporting until the federal cutover to the Unique Entity ID. The USAspending API documents a recipient endpoint that looks up details by DUNS or UEI. The guidance supports retaining an identifier for a defined use. The FHIR code is narrower than this Party category. [FHIR R5 IdentifierUse](https://hl7.org/fhir/R5/codesystem-identifier-use.html#identifier-use-old) · [GSA transition FAQ](https://www.gsa.gov/system/files/To_Publish_-_FAQs_from_Unique_Entity_ID_Forum.pdf) · [Treasury API endpoint list](https://api.usaspending.gov/docs/endpoints)

The [quoted passages](quotes.csv) distinguish retention, lookup and continuity. Retention describes continued use for a specific purpose, as the FAQ calls for before the cutover and the recipient endpoint permits for lookup. The stand-in approved the wording with the six-type list and existing notation.

Current UEIs and DUNS numbers are held for a separate decision. The six-type list has no entity registration category for those records. The GSA example illustrates the difference between historical and current use. The synthetic case uses LEI for the current identifier because Party already supports that category. Identifier values, periods of validity and crosswalks are outside this decision.

[Q118](../../regression/queries/q118-party-legacy-identifier.rq) returns two separate records with their types and issuers. The Party shape rejects a second type on one record and rejects a type outside the six-type list. The migration map preserves the original identifier-type path and records the narrower wording.
