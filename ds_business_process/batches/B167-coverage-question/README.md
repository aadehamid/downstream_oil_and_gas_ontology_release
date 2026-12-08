# Coverage register competency question

Q66 lists the working coverage status and evidence links for each active Level 1 process area. The coverage register supplies the statuses. Its fixture is used only for regression queries and does not form part of the Core vocabulary.

After editing the coverage table, run `uv run --no-project --with rdflib==7.6.0 python ds_business_process/batches/B167-coverage-question/build_fixture.py` from the repository root.

Review the expected Q66 rows against the register and replay them on the assembled package. A missing row or mismatched area label leaves the status and evidence blank in the query. The batch also checks the reverse direction to catch rows for inactive or missing areas. The owner records approval in the decision register.
