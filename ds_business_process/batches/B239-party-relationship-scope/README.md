# Party relationship directions

DSBP-DEC-0379 gives the four relationship kinds an explicit direction. Read each statement from the originating role to the destination role. A relationship record says which roles it connects and which kind applies.

Peppol Order transaction 3.7 records contact details under BuyerCustomerParty and SellerSupplierParty. The contact designation tells the recipient whom to contact. Authority to represent a party comes from a separate authorization. Peppol BIS Ordering 3.3 section 2.2 distinguishes the supplier from the seller acting on its behalf. This Party relationship covers product supply. The Party supplier role also covers services. The existing carrier role describes transport, and the transaction or movement records the actual delivery. [Peppol order syntax, November 2025](https://docs.peppol.eu/poacc/upgrade-3/2025-Q4/syntax/Order/tree/) · [Peppol ordering specification, November 2025](https://docs.peppol.eu/poacc/upgrade-3/2025-Q4/profiles/28-ordering/)

The FIBO Guarantor class describes a party that guarantees an obligation on behalf of another party. Metro Petroleum illustrates one application. Its clause 15 allows the operator to request a guarantee as security for account obligations. The signed guarantee determines the obligations covered in an individual case. [FIBO Guaranty ontology, 1 October 2026](https://raw.githubusercontent.com/edmcouncil/fibo/master/FBC/DebtAndEquities/Guaranty.rdf) · [Metro Petroleum Fuel Card terms, clause 15](https://apply.metropetroleum.com.au/OnlineApplication/TermsAndConditions.aspx)

Party keeps the existing parent definition and adds a scope note. GLEIF RR-CDF 2.1 represents the closest or most distant consolidating accounting parent under the named accounting standard. Its record runs from child to parent. The local `parent-of` statement runs from parent to child and can represent other parent relationships. Organization owns the GLEIF bibliography. The Party scope note uses the standard as a comparison. [GLEIF RR-CDF 2.1, RelationshipTypeEnum](https://www.gleif.org/en/lei-data/access-and-use-lei-data/level-2-data-relationship-record-rr-cdf-2-1-format)

The Codex search and Perplexity comparison identified these boundaries. An independent reviewer checked the OpenPeppol, GLEIF and Metro originals. The application uses the destination terminology in `toRole` and checks the current FIBO edition against the existing Party bibliography.

| Publisher capture | SHA-256 |
| --- | --- |
| Peppol Order 3.7 HTML | `1e94049d0505e17cdbfe2eb7abd90576121e59e4fa9d046d60b740797f9fb864` |
| Peppol BIS Ordering 3.3 HTML | `4ffedba4884733d8f56287e0d723293fa5d166496bc69fbc5e3a29b9fe541519` |
| FIBO Guaranty RDF | `c8764594184b83d3daf808825db17cf04ee7e7be441d364a39e51286c6579ac7` |
| Metro Petroleum Fuel Card terms HTML | `4258057aab44723af0a06814b91cc748494b10850d29efc4d3ed9d3329dcef23` |
| GLEIF RR-CDF 2.1 HTML | `9bd19f11fb803753eb5089b5f406920b6e5537df002d8d908d9b1f784e3a2950` |

Q114 checks four records with named directional endpoints. It joins the cases to the relationship code list and the parties that hold the roles. The parent and guarantee statements can coexist for the same pair of parties. The fixture records a designated contact and a separate product supplier.
