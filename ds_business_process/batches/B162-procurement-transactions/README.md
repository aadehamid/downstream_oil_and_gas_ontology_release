# Purchase orders, goods receipt and service confirmation

The delegated review of `10064aeb` approved two candidate scopes under Procurement & Supply Chain (Goods and Services). Issue and Maintain Purchase Orders covers approved requirements, supplier confirmations, authorized changes and order exceptions. Receive Goods and Confirm Services covers delivery, required checks, completed service evidence and discrepancies. Applicable order and contract terms govern acceptance. See the [source passages and scope](../../research/module-coverage-review.md#purchase-orders-receipt-and-supplier-invoices).

## Expected results

The parent returns four active Level 2 children. Source and Contract Goods and Services and Manage Suppliers and Contractors keep their IDs and parent. Issue and Maintain Purchase Orders and Receive Goods and Confirm Services each have one parent, one approved definition and the cited sources for their own activity. The Core replay preserves all existing triples.

Check these cases before staging the package.

| Input | Expected process scope |
| --- | --- |
| A supplier confirms a delivery date and requests a price change. | Order maintenance records the confirmation. The assigned authority approves an applicable amendment or order change. |
| A supplier confirms a full order and delivers part of it. | Receipt records what arrived and any discrepancy. An order confirmation alone supplies no receipt evidence. |
| A contractor completes work on a service milestone. | Service confirmation records the work and applies the applicable acceptance rules. |
| The buyer checks an invoice against the order and applicable receiving evidence. | Payables validation remains outside these two process definitions. |
| Supply & Trading buys refinery feedstock. | The existing hydrocarbon procurement scope applies. |

Run the packaged hierarchy queries and check the named parent and the exact two additions. Review any changes in the questions that report missing planned inputs and outputs, data products, versioned identifiers and citations. Only introduce flow relationships supported by evidence. Check the packaged Core shapes, rerun the full competency suite and compare the versioned package against its recorded source commit.
