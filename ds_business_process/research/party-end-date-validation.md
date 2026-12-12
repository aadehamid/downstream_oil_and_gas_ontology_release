# Party effective end-date validation

The Party graph uses `validFrom` and `validTo` to record effective dates. Existing shapes check that a start date comes on or before an end date. Only the Party Role shape also limits the end date to one value. A guarantor relationship can pass validation with two later end dates, leaving its effective period ambiguous. [Party definition evidence](party-definition-evidence.md#tests-to-carry-into-the-batch)

A read-only probe on `0af710b9` enumerated nine Party shapes with a `validFrom` constraint. Address, Agreement, Contact Point, Customer Account, Customer Class, Party, Party Relationship and Site Brand Assignment accept a second end date under the current shapes. Party Role rejects it. The Party Transaction Association shape contains no `validFrom` constraint and falls outside this proposal.

Add a shared property shape with `sh:path dsbp:validTo`, `sh:datatype xsd:date` and `sh:maxCount 1` to the eight shapes. Keep Party Role's equivalent constraint. An absent end preserves an open interval. The graph still records dates on individual records. A valid record supplies no proof that separate contractual obligations remain effective.

The prototype passed with working Core and with assembled Core. It accepted one end date and an open interval on each of the nine types. With two dates on each record, the current constraints flagged only Party Role. The proposed constraints flagged all nine. Before application, preserve these controls in the Party test suite and confirm the package and module checks. This validation change has its own review and decision.
