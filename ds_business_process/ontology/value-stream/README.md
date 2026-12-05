# Value Stream module

The Value Stream module describes the Commercial Hydrocarbon Lifecycle and Order to Cash. A value stream orders its stages. Each step belongs to a stage, uses one capability and links to the Core process definitions it puts into practice. Those links let the same Core process support several steps without duplicating the process definition.

Use the [Commercial Hydrocarbon Lifecycle](../../process-authority/value_stream_commercial_lifecycle.json) to trace commercial activity from deal planning and execution through settlement. Use [Order to Cash](../../process-authority/value_stream_order_to_cash.json) to trace the customer order and its fulfillment through payment. Follow the stage sequence within each stream. Follow explicit flow records to trace a handoff between steps. A step's position in a stage does not establish a handoff.

## Files

| File | Use |
|---|---|
| [value-stream.ttl](value-stream.ttl) | Read the vocabulary, stream definitions, sources and relationships. |
| [value-stream-shapes.ttl](value-stream-shapes.ttl) | Validate the RDF with SHACL. Load the dependencies listed in the manifest for checks that resolve references across modules. |
| [manifest.json](manifest.json) | Check the module version, dependencies and decision IDs in the [decision register](../../registers/decision-register.md). |
| [value_stream.schema.json](../../process-authority/schema/value_stream.schema.json) | Validate the structure of the two JSON exports. |
| [value-stream-predecessor-gaps.csv](../../migration/value-stream-predecessor-gaps.csv) | Trace the eight notes from the 1.2 exports to their migration records. |

## Regenerate and verify the exports

Run from the repository root in a Python environment with `rdflib` installed.

```sh usage=ds_business_process/process-authority/build_value_streams.py
python ds_business_process/process-authority/build_value_streams.py
```

The builder reads the working RDF for Value Stream, Core, Data Product and KPI. It writes both JSON files to `ds_business_process/process-authority/`. To compare an export from packaged RDF, pass `--ontology-root` for a folder with each input at `<module>/<module>.ttl` and `--out-dir` for the comparison files. The exports carry the supported links in the input graph. Consult the manifest for relationships awaiting integration.

Run competency question 10 to check which Core processes the two streams use. [Question 10a](../../regression/queries/q10a-capability-processes.rq) groups the processes by capability. [Question 10b](../../regression/queries/q10b-value-stream-processes.rq) groups them by stream. The [batch record](../../batches/B34-value-stream-module/README.md) describes the locked answers and the original migration design.
