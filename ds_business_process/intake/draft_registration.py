"""Prepare source and regression fixtures from the exact approved specialist draft."""

import csv
from hashlib import sha256
from io import StringIO
import json
from pathlib import Path

from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, OWL, RDF

from ds_business_process.intake import approval, build_picklists, check_module_draft
from ds_business_process.validation.dsbp_checks import DSBP

REGRESSION = Path("ds_business_process/regression")


def with_newline(text):
    return (text.rstrip("\n") + "\n").encode("utf-8")


def registration_files(folder, proposal):
    """Return package source and separate regression files without changing the draft."""
    verifier = build_picklists.package_index()
    directory = verifier.operator_directory(folder)
    contents = {name: verifier.read_regular(directory / name) for name in check_module_draft.FILES}
    if {name: sha256(raw).hexdigest() for name, raw in contents.items()} != proposal["draftFiles"]:
        raise ValueError("The specialist draft files changed after the approved check.")

    key = proposal["module"]
    module = URIRef(f"{DSBP}modules/{key}")
    model = check_module_draft.turtle(contents["model.ttl"], "model.ttl")
    model.add((module, RDF.type, OWL.Ontology))
    model.add((module, DCTERMS.title, Literal(proposal["title"], lang="en")))
    model.add((module, DCTERMS.description, Literal(proposal["description"], lang="en")))
    files = {
        f"{key}.ttl": with_newline("\n".join(sorted(model.serialize(format="nt").splitlines()))),
        f"{key}-shapes.ttl": with_newline(contents["shapes.ttl"].decode("utf-8")),
    }
    examples = json.loads(contents["examples.json"], object_pairs_hook=approval.unique_fields)
    fixtures = REGRESSION / f"fixtures/{key}-draft.ttl"
    negative = REGRESSION / f"fixtures/{key}-negative-examples.json"
    changes = {
        fixtures: with_newline(examples["pass"]),
        negative: with_newline(json.dumps(examples["fail"], ensure_ascii=False, indent=2)),
    }
    fixtures_by_path = {path.relative_to(REGRESSION.parent).as_posix(): sha256(raw).hexdigest()
                        for path, raw in changes.items()}
    fixture_config = {
        "fixtures": [fixtures.relative_to(REGRESSION.parent).as_posix()],
        "local_fixture_namespace": f"https://example.org/ds-bp/draft/{key}/",
        "draft_negative_examples": negative.relative_to(REGRESSION.parent).as_posix(),
        "draft_fixture_sha256": fixtures_by_path,
    }
    questions = json.loads(contents["questions.json"], object_pairs_hook=approval.unique_fields)
    names = []
    for row in questions:
        name = f"{key}-{check_module_draft.question_key(row['id'])}"
        if name in names:
            raise ValueError("Specialist competency question IDs must be distinct regardless of case.")
        names.append(name)
        query = check_module_draft.local_query(row["sparql"])
        expected = row["expected"]
        if query.algebra.name == "AskQuery":
            header, rows = ["answer"], [[str(expected).lower()]]
        else:
            header, rows = list(map(str, query.algebra["PV"])), expected
        buffer = StringIO()
        writer = csv.writer(buffer, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)
        comment = "\n".join(f"# {line}" for line in row["question"].splitlines())
        changes[REGRESSION / f"queries/{name}.rq"] = with_newline(comment + "\n" + row["sparql"])
        changes[REGRESSION / f"answers/{name}.csv"] = buffer.getvalue().encode("utf-8")
    return files, changes, names, fixture_config
