# Expected results

Compare every typed `series/` and `leg/` term in the frozen Market Data release with the term map. Exactly four compiled terms trace to the canonical CME recipe and its component legs.

Of the other 39 terms, 13 trace to the public qualification fixture. Every public recipe and component note identifies an exact fixture IRI and the existing source checks still apply. The remaining 26 terms trace to the protected predecessor. The public schema and fixture must use neither the 39 original IRIs nor their direct neutral-namespace counterparts.

The trace preserves each leg's predecessor recipe and corroborates the corresponding price-definition role and volume for the public examples. Do not assert identity between the public fixtures and the baseline terms.
