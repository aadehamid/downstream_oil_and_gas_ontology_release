# Documented transfer roles

DSBP-DEC-0317 adds Transferor and Transferee to the Party role list and extends the Transfer kind to documented title or custody transfers of fuel and feedstock. The existing deal-exchange use remains available. The transfer evidence comes from the annual CFR edition's biointermediate document requirements. The record keeps title, custody and delivery as distinct facts. [Evidence and scope](../../research/module-coverage-review.md#party-roles-in-regulated-fuel-transfers)


The annual CFR section was checked against the original PDF on December 8, 2026 at 17:38:16 UTC. The PDF hash is `5fa85a7276324f92996410fad076ee96792a57c19e0531e48ea5397251b799f3`. Paragraphs (f)(1) and (f)(2) specify the respective transfer and document triggers. [2025 CFR Title 40, volume 19, §80.1453](https://www.govinfo.gov/content/pkg/CFR-2025-title40-vol19/pdf/CFR-2025-title40-vol19-sec80-1453.pdf)

Q107a selects parties through the transfer association and the explicit role codes. The separate bill of lading has Consignor and Consignee roles and contributes no transfer answer. The negative case substitutes Consignor for Transferor. The shape accepts the known code and the query loses the transferor row.

Q107b reads documented title, custody and facility delivery from the synthetic Logical Model example. It separates the two reasons paragraph (f)(2) applies. An unrecorded title stays unbound in the result. The example does not determine legal compliance for a real transaction.
