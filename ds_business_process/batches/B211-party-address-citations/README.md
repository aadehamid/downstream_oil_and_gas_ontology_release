# Party address usage citations

DSBP-DEC-0351 records the approval of the four citation groups.

Perplexity identified the OASIS, Oracle, UK legislation and EPA sources. I checked their publisher copies on 8 December 2026 and followed the Energy Information Administration survey page to the current EIA-820 instructions. The EIA instruction confirms a downstream example that distinguishes the reporting company's physical address from the contact's mailing address.

| Existing code | Documentary sources | Scope of the evidence |
| --- | --- | --- |
| Billing | Oracle Quoting User Guide E13461-06, Customers and Relationships, Bill-To Information | Oracle describes a bill-to address as “A physical location where the invoice is sent.” This is one implementation's use of the term. The local code identifies invoice destination and adds no workflow, delivery channel or physical-location constraint. [Oracle](https://docs.oracle.com/cd/E18727_01/doc.121/e13461/T365226T365235.htm) |
| Mailing | OASIS UBL 2.3 Common Aggregate Components and EIA-820 Annual Refinery Report instructions | UBL describes Party/PostalAddress as the party's postal address and provides a postbox field. EIA-820 Part 1 asks for the contact's mailing address and allows the physical address alone when both are the same. It illustrates mailing as a purpose that may share an address value with another use. [OASIS UBL](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd) · [EIA instructions](https://www.eia.gov/survey/form/eia_820/instructions.pdf) |
| Operating location | U.S. EPA Sample Permit Application, September 2012, Appendix C | The instructions on printed p. C-23 ask for the physical location of the facility applying for a discharge permit and separately for a mailing address for correspondence. Page C-3 lists Petroleum Refining and asks about site operations. Control Authorities may adopt, adapt or replace the sample form. EIA-820 names the refinery site but its physical-address line refers to the reporting company. [EPA sample and instructions](https://www.epa.gov/system/files/documents/2021-07/appendix_c_permitapplication.pdf) |
| Registered office | OASIS UBL 2.3 Common Aggregate Components and UK Companies Act 2006 s86 | UBL describes PartyLegalEntity/RegistrationAddress as the party's registered address within a corporate registration scheme. UK s86(1) requires an appropriate registered-office address for a company. Section 86 supplies the UK legal example. The local code identifies the registered-office use. [OASIS UBL](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd) · [UK Companies Act](https://www.legislation.gov.uk/ukpga/2006/46/section/86) |

UBL distinguishes Party/PhysicalLocation from PostalAddress and RegistrationAddress. W3C ORG §5.4.1 models a site separately from siteAddress and includes registered sites in §5.4. This supports maintaining the distinction between a place, its address and the purpose assigned to the address. The added concept statements are `dcterms:source` links. An address may continue to carry several uses, as stated in the existing addressUsage scope note. [W3C ORG](https://www.w3.org/TR/vocab-org/#class-site)

The stand-in approved Billing, Mailing and Operating location. It also approved Registered office with a correction to how the evidence describes the legal duty. The table reflects that correction. [Decision register](../../registers/decision-register.md) · [New source records](sources.csv)

The captures below were read on 8 December 2026. The EIA survey page identifies the linked instructions. The OMB expiration date identifies the copy alongside its digest. [EIA survey index](https://www.eia.gov/survey/#eia-820)

| Capture | SHA-256 |
| --- | --- |
| [Oracle HTML](https://docs.oracle.com/cd/E18727_01/doc.121/e13461/T365226T365235.htm) | `876f0fe37c01a2c891361a172ae3c4fd35215d52684730e788ab0f1d37b6cfca` |
| [UBL XSD](https://docs.oasis-open.org/ubl/os-UBL-2.3/xsd/common/UBL-CommonAggregateComponents-2.3.xsd) | `9ff2b3cc1ad590f3fd7ee5c43f3556b4f12347c3d1672965b18c72958c054d65` |
| [EIA PDF](https://www.eia.gov/survey/form/eia_820/instructions.pdf) | `20e8ab76d0a49bda2932d692cdb02d12db6b1bd95eca221d7982d8c7359d317d` |
| [EPA PDF](https://www.epa.gov/system/files/documents/2021-07/appendix_c_permitapplication.pdf) | `d56e75c0affd0111f25417ec767110017f24e6acea59e12f53b36e01a9c7a5d5` |
| [UK statute XML](https://www.legislation.gov.uk/ukpga/2006/46/section/86/data.xml) | `a16a34a7778c9d9ef9da46cfd394f40e99a9f40e234392944df49563c45db2f9` |
| [W3C ORG HTML](https://www.w3.org/TR/vocab-org/) | `929fa2bdb305853cbe387fb200757d795813b18152b1e298be42202aa650f906` |
