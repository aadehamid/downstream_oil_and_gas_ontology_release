# Apply the approved KPI process-link decisions

DSBP-DEC-0131 records 90 decisions. The original decision tables record 80 links with available targets, six awaiting other approved batches, and four that the owner chose to keep at their original processes. The historical tests start with Core before the B36 and B37 target processes. They reuse the bibliography available when the KPI inputs were reviewed. The fixture adds the 16 target processes for the original landing case.

On the current Core, B39 had already sent the crude oil acquired volume measure to its approved target. This batch applies the other 85 re-points and preserves the four declined links. The generated results record all 90 outcomes. The KPI waiting-list query expects no rows. A waiting note in the graph causes that test to fail.

The working builder uses the current Core and writes the KPI graph, manifest, links ledger, and regression answers together. It checks live process identities and approved labels for both new and already applied re-points. It checks each retained link against the graph and confirms the awaited target is absent. The two legal proceedings decisions name an approved target whose label differs from the original proposal.

The link builder uses B35's RDF graph directly. B35 gives each measure part, role, formula and population record a stable blank-node identifier. That keeps the same Turtle order through link migration. KPI edition labels carry the English language tag used by the source catalogue.

## Measure grain

DSBP-DEC-0188 records the calculation grain for the refinery fenceline benzene measure. The rule says the operator “shall determine the facility impact on the benzene concentration (Δc) for each 14-day sampling period”. It also says the operator “shall calculate the annual average Δc based on the average of the 26 most recent 14-day sampling periods.” Update the rolling result when the next period's results arrive. A report can use its own reporting calendar. [40 CFR 63.658(f)(1)–(2)](https://www.ecfr.gov/current/title-40/section-63.658)

The builder verifies that the measure cites the regulation. It writes the grain, its optional single-string constraint and the saved Q29 answer with the updated package hashes. A measure with no verified grain remains blank in Q29.
