# Industry coverage review by module

Review each module against public evidence from different operators, asset types, jurisdictions, and ownership models. Add a concept, relationship, or constraint when the evidence shows a distinction the current ontology cannot represent. These questions guide the review. A question on this list does not establish a coverage gap.

| Module | Coverage question |
| --- | --- |
| Core | Can the process taxonomy represent independent and integrated refiners, contracted terminals, tolling, renewable fuel pathways, and product distribution through different channels? |
| KPI | Can two similarly named measures retain different reporting boundaries, denominators, populations, and time bases? Are key operations measured across asset types? |
| Lane | Can the model show who initiates, accepts, and reconciles a handoff when another operator, agent, or service provider performs part of the work? |
| Value Stream | Can the Commercial Hydrocarbon Lifecycle represent owned and third-party movements, exchanges, quality release, and distinct title and custody events? |
| Transport Mode | Do the code list and placements capture different work by mode, transfer between modes, and work that spans modes? |
| Organization | Can an independent or contracted operation assign governance and authorization responsibilities without copying a corporate org chart? |
| Party | Can one legal entity participate in several roles, including carrier, capacity holder, consignee, agent, terminal operator, or inspector? |
| System | Can the same business capability be delivered by an integrated platform, a separate application, or a third-party portal? |
| Market Data | Can the model distinguish a published assessment or index from a transaction or quote, with a date, location, product and price basis for each? |
| Data Product | Can a shared product declare its owner, intended use, access policy and version for operational or regulatory use? |
| Integration | Can the model distinguish messages, business events, transfers and acknowledgments for reconciliation across organizations? |
| Logical Model | Can the information model distinguish contracts, nominations, movements, title, custody, measurement bases, and corrections? |
| Technical Graph | Can lineage distinguish design-time mappings from observed runs and retain evidence of corrections and restatements? |

For each proposed addition, record the exact current gap and a competency question that exposes it. Read the primary source and record the edition or filing date, exact passage, and limits of applicability. Use an applicable standard or three independent companies for industry-wide claims. Carry jurisdiction, product, ownership, and reporting conditions into the model when they matter. Record the decision and validation result before counting coverage as complete.

The review is open. The final coverage register and its approval follow evidence review and validation under [GOAL.md](../GOAL.md).

## First evidence checks

### EU renewable fuel traceability

The working Core and KPI modules already represent the U.S. Renewable Fuel Standard and its Renewable Identification Numbers. The EU has a separate traceability workflow. Article 31a(2) of Directive (EU) 2018/2001 requires Member States to require relevant economic operators to enter accurate transaction data and fuel sustainability characteristics, including life-cycle greenhouse gas emissions, from production through placement on the EU market. Core's Manage Renewable Feedstock Traceability and Carbon-Intensity Evidence (DSBP-P-000365) covers the feedstock evidence behind a producer's registrations and pathways. The EU transaction record also covers the transfer of fuel and its attributes through placement on the EU market. The current Core and Logical Model have no Union Database or Proof of Sustainability term. [Renewable Energy Directive, consolidated 16 July 2024, Article 31a](https://eur-lex.europa.eu/eli/dir/2018/2001/2024-07-16/eng) · [European Commission Union Database guidance](https://energy.ec.europa.eu/topics/renewable-energy/bioenergy/biofuels/union-database-liquid-and-gaseous-renewable-and-recycled-carbon-fuels_en)

Article 18 and Annex I of Implementing Regulation (EU) 2022/996 distinguish information conveyed through the supply chain from data specific to a transaction. Supply-chain information includes the scheme, Proof of Sustainability number, raw material, countries of raw material origin and fuel production, and sustainability and emissions characteristics. Transaction data include supplier, buyer, loading date, loading and delivery locations, volume and, for fuel, energy quantity. Article 19 allows a mass balance system that mixes materials or fuels with different characteristics and accounts for their quantities and attributes. A recorded characteristic can therefore follow an accounted consignment through a permitted mixture. Proof of Sustainability is an operator's declaration of compliance for a specific quantity, based on a certification body's certificate under a voluntary scheme. Keep the declaration, its quantity, the underlying certificate, and the physical movement distinct. [Implementing Regulation (EU) 2022/996, consolidated 24 February 2025, Articles 2(23), 18–19 and Annex I](https://eur-lex.europa.eu/eli/reg_impl/2022/996/2025-02-24/eng)

The October 2026 amendment moves the date for the Article 11(1) certification-body accreditation requirement to 1 January 2028. The transaction-recording requirement comes from Article 31a(2) of the directive. Record the legal basis and the scope of any implementation dates separately. [Implementing Regulation (EU) 2026/2470, Article 1](https://eur-lex.europa.eu/eli/reg_impl/2026/2470/oj/eng)

Draft competency question. For an in-scope liquid transport biofuel transaction placed on the EU market, which economic operator records it, what fuel quantity is recorded, and which Proof of Sustainability identifier and greenhouse gas value are associated with the consignment?

Test the question against the existing Core and Logical Model before adding terms. A candidate Core process records the sustainability information that accompanies transfers through the supply chain. Keep the operator's recording work distinct from verification by the scheme or certification body. The Logical Model can test whether it can distinguish the transaction, consignment, proof, and mass-balance record. Use the EU as a jurisdiction example of transaction-level sustainability reporting. Check which existing process can supply the transaction details before adding a new leaf.

The KPI module already has fuel carbon intensity in grams of carbon dioxide equivalent per megajoule, with a definition tied to an annual program benchmark. Test whether the EU Annex V method fits that measure as a method variant once the definition separates the basic ratio from benchmark use. Annex V Part C points 3(a) and 19 separately define transport-biofuel greenhouse gas emissions savings as the difference between the fossil comparator and the fuel's emissions, divided by the fossil comparator. The comparator for this calculation is 94 gCO₂e/MJ. Test that the model keeps the emissions ratio, the comparator and the derived savings distinct. [Renewable Energy Directive, Annex V Part C](https://eur-lex.europa.eu/eli/dir/2018/2001/2024-07-16/eng#anx_V)

#### Transfer evidence across fuel programs

The Core's Trade Capture process (DSBP-P-000250) records executed trades. Its reporting children for creation and continuation data (DSBP-P-000252 and DSBP-P-000277) address swap data repositories. Manage Environmental Credits and Clean-Fuel Incentives (DSBP-P-000347) handles credit instruments. The feedstock process (DSBP-P-000365) covers records behind fuel pathways. None of these scopes states the ongoing work of sending and recording fuel sustainability evidence through transfer and market placement.

Compare the work and data in each program before choosing a Core process name and parent.

- The EU evidence above describes documenting and transmitting both fuel sustainability characteristics and transaction data between operators under Article 18. The operator's duty under Article 31a(2) follows its own scope. [Implementing Regulation (EU) 2022/996, Article 18 and Annex I](https://eur-lex.europa.eu/eli/reg_impl/2022/996/2025-02-24/eng#art_18)
- The U.S. Renewable Fuel Standard requires a transferor to provide applicable documents on covered transfers of fuel or separated Renewable Identification Numbers. The documents identify the parties, date and relevant volumes or RIN attributes. Recordkeeping duties differ by actor. This supports recording and transferring program-specific information with the transaction. It supplies no EU Proof of Sustainability or life-cycle emissions requirement for those documents. [40 CFR 80.1453(a)](https://www.ecfr.gov/current/title-40/section-80.1453) · [40 CFR 80.1454](https://www.ecfr.gov/current/title-40/section-80.1454)
- California's Low Carbon Fuel Standard uses a product transfer document for a conditional transfer of credit or deficit generator status with liquid fuel ownership and cites section 95491.1(b)(1) for its contents. The regulation also covers producers that label fuel with a life-cycle carbon intensity and reporting entities that use the value. This supports treating the reporting responsibility, transfer record, and carbon intensity as separate facts. [California Air Resources Board, OAL-approved text dated 11 August 2025](https://ww2.arb.ca.gov/sites/default/files/2025-08/2025_lcfs_fro_oal-approved_unofficial_08112025.pdf)

The tested Logical Model export can carry the four distinct records. A reusable process should leave the required data, reporting route, and responsible actor to the applicable program and transaction. Placement and the KPI changes are open. [Logical Model example](../batches/B61-logical-model/README.md#fuel-sustainability-evidence)

### Multimodal fuel movements

The transport code list already includes rail, pipeline, truck and terminal transfer. The EIA describes ethanol arriving by rail and gasoline by pipeline for terminal blending, with finished gasoline leaving by truck. The report's 95% rail share applies to U.S. fuel ethanol deliveries between regions in the first half of 2022.

Draft competency question: Which legs carried the ethanol and the gasoline into the terminal, what activity created finished gasoline, and which leg delivered the finished gasoline to retail?

Use this example to check the Logical Model and the Commercial Hydrocarbon Lifecycle. Add a mode only if a source demonstrates that the current code list cannot express it.

[U.S. Energy Information Administration, 18 October 2022](https://www.eia.gov/TODAYINENERGY/detail.php?id=54279)

### Process safety measures

The working KPI module already distinguishes the Tier 1 and Tier 2 event counts and rates and specifies work hours in the rate definitions. Check that population boundaries and excluded categories can be represented for each publication before proposing a new measure. The current review found no need for duplicate count or rate concepts.

### Mode-specific work in the logistics additions

The new logistics processes give the Transport Mode review concrete candidates. The rail tank car process uses work specific to rail, including securing tracks and preventing car movement. The marine dock process covers a transfer between a vessel and shore. The truck services process covers cargo tank trucks. The loading rack process can serve trucks and railcars, so the presence of either vehicle does not by itself justify assigning its mode to the process.

The U.S. sources establish specific operations within their jurisdiction and scope. Section 174.67 covers tank car unloading and specifies controls for transloading. Section 154.100 covers facilities capable of transferring oil or hazardous materials in bulk to or from qualifying vessels. Section 177.834(i) governs attendance at cargo tank loading and unloading, with exceptions. The references support reviewing placements for the new processes. The eight removals approved for the merged trading processes remain separate decisions.

[49 CFR 174.67](https://www.ecfr.gov/current/title-49/section-174.67) · [33 CFR 154.100](https://www.ecfr.gov/current/title-33/section-154.100) · [49 CFR 177.834](https://www.ecfr.gov/current/title-49/section-177.834)

### Market assessment corrections

The Market Data module records when an assessment applies, its delivery period, and the methodology version. Its closed observation shape has no field for the issuance time or a link to a prior issued record. DSBP-DEC-0057 left correction status in the company layer based on evidence from one agency. The sources below support checking whether the reference module should also describe the timing and lineage of published corrections. [Market Data shapes](../ontology/market-data/market-data-shapes.ttl) · [Decision register](../registers/decision-register.md)

- Platts corrects material errors using information available when the assessment was determined. It typically issues a subscriber note. Its November 10 notice identifies November 9 as the assessment date and lists the original and corrected values for the same symbols. Its July 1 note corrects an intraday assessment for three forward delivery months on the same day. The notice date alone cannot order two versions published that day. [Platts Assessments Methodology Guide, June 2026, Part V, p. 14](https://www.spglobal.com/content/dam/spglobal/ci/en/documents/platts/en/our-methodology/methodology-specifications/platts-assessments-methodology-guide.pdf) · [Brazilian gasoline correction, November 10, 2026](https://www.spglobal.com/energy/en/pricing-benchmarks/our-methodology/subscriber-notes/111026-platts-corrects-brazilian-gasoline-assessments-for-nov-9) · [Singapore gasoline swaps correction, July 1, 2026](https://www.spglobal.com/energy/en/pricing-benchmarks/our-methodology/subscriber-notes/070126-platts-corrects-july-1-intraday-asian-fob-sing-92-ron-gasoline-aug-sep-oct-swaps)
- Argus US Products describes corrections after publication for clerical or calculation errors and misapplied methodology. It distinguishes these corrections from reassessing a past market with later information. Its time limits describe how it handles erroneous submissions in this publication. [Argus US Products methodology, November 2026, Corrections to assessments](https://www.argusmedia.com/-/media/project/argusmedia/mainsite/english/documents-and-files/methodology/argus-us-products.ashx)
- OPIS documents a correction process in its general spot assessment methodology. The separate OPIS Benchmark Administration B.V. policy provides for notice to subscribers and permits a correction in the next publication without reissuing the original. That policy also permits certain historical data adjustments without a correction notice. [OPIS Spot Price Assessment General Methodology, August 2026, pp. 4–5](https://www.opis.com/wp-content/uploads/2026/08/OPIS-Spot-Price-Assessment-General-Methodology.pdf) · [OPIS Benchmark Administration B.V. Price Assessment Corrections Policy, version 0.1, paragraphs 4, 12, 15 and 19](https://www.opis.com/wp-content/uploads/2023/09/OPIS-BENCHMARK-ADMINISTRATION-B.V-Price-Assessment-Corrections-Policy.pdf)

The EIA Petroleum Marketing Monthly illustrates a separate case. It can revise preliminary survey estimates after receiving late or revised responses. Keep statistical revisions distinct from assessment corrections. Argus also notes that data delivery timing can vary by channel. If the question specifies a channel, its cutoff needs evidence for that channel. [EIA Petroleum Marketing Explanatory Notes, Revision error and Table EN3](https://www.eia.gov/petroleum/marketing/monthly/pdf/enote.pdf) · [Argus Global Compliance Policy, May 2026, Corrections policy and Recall/reissue of publications](https://www.argusmedia.com/-/media/project/argusmedia/mainsite/english/documents-and-files/governance-and-compliance/global-compliance.pdf?hash=3467E95703601276521CCD55A394C8A2&rev=5f4da510c82d4bc9829f151f25e8ae4b)

The candidate distinction is between the time an assessment applies, the delivery period and the time a particular version becomes available from the publisher. Keep publication evidence with each version. Record a correction link when the evidence identifies the record it corrects. A subscriber notice can supply evidence of a correction. Use its time as the value's publication time only when the source supports that inference. A local ingestion time answers a separate question about what a recipient had received.

Draft competency question. For one publisher, series, price kind, assessment time and delivery period, which issued record was available at the cutoff? Test two synthetic records for the same assessment at 14:00 UTC. The original is issued at 14:10 UTC and the correction at 16:00 UTC on the same day. The 15:00 UTC lookup should return the original record. The 16:30 UTC lookup should return the correction. Test an unrelated series and price kind. If the exercise removes the correction's exact time and supplies only its date, a cutoff within that day cannot resolve which version was available without better evidence.

The stand-in approved the separate profile in DSBP-DEC-0170. The existing observation question and shape stay in force. The profile will carry publication metadata and a reference to an external price record. A synthetic fixture can test the lookup without distributing publisher prices. Implementation is open.
