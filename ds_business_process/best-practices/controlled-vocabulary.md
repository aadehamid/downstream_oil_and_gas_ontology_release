# Build a controlled vocabulary

Give each meaning a stable identifier and a label people can use. Keep source-system keys in a separate crosswalk. This lets a downstream business search for “customer” without treating a buyer, an invoice recipient or a terminal authorization as the same thing. [Four-step diagram](controlled-vocabulary-end-to-end.png)

The terminal example uses synthetic source records. Labels for reference roles come from the Party module. Apply the same method to another subject using its own terms and evidence. [Party module](../ontology/party/README.md) · [Ontology skill](../../skills/ontology/SKILL.md)

## Collect terms and evidence

Define the decisions the vocabulary must support. In this example, a billing analyst needs to identify who pays an invoice. Terminal staff need to identify who can load and the site where loading occurs. Collect source strings from contracts, invoices, authorization records, tickets, forms and reports. Record the system, dataset, field, key, version or effective date, and the evidence for its meaning. Count or sample source usage to find competing interpretations.

A field named `customer_id` tells you what to investigate. Ask which transaction or account role it identifies, where that interpretation applies, and who can confirm it. If the evidence cannot establish the role, keep the record unresolved. The team that owns the source confirms the field's context. The vocabulary owner approves the meaning and the label.

## Approve the meaning

Group occurrences by what each one means. Write the definition and scope note before approving the label. Use an existing stable concept identifier when the meaning already matches. Give a new meaning its own identifier. A label correction leaves the identifier in place. A split or merge needs a decision and a trace from the prior identifiers.

| Source term or question | Reference target | Scope for this example |
|---|---|---|
| Sold-to or the party that buys | Buyer, `party-role/sold-to` | The party the sale is made to. |
| Payer or who settles the invoice | Payer, `party-role/payer` | The party that pays the invoices of an account. |
| Bill-to or who receives the invoice | Invoicee, `party-role/bill-to` | The party that receives the invoices of an account. |
| Who can load at the terminal | Loading-Authorized Party, `party-role/loading-authorized-party` | The party that holds loading permission for a period. The permission has its own record. |
| Ship-to or the location of delivery | Site, `Site` | The physical location. The party that receives product there can hold the Consignee role. |

The four role identifiers are relative to `https://w3id.org/ds-bp/ontology/`. The Site target is a class. Keep its use in an operational data map distinct from the list of party roles. [Party vocabulary](../ontology/party/party.ttl)

For a SKOS concept, record `skos:prefLabel`, `skos:definition` and the scope note where the boundary needs explanation. Use `skos:altLabel` for another label that means the same concept. SKOS allows at most one preferred label per resource per language tag. A single lexical label on a resource cannot serve in two of the preferred, alternative or hidden label properties. A project may impose stronger rules about duplicate labels across concepts. Record search terms that can name several concepts in a separate discovery index so the reader sees each possible meaning. [SKOS lexical labels](https://www.w3.org/TR/skos-reference/#labels) · [SKOS documentation properties](https://www.w3.org/TR/skos-reference/#notes)

## Map and test local keys

Record one row per source system, dataset, field and key within the effective scope you reviewed. Store the mapping in the consuming project. Assign a target only after the evidence identifies the meaning. Keep the same local code in separate rows when it occurs in fields with different meanings. Keep mapped, unresolved and out-of-scope outcomes explicit.

| System and dataset | Field | Local key | Outcome | Evidence for the example |
|---|---|---|---|---|
| Order system, partner fields | `sold_to` | `1000123` | Buyer | The order names the party that buys. |
| Order system, partner fields | `bill_to` | `1000123` | Invoicee | The invoice routing record names its recipient. |
| Billing system, invoice accounts | `payer` | `PAY-42` | Payer | The settlement agreement assigns payment responsibility. |
| Terminal system, loading permits | `authorized_party` | `LOAD-8` | Loading-Authorized Party | The permit names the party, terminal and dates. |
| Terminal system, delivery instructions | `ship_to` | `SITE-3` | Site | The instructions name the destination location. |
| Warehouse, customer dimension | `customer_id` | `1000123` | Unresolved | The field gives no transaction role. |

If you align concepts across published schemes, state what the mapping claims and record its public evidence. A SKOS mapping links meanings. Keep local identifiers in the source crosswalk even when the same text also happens to be a genuine label. [SKOS mapping properties](https://www.w3.org/TR/skos-reference/#mapping)

Give search and reporting different entry points. Search takes a word or a code and returns possible meanings with a match type and context. Reporting uses only the reviewed field and effective scope that support the metric's population and grouping. For an unbilled amount grouped by payer, use the recorded payer relationship and the approved measure definition. A search match for “customer” cannot supply the grouping key.

In this small SQL example, the same search word returns two candidates. A contextual search resolves `1000123` as Buyer in the order system's `sold_to` field. The warehouse field remains visible in the crosswalk as unresolved.

```sql parse
WITH vocabulary(term_id, label) AS (
  VALUES ('sold-to', 'Buyer'), ('bill-to', 'Invoicee'),
         ('loading-authorized-party', 'Loading-Authorized Party')
), search_terms(word, term_id) AS (
  VALUES ('customer', 'sold-to'), ('customer', 'loading-authorized-party')
), source_map(system_name, dataset_name, field_name, local_key, term_id) AS (
  VALUES ('orders', 'partners', 'sold_to', '1000123', 'sold-to'),
         ('orders', 'partners', 'bill_to', '1000123', 'bill-to'),
         ('warehouse', 'customers', 'customer_id', '1000123', NULL)
), lookup(input_word, system_name, dataset_name, field_name) AS (
  VALUES ('customer', NULL, NULL, NULL),
         ('1000123', 'orders', 'partners', 'sold_to'),
         ('1000123', 'warehouse', 'customers', 'customer_id')
)
SELECT q.input_word, v.label, 'search term' AS match_kind
FROM lookup q JOIN search_terms s ON lower(q.input_word) = lower(s.word)
JOIN vocabulary v ON v.term_id = s.term_id
WHERE q.system_name IS NULL
UNION ALL
SELECT q.input_word, v.label,
       CASE WHEN v.term_id IS NULL THEN 'unresolved' ELSE 'local key' END
FROM lookup q JOIN source_map m ON m.system_name = q.system_name
    AND m.dataset_name = q.dataset_name AND m.field_name = q.field_name AND m.local_key = q.input_word
LEFT JOIN vocabulary v ON v.term_id = m.term_id
ORDER BY input_word, match_kind, label;
```

Test the same digits in different fields, an unknown key and an ambiguous search word. Verify that the reporting path can use the accepted payer relationship and that unresolved or out-of-scope records do not receive a certified role by default. Check concept scheme membership with the module's shapes and replay the competency questions that rely on the vocabulary. [Release checks](../validation/README.md) · [Competency regression](../regression/README.md)

## Release and maintain the vocabulary

Keep the approved terms, aliases or search entries, contextual crosswalk, unresolved evidence and decision log together. Assign owners for intake, approval, versioning and retirement. Save the old label or mapping and the reason it changed. Re-run the existing lookups and affected questions when a change moves a term, splits it, merges it or changes the approved mapping. Stop the vocabulary pass when every in-scope meaning has an approved identifier and definition, each relevant key has a recorded outcome, and ambiguous searches and reporting filters pass their checks.
