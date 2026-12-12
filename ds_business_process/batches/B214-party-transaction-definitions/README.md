# Party transaction context definitions

DSBP-DEC-0356 records the approved definitions for Invoice, Order, Payment and Ticket or BOL. These codes describe the context for associating a party or account with a transaction. Their identifiers and role assignments stay the same. [Decision register](../../registers/decision-register.md) · [Source records](sources.csv)

| Code | What the source supports |
| --- | --- |
| Invoice | UBL InvoiceType defines the invoice as a document used to request payment. The billing context and the separate Payment code are local model choices. [UBL Invoice](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/maindoc/UBL-Invoice-2.3.xsd) |
| Order | UBL OrderType defines a document used to order goods and services. SalesOrderID is assigned by the seller, so buyer and seller records may carry different identifiers. UBL OrderResponse defines a separate document for acceptance, rejection or a counteroffer. [UBL Order](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/maindoc/UBL-Order-2.3.xsd) · [UBL Order Response](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/maindoc/UBL-OrderResponse-2.3.xsd) |
| Payment | The ECB strict sense describes a funds transfer that discharges an obligation. The local definition includes partial settlement. EU PSD2 Article 4(5) describes the act of transferring funds and Article 4(13) describes the instruction requesting execution. UBL RemittanceAdviceType describes a document that records the details of a payment. [ECB glossary](https://www.ecb.europa.eu/services/glossary/html/glossp.en.html#362) · [PSD2](https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:32015L2366) · [UBL Remittance Advice](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/maindoc/UBL-RemittanceAdvice-2.3.xsd) |
| Ticket or BOL | West Shore sections 2.1 and 4.3 distinguish nomination from the measurement ticket that records receipt or delivery. The manual applies to this operator's shippers. UBL BillOfLadingType supplies the carriage evidence for the other type of document in this local category. [West Shore Shippers Manual](https://www.westshorepipeline.com/wp-content/uploads/2017/11/Shipper-Manual-Package-June-2017.pdf) · [UBL Bill of Lading](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/maindoc/UBL-BillOfLading-2.3.xsd) |

The source register includes the Order Response, PSD2 and Remittance Advice records as evidence for the scope notes. The five definition citations appear on the four codes.

Perplexity surfaced the source leads. The review checked the publisher documents and accepted four definitions under DSBP-DEC-0104. It left Trade's storage-rental boundary open because direct operator filings could not be retrieved. Transfer keeps its existing custody definition and regulatory citation.

| Publisher capture | SHA-256 |
| --- | --- |
| UBL Invoice XSD | `17be67538966292a3e8e7bd6404c9017b38919184cb7d4c8dc12f0937358e1a4` |
| UBL Order XSD | `6fa7bf6bbf30eb57e2ef29149d729c62d7c3bb4aec81ad024df533a6baf283b0` |
| UBL Order Response XSD | `d1cc74bd9b9c130f6fa58d351f0a3f51af7558030ce2a334f19926bfbafa4554` |
| ECB glossary HTML | `8d59da833415d5763149ca0b16a3bdcbf9ad1d0d8877c829c3641087844c0808` |
| PSD2 PDF | `adb1a81b9cecaf8caba510cf4c84b93bf607c7ccef6475777e981c957fae851b` |
| UBL Remittance Advice XSD | `3f566d4dfe91bcc2dc9ba1238460b589c80592df3b3714db1d695fcd100bd492` |
| West Shore Shippers Manual PDF | `4f3ed0f6aec6a9770ebb736b1e8a5daf1c3796fd2d79c88a87c6a50a8faed7e3` |
| UBL Bill of Lading XSD | `7587c681ac113494dd1dc13f34987361ebc7fd3456b275ed28bc17972ee2937b` |
