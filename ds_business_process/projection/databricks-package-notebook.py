# Databricks notebook source
# Check or maintain an indexed RDF package.
# Start with a fresh Python session and the dependencies in the projection guide.
# The default action checks the table. Select a write action after approval.

dbutils.widgets.dropdown("action", "check", ["check", "first-load", "replace", "reset"])
for parameter in ("source_checkout", "bundle", "index", "target_table", "previous_bundle", "previous_index",
                  "model_dataset", "model_sha256", "previous_model_dataset", "previous_model_sha256"):
    dbutils.widgets.text(parameter, "")

# COMMAND ----------

import json
from pathlib import Path
import sys


def required_setting(name):
    value = dbutils.widgets.get(name).strip()
    if not value:
        raise ValueError(f"Set {name} before running this cell.")
    return value


def model_settings(prefix=""):
    path_key, hash_key = prefix + "model_dataset", prefix + "model_sha256"
    path = dbutils.widgets.get(path_key).strip()
    digest = dbutils.widgets.get(hash_key).strip()
    if bool(path) != bool(digest):
        raise ValueError(f"Set both {path_key} and {hash_key}.")
    return {path_key: Path(path), hash_key: digest} if path else {}


action = required_setting("action")
if action not in {"check", "first-load", "replace", "reset"}:
    raise ValueError("Select a supported action.")

source = Path(required_setting("source_checkout")) / "ds_business_process/batches/B72-release-package-inputs"
module_path = (source / "load_databricks_first.py").resolve(strict=True)
bundle = Path(required_setting("bundle"))
index = Path(required_setting("index"))
target_table = required_setting("target_table")
options = model_settings()
if action == "replace":
    options.update({
        "previous_bundle": Path(required_setting("previous_bundle")),
        "previous_index": Path(required_setting("previous_index")),
    })
    options.update(model_settings("previous_"))

original_path = list(sys.path)
try:
    sys.path.insert(0, str(module_path.parent))
    import load_databricks_first as operations

    if Path(operations.__file__).resolve() != module_path:
        raise RuntimeError("Restart Python before using another source checkout.")
    operation = {
        "check": operations.check_table,
        "first-load": operations.load_first,
        "replace": operations.replace_verified,
        "reset": operations.reset_verified,
    }[action]
    passed, report = operation(spark, bundle, index, target_table, **options)
finally:
    sys.path[:] = original_path

print(json.dumps(report, indent=2))
if not passed:
    raise RuntimeError("The Databricks operation did not verify.")
