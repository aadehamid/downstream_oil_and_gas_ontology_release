# Owner approval of the Market Data version path

Date: 2026-12-10

The migration audit accounted for all 1,004 predecessor files. Of the 352 approved exclusions and supersessions, 351 matched byte for byte. The remaining row points to the successor for `business_architecture/ontology/market-data/market-data.ttl`. Its target changed from `releases/market-data/1.0.0-rc.2/market-data.ttl` in the approved preview to `releases/market-data/1.0.0/market-data.ttl` in the issued cut. The audit verified that both paths identify the same ontology graph after removing the release header fields.

The alternatives were to approve the verified path change in the cut record or to submit a revised exclusion list for approval. The question asked in the release thread was:

> May I record that the approved Market Data successor can move from `1.0.0-rc.2/market-data.ttl` to `1.0.0/market-data.ttl` when the audit proves they are the same ontology graph?

The owner replied:

> I approve the verified Market Data version-path change

The audit compares the original approved CSV with the preview paths after verifying the preview and issued graphs. The final map records the issued path. [Migration audit](../../batches/B66-release-file-map/README.md)

The comparison used preview index SHA-256 `9c0154d16fd70b6df0965a290f0fd6c421937cb020c529a7d5e39682962e0073` and issued index SHA-256 `ac29aca73d27abcbc2a98231a346da3509d497f14749ee9ec9e476d2fc0a7452`.
