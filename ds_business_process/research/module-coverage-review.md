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

The working Core and KPI modules already represent the U.S. Renewable Fuel Standard and its Renewable Identification Numbers. The European Commission's Union Database description identifies a separate EU workflow. In-scope economic operators record transaction data. The database also records certified sustainability characteristics and greenhouse gas emissions values for covered volumes. The current Core and Logical Model have no Union Database term or Proof of Sustainability term.

Draft competency question: For an in-scope renewable fuel transaction on the EU market, which economic operator records the transaction, and which sustainability characteristics and emissions values are attributed to the certified volume?

Review the legal scope before adding Core process and Logical Model terms. Keep the EU evidence and its reporting artifacts distinct from U.S. RIN generation, separation, trade, and retirement.

[European Commission, Union Database, sections on sustainability data and access](https://energy.ec.europa.eu/topics/renewable-energy/bioenergy/biofuels/union-database-liquid-and-gaseous-renewable-and-recycled-carbon-fuels_en)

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
