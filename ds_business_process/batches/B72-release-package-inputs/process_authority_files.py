"""Build and verify the process-authority exports from indexed ontology graphs."""

import json
from pathlib import Path
import sys

from rdflib import Graph

from build_index import AUTHORITY_FILES

HERE = Path(__file__).resolve().parent
SOURCE = HERE.parents[1] / "process-authority"


def authority_bytes(root, inputs, read_file):
    sys.path.insert(0, str(SOURCE))
    try:
        from build_process_map import build_map
        from build_value_streams import build_documents
    finally:
        sys.path.remove(str(SOURCE))

    required = ("core", "lane", "value-stream", "data-product", "kpi")
    graphs = {
        name: Graph().parse(data=read_file(root, inputs[name]), format="turtle")
        for name in required
    }
    lanes = (SOURCE / "office_lanes.json").read_bytes()
    documents = build_documents(*(graphs[name] for name in ("value-stream", "core", "data-product", "kpi")))
    documents["downstream_process_map.json"] = build_map(graphs["core"], graphs["lane"], json.loads(lanes))
    output = {
        name: (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        for name, document in documents.items()
    }
    output["office_lanes.json"] = lanes
    output["schema/value_stream.schema.json"] = (SOURCE / "schema/value_stream.schema.json").read_bytes()
    bundle = {f"process-authority/{name}": content for name, content in output.items()}
    if set(bundle) != set(AUTHORITY_FILES):
        raise ValueError("The process authority output differs from the release artifact list.")
    return bundle
