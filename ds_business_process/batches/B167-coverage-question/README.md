# Coverage register competency question

Q66 lists the working coverage status and evidence links for each active Level 1 process area. The coverage register supplies the statuses. Its fixture is used only for regression queries and does not form part of the Core vocabulary.

After editing the coverage table, run `uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B167-coverage-question/build_fixture.py` from the repository root.

Review the expected Q66 rows against the register and replay them on the assembled package. A missing row or mismatched area label leaves the status and evidence blank in the query. The batch also checks the reverse direction to catch rows for inactive or missing areas. The owner records approval in the decision register.

The same batch checks that the hierarchy evidence register covers every active Level 0–2 process exactly once. The ID, level, preferred label and direct parent must match Core. Each row needs a resolvable decision ID, public source address, verification date and stated claim. Review the sources and the decision authority separately. [Hierarchy evidence register](../../research/peer-hierarchy-evidence.csv)
