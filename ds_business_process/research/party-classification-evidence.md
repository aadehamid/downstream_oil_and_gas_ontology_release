# Party classification and supply evidence

## PIDX fuel families

Perplexity identified the official PIDX catalog and download but could not retrieve the workbook. I downloaded and opened the publisher's workbook on December 8, 2026. The download has SHA-256 `70bafd7152281d352ba1cb801c5b012dfb3372aa1330d0a0463dccb70c4fd4cb`. The Active sheet, C5:D7, names document `04-101-15-45-2010`, displays `V` as its version and names `PIDX_ProductCodes_11_12_2026.xlsx`. The Families sheet, C5:D7, identifies the same document and a September 29, 2015 sheet version. Record those labels separately. The number in the catalog ID does not date the downloaded workbook. [PIDX catalog](https://pidx.org/standards/) · [PIDX workbook](https://pidx.org/wp-content/uploads/product-codes/PIDX-ProductCodes-Latest.xlsx)

The current Party graph uses nine product-to-family assertions. The Families sheet names the first-level categories at rows 18, 21, 23–27, 32 and 35. The Active sheet shows that some prefixes cover products beyond their first-level family description. For example, M has active records for residual fuel and different heating oil grades. V includes both No. 1 and No. 2 diesel and blends. A prefix alone supplies insufficient evidence for an individual product grade or regulatory classification. [PIDX workbook](https://pidx.org/wp-content/uploads/product-codes/PIDX-ProductCodes-Latest.xlsx)

The ULSD assertion for S conflates a family with a prefix in use. Families row 32 lists S as reserved for stock oils and marks it unavailable for PIDX use. The Non-active sheet lists bare S at row 14. The Active sheet nevertheless has 82 codes starting with S. Seventeen have the exact No. 2 ULSD product description. The same prefix appears in other active product groups, including renewable diesel and heating oil. Families row 35 names V for No. 2 ULSD. [PIDX workbook](https://pidx.org/wp-content/uploads/product-codes/PIDX-ProductCodes-Latest.xlsx)

Proposed definition for `pidxProductFamily`. Records a one-letter identifier for a related first-level category in the published PIDX Downstream Product Families table. Proposed scope. The assertion records a PIDX first-level category relevant to a local petroleum product or grade. It carries a plain identifier. It does not assert an RDF mapping to a full PIDX product code or treat prefixes as grade identifiers. Check the full active code and product description before matching a grade. Replace the earlier family-S confirmation note with the source distinction above. Retain the inherited citation. The workbook describes PIDX-assigned codes, so the former claim that a code always names one company's traded grade is withdrawn. Remove the S assertion from the ULSD family in the candidate after review. Retain V with the scope above. Preserve the predecessor and the decision trail for S. No bulk workbook data belongs in the release. [PIDX workbook and license](https://pidx.org/license/)

A read-only probe on candidate `0af710b9` verified all nine original assertions. Removing the one S assertion leaves V for ULSD and preserves the other product and family pairs. The current letter-pattern shape accepts both versions. Test the reviewed vocabulary assignments separately from the format shape.

## Publisher copy record

| Copy | Retrieved UTC | SHA-256 |
| --- | --- | --- |
| PIDX workbook | 2026-12-08 18:28:45 | `70bafd7152281d352ba1cb801c5b012dfb3372aa1330d0a0463dccb70c4fd4cb` |
| OECD Competition in Road Fuel | 2026-12-08 18:23:08 | `703af3a04e4022c9913d69789b99adde9ea94585b83d9ba3b38033e387967abf` |
| EIA Petroleum Marketing Monthly glossary | 2026-12-08 18:23:07 | `cda0bcccbfeb620a3d2da8422aafcee03a9554c69f3d2db8819fad4c00fd89c8` |
| World Fuel North American land terms | 2026-12-08 18:28:45 | `602f20bd1311ab9305d40728929f7200e41f58181b7e00d327338026a28dbb37` |
| CHS branded refined fuels terms (publisher PDF) | 2026-12-08 18:14:24 | `1011a21b8978df520bfbc361b6993845bc9d284c00930dc5facac6940455e87b` |

Quoted extracts support the ownership, payment, assurance and assignment comparisons.

- OECD printed p. 16, footnote 13. “owned and run by the oil company; Company Owned Dealer Operated (CODO), owned by the oil company, but run by a third party (dealer or agent)”
- OECD printed p. 17, dealer supply agreements. “exclusive purchase agreements, licence to use branding, the form of payment of fuel”
- World Fuel §11, Financial Responsibility. “may require Buyer to post an irrevocable standby letter of credit or other security reasonably required by WFS, and WFS may suspend all further deliveries of Products until such security is received”
- World Fuel §25, Assignment. “Buyer shall not assign, transfer, delegate or novate any Contract or any right or obligation arising thereunder, in whole or in part, without the prior written consent of WFS”

## Site, account and supply patterns

OECD's Competition in Road Fuel defines COCO, CODO and DODO in footnote 13 on printed page 16. The following section describes exclusivity, branding, payment obligations and minimum annual quantities in dealer supply agreements and describes independent retailers supplied by oil companies. The three classifications describe ownership and operation in the cited structures. Supply and brand facts depend on separate evidence. [OECD, Competition in Road Fuel, DAF/COMP(2013)18, pp. 16–17](https://oecd.org/content/dam/oecd/en/publications/reports/2013/11/competition-in-road-fuel_24734d9e/272e3238-en.pdf)

The EIA Petroleum Marketing Monthly glossary distinguishes resale from direct sale to an end user and defines a rack sale at a terminal. Those distinctions support classification of the purpose or channel of a transaction. An account classification records a dated assessment of the account. A separate source establishes the purpose of any individual purchase. [EIA Petroleum Marketing Monthly glossary, Rack sales and Sales type](https://www.eia.gov/petroleum/marketing/monthly/pdf/glossary.pdf)

World Fuel's published North American land terms provide separate provisions for payment, assurance and assignment. Section 11 permits specified security or advance payment and can suspend deliveries. Section 25 requires written consent for a buyer's assignment. The provision supplies evidence for a restriction or credit decision under those terms. It does not establish a customer account's recorded status, a numerical limit or a universal account code. OECD corroborates exclusive purchase arrangements separately. Evidence for territory and the precise contract controls still has to come from the applicable agreement. [World Fuel terms, §§11 and 25](https://www.worldfuel.com/wp-content/uploads/2026/09/202609_GSD_OTH_NAM_PDF_land-refined-products-north-america-general-terms-and-conditions.pdf)

| Term | Proposed wording | Evidence and limit |
| --- | --- | --- |
| `operatingModel` | Links a site to a category that states who owns and who operates it. | Use the published OECD categories for the current list. A site code does not identify the owner or operator. Use separately dated role records for the parties. |
| `CustomerClass` | A dated classification of an account according to how the customer buys. | The EIA glossary distinguishes purpose, delivery channel and volume for its reporting categories. The account classification and its date are local. |
| `classifiedAs` | Links a customer account to a record of its classification for a stated period. | Use EIA's distinctions to support applicable local classifications. The class assignment is an account record. Verify purchase purpose from the individual transaction. |
| `suppliedByTerminal` | Links a site to a terminal that physically supplies it. | The existing downstream terms distinguish the actual terminals supplying the product from the agreement under which a buyer purchases. Establish the physical supply link from movement or supply evidence. |
| `suppliedFrom` | Links a customer account to a physical site that supplies the account. | Product, terminal and delivery period depend on the confirmation and applicable branded agreement. The account relationship is local. Source the site from the actual agreement, delivery or movement evidence. |
| `creditTerms` | Records the limit and conditions under which credit is extended on an account. | World Fuel §11 illustrates assurance and delivery restrictions. A stated limit needs its own account-level evidence. The separate relationship can allocate credit exposure across roles. |

The rest of the Party bibliography still needs exact support for the local status and code lists, identifier issuer and type, role type, contract/account linkage, site type, lifecycle process placement and transaction reference. The examples here distinguish modeling statement, publisher category and deployment data. They are proposals for review.
