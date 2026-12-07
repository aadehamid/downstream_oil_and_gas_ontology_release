"""Read Genie configuration as deployment evidence without sending questions or running SQL."""

import json


def configured_text(value):
    if isinstance(value, str):
        return value
    if isinstance(value, list) and all(isinstance(part, str) for part in value):
        return "".join(value)
    raise ValueError("Expected a string or a list of text fragments.")


def definition_evidence(document):
    sources = document.get("data_sources", {})
    instructions = document.get("instructions", {})
    snippets = instructions.get("sql_snippets", {})
    return {
        "data_sources": [
            {"kind": kind, "identifier": configured_text(item["identifier"])}
            for key, kind in (("tables", "table"), ("metric_views", "metric_view"))
            for item in sources.get(key, [])
        ],
        "snippets": {
            kind: [
                {"id": item.get("id"), "title": configured_text(
                    item.get("display_name") or item.get("alias") or item.get("id") or ""
                ), "sql": configured_text(item["sql"])}
                for item in snippets.get(kind, [])
            ]
            for kind in ("filters", "expressions", "measures")
        },
        "examples": [
            {"id": item.get("id"), "question": configured_text(item["question"]),
             "sql": configured_text(item["sql"])}
            for item in instructions.get("example_question_sqls", [])
        ],
    }


def visible_space_ids(genie):
    identities = set()
    seen_tokens = set()
    token = None
    while True:
        page = genie.list_spaces(page_token=token) if token else genie.list_spaces()
        for space in page.spaces or ():
            if not isinstance(space.space_id, str) or not space.space_id:
                raise ValueError("Genie listed a space with no identity.")
            identities.add(space.space_id)
        token = page.next_page_token
        if not token:
            return identities
        if token in seen_tokens:
            raise ValueError("Genie repeated a space listing page token.")
        seen_tokens.add(token)


def read_genie_spaces(genie, *, space_ids=(), all_visible=False):
    """Capture configured data sources and authored SQL for a deliberate workspace scope."""
    if isinstance(space_ids, str):
        raise ValueError("Provide Genie space IDs in a list, not a single string.")
    selected = set(space_ids)
    if bool(selected) == bool(all_visible) or any(
        not isinstance(identifier, str) or not identifier or identifier != identifier.strip()
        for identifier in selected
    ):
        raise ValueError("Provide explicit Genie space IDs or select all visible spaces.")
    if all_visible:
        selected = visible_space_ids(genie)

    results = []
    for identifier in sorted(selected):
        record = {"space_id": identifier}
        try:
            space = genie.get_space(identifier, include_serialized_space=True)
        except Exception as error:
            results.append(record | {"status": "unreadable", "error_type": type(error).__name__})
            continue
        if space.space_id != identifier:
            results.append(record | {"status": "identity_mismatch"})
            continue
        if not space.serialized_space:
            results.append(record | {"status": "missing_definition"})
            continue
        try:
            document = json.loads(space.serialized_space)
            if not isinstance(document, dict):
                raise ValueError("Expected a serialized configuration object.")
            if type(document.get("version")) is not int or document["version"] != 2:
                results.append(record | {"status": "unsupported_version"})
                continue
            evidence = definition_evidence(document)
        except (AttributeError, KeyError, TypeError, ValueError):
            results.append(record | {"status": "invalid_definition"})
            continue
        results.append(record | {"status": "observed", "title": space.title, "version": 2, **evidence})
    return {"scope": "all_visible" if all_visible else "selected", "spaces": results}
