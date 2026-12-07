"""Compare or update one reviewed Neo4j overlay inside a Neo4j transaction."""

from dataclasses import dataclass
from hashlib import sha256
import json


READ_NODES = """
MATCH (node:LogicalModel)
RETURN labels(node) AS labels, properties(node) AS props
"""

# Read inbound and outbound relationships so that an out-of-scope relationship
# causes drift and prevents removal of the nodes to which it is attached.
READ_EDGES = """
MATCH (source)-[edge]->(target)
WHERE source:LogicalModel OR target:LogicalModel
RETURN source.uri AS s, type(edge) AS t, target.uri AS o,
       target:Resource AS ontology, properties(edge) AS p,
       source:LogicalModel AS owned_source
"""

READ_MARKERS = """
MATCH (marker:LogicalModelMarker)
OPTIONAL MATCH (marker)-[edge]-()
WITH marker, count(edge) AS linked
RETURN labels(marker) AS labels, properties(marker) AS props, linked
"""

CREATE_EDGES = """
UNWIND $rows AS row
MATCH (source:LogicalModel {uri: row.s}), (target {uri: row.o})
WHERE (row.ontology AND target:Resource AND NOT target:LogicalModel)
   OR (NOT row.ontology AND target:LogicalModel AND NOT target:Resource)
CREATE (source)-[edge:$(row.t)]->(target)
SET edge = row.p
RETURN count(edge) AS made
"""


@dataclass(frozen=True)
class Overlay:
    label: str
    marker_label: str
    binding_fields: tuple[str, ...]

    def query(self, template):
        return template.replace("LogicalModelMarker", self.marker_label).replace("LogicalModel", self.label)


MODEL = Overlay("LogicalModel", "LogicalModelMarker", ("model_dataset_sha256",))
TECHNICAL = Overlay("Tech", "TechGraphMarker",
                    ("technical_dataset_sha256", "reference_sha256", "loadable_sha256", "graph"))


class ModelRehearsalError(ValueError):
    """An overlay rehearsal condition safe to include in the operator report."""


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def fingerprint(nodes, edges):
    nodes = sorted(encode({**node, "labels": sorted(node["labels"])}) for node in nodes)
    edges = sorted(map(encode, edges))
    return sha256(encode([nodes, edges]).encode()).hexdigest()


def marker(plan, *, overlay=MODEL):
    return {
        "source_commit": plan["source_commit"],
        **{field: plan[field] for field in overlay.binding_fields},
        "content_sha256": fingerprint(plan["nodes"], plan["edges"]),
    }


def expectation(plan, *, overlay=MODEL):
    return {"marker": marker(plan, overlay=overlay), "node_count": len(plan["nodes"]), "edge_count": len(plan["edges"])}


def observe(tx, *, overlay=MODEL):
    nodes = tx.run(overlay.query(READ_NODES)).data()
    edges = tx.run(overlay.query(READ_EDGES)).data()
    markers = tx.run(overlay.query(READ_MARKERS)).data()
    inbound = [edge for edge in edges if not edge.pop("owned_source")]
    marker_valid = (
        len(markers) == 1
        and markers[0]["labels"] == [overlay.marker_label]
        and markers[0]["linked"] == 0
    )
    return {
        "empty": not nodes and not edges and not markers,
        "marker": markers[0]["props"] if marker_valid else None,
        "content_sha256": fingerprint(nodes, edges),
        "node_count": len(nodes),
        "edge_count": len(edges),
        "inbound": bool(inbound),
    }


def matches_expectation(observed, expected):
    return (observed.get("inbound") is False and observed.get("empty") is False
            and observed.get("marker") == expected["marker"]
            and observed.get("content_sha256") == expected["marker"]["content_sha256"]
            and all(type(observed.get(key)) is int and observed[key] == expected[key]
                    for key in ("node_count", "edge_count")))


def matches(observed, plan, *, overlay=MODEL):
    return matches_expectation(observed, expectation(plan, overlay=overlay))


def confirm_reference(tx, database_id, reference_hash, observe_reference):
    actual_id = tx.run("CALL db.info() YIELD id RETURN id").single(strict=True)["id"]
    if actual_id != database_id:
        raise ModelRehearsalError("Neo4j database identity differs from the selected rehearsal.")
    actual_hash, _, _, _ = observe_reference(tx)
    if actual_hash != reference_hash:
        raise ModelRehearsalError("Neo4j reference projection differs from the verified selection.")
    return actual_id, actual_hash


def technical_namespace(graph):
    base, separator, capture = graph.rpartition("/observations/")
    if not base or not separator or not capture:
        raise ModelRehearsalError("Use a capture-scoped Technical Graph IRI.")
    return base


def confirm_technical_selection(plan, previous):
    namespace = technical_namespace(plan["graph"])
    if previous is None:
        return
    same_namespace = namespace == technical_namespace(previous["graph"])
    same_reference = all(plan[key] == previous[key]
                         for key in ("source_commit", "reference_sha256", "loadable_sha256", "preview"))
    if not same_namespace or not same_reference:
        raise ModelRehearsalError("Use the same deployment namespace and reference package for replacement.")


def confirm_companion(tx, expected):
    observed = observe(tx)
    if (expected is None and not observed["empty"]) or (expected is not None and not matches(observed, expected)):
        raise ModelRehearsalError("The fixed Logical Model differs from the selected rehearsal.")
    return observed


def operate(tx, action, plan, *, database_id, reference_hash, observe_reference, previous=None,
            overlay=MODEL, model_companion=None):
    """Run against verified plans in an exclusive writer window.

    The caller verifies package and overlay file digests and handles commit and
    rollback. The reference hash covers only Resource nodes and their links.
    """
    if action not in {"check", "load", "replace", "reset"}:
        raise ModelRehearsalError(f"Unknown model operation {action!r}.")
    if (action == "replace") != (previous is not None):
        raise ModelRehearsalError("Replacement requires exactly one verified previous overlay.")
    if any(type(edge.get("ontology")) is not bool for edge in plan["edges"]):
        raise ModelRehearsalError("Every overlay relationship must identify whether it ends at a reference node.")
    if overlay == TECHNICAL:
        confirm_technical_selection(plan, previous)
    reference_observed = confirm_reference(tx, database_id, reference_hash, observe_reference)
    companion_observed = confirm_companion(tx, model_companion) if overlay == TECHNICAL else None
    before = observe(tx, overlay=overlay)
    current = matches(before, plan, overlay=overlay)
    if action == "check":
        state = "current" if current else ("empty" if before["empty"] else "different")
        result = {"changed": False, "state": state, **before}
        if companion_observed is not None:
            observed_id, observed_hash = reference_observed
            result.update(model_companion=companion_observed, database_id=observed_id, reference_hash=observed_hash)
        return result
    if current and action in {"load", "replace"}:
        return {"changed": False, "state": "current", **before}
    if before["empty"] and action == "reset":
        return {"changed": False, "state": "empty", **before}
    if action == "load" and not before["empty"]:
        raise ModelRehearsalError("First model load requires an empty overlay.")
    if action == "replace" and not matches(before, previous, overlay=overlay):
        raise ModelRehearsalError("Replacement requires the previous overlay to match.")
    if action == "reset" and not current:
        raise ModelRehearsalError("Reset requires the overlay to match.")

    # Use DELETE rather than DETACH DELETE for nodes. Any remaining links
    # prevent the transaction from committing.
    if not before["empty"]:
        tx.run(overlay.query("""
            MATCH (source:LogicalModel)-[edge]->(target)
            WHERE target:LogicalModel OR target:Resource
            DELETE edge
        """)).consume()
        tx.run(overlay.query("MATCH (node:LogicalModel) DELETE node")).consume()
        tx.run(overlay.query("MATCH (marker:LogicalModelMarker) DELETE marker")).consume()

    if action != "reset":
        tx.run("UNWIND $rows AS row CREATE (node:$(row.labels)) SET node = row.props",
               rows=plan["nodes"]).consume()
        made = tx.run(overlay.query(CREATE_EDGES), rows=plan["edges"]).single(strict=True)["made"]
        if made != len(plan["edges"]):
            raise ModelRehearsalError("Model relationships have a missing or ambiguous endpoint.")
        tx.run(overlay.query("CREATE (marker:LogicalModelMarker) SET marker = $props"),
               props=marker(plan, overlay=overlay)).consume()

    after = observe(tx, overlay=overlay)
    confirm_reference(tx, database_id, reference_hash, observe_reference)
    if overlay == TECHNICAL:
        confirm_companion(tx, model_companion)
    if action == "reset":
        if not after["empty"]:
            raise ModelRehearsalError("Model reset did not clear the overlay.")
        return {"changed": True, "state": "empty", **after}
    if not matches(after, plan, overlay=overlay):
        raise ModelRehearsalError("Neo4j model content differs from the verified plan.")
    return {"changed": True, "state": "current", **after}


def rehearse(session, initial, replacement, *, overlay=MODEL, **scope):
    """Exercise the verified overlay against a caller-provisioned disposable store."""
    if marker(initial, overlay=overlay) == marker(replacement, overlay=overlay):
        raise ModelRehearsalError("Use two different reviewed model selections for replacement.")

    def step(mode, selection, state, changed, **previous):
        run = session.execute_read if mode == "check" else session.execute_write
        report = run(operate, mode, selection, overlay=overlay, **scope, **previous)
        if report["state"] != state or report["changed"] != changed:
            raise ModelRehearsalError(f"Model rehearsal {mode} did not reach the required state.")
        return report

    def refuse(mode, selection, reason, **previous):
        try:
            session.execute_write(operate, mode, selection, overlay=overlay, **scope, **previous)
        except ValueError as error:
            if str(error) == reason:
                return
            raise
        raise ModelRehearsalError(f"Model rehearsal {mode} accepted a mismatched overlay.")

    evidence = {"initial_check": step("check", initial, "empty", False)}
    if overlay == TECHNICAL and scope.get("model_companion") is not None:
        try:
            session.execute_write(operate, "load", initial, overlay=overlay, **{**scope, "model_companion": None})
        except ModelRehearsalError as error:
            if str(error) != "The fixed Logical Model differs from the selected rehearsal.":
                raise
        else:
            raise ModelRehearsalError("The Technical Graph rehearsal accepted an unexpected Logical Model.")
        evidence["check_after_refused_companion"] = step("check", initial, "empty", False)
    edge = next((row for row in initial["edges"] if row["ontology"]), None)
    if edge:
        absent = "urn:dsbp:rehearsal:missing-model-target"
        dangling = {**initial, "edges": [*initial["edges"], {**edge, "o": absent}]}
        refuse("load", dangling, "Model relationships have a missing or ambiguous endpoint.")
        evidence["check_after_rolled_back_load"] = step("check", initial, "empty", False)
    evidence.update({
        "load": step("load", initial, "current", True),
        "repeat_load": step("load", initial, "current", False),
        "changed_selection": step("check", replacement, "different", False),
    })
    with session.begin_transaction() as tx:
        tx.run(overlay.query("CREATE (marker:LogicalModelMarker) SET marker = $props"),
               props=marker(initial, overlay=overlay)).consume()
        try:
            evidence["duplicate_marker_check"] = operate(tx, "check", initial, overlay=overlay, **scope)
            if evidence["duplicate_marker_check"]["state"] != "different":
                raise ModelRehearsalError("Model rehearsal did not detect a duplicate marker.")
        finally:
            tx.rollback()
    refuse("reset", replacement, "Reset requires the overlay to match.")
    evidence["replace"] = step("replace", replacement, "current", True, previous=initial)
    evidence["repeat_replace"] = step("replace", replacement, "current", False, previous=initial)
    refuse("replace", initial, "Replacement requires the previous overlay to match.", previous=initial)
    evidence["replacement_check"] = step("check", replacement, "current", False)
    evidence["reset"] = step("reset", replacement, "empty", True)
    evidence["repeat_reset"] = step("reset", replacement, "empty", False)
    return dict(evidence, refused_wrong_reset=True, refused_wrong_previous=True)
