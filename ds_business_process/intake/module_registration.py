"""Prepare registration changes for a reviewed module and exact source checkout."""

import ast
from collections import Counter
from contextlib import contextmanager
import csv
from difflib import diff_bytes, unified_diff
from hashlib import sha256
from io import BytesIO, StringIO
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from rdflib import Graph

from ds_business_process.intake import build_picklists, core_process_source, module_guide, source_patch
from ds_business_process.validation.dsbp_checks import DSBP
from ds_business_process.validation.dsbp_checks import answer_rows, evidence, package_bibliography, read_answer

PROJECT = source_patch.PROJECT
REGISTRY = PROJECT / "batches/B72-release-package-inputs/build_index.py"
REGRESSION = PROJECT / "regression"
CITATIONS = "q44-sources"
PROJECTION_PROFILE = PROJECT / "projection/reference-profile.json"


def module_registry(raw):
    assignments = [node for node in ast.parse(raw).body if isinstance(node, ast.Assign)
                   and any(isinstance(target, ast.Name) and target.id == "MODULES" for target in node.targets)]
    if len(assignments) != 1:
        raise ValueError("Expected one module registry in the selected checkout.")
    value = assignments[0].value
    if (not isinstance(value, ast.Call) or not isinstance(value.func, ast.Name) or value.func.id != "frozenset"
            or len(value.args) != 1 or not isinstance(value.args[0], ast.Set) or value.keywords):
        raise ValueError("The module registry no longer has the expected frozenset declaration.")
    return ast.literal_eval(value.args[0]), value.args[0].end_lineno


def register_module(raw, key, selected):
    """Add one key to the checked-in package registry without changing its existing entries."""
    modules, end = module_registry(raw)
    if modules != selected or key in selected:
        raise ValueError("The working module registry differs from the approved selection or already holds the new key.")
    lines = raw.decode("utf-8").splitlines(keepends=True)
    last = end - 1
    if lines[last].strip() != "})":
        raise ValueError("Expected the module registry to end on its own line.")
    if not lines[last - 1].rstrip().endswith(","):
        raise ValueError("The last module registry entry needs a trailing comma.")
    lines.insert(last, f"    {json.dumps(key)},\n")
    updated = "".join(lines).encode("utf-8")
    if module_registry(updated)[0] != selected | {key}:
        raise ValueError("Registration did not preserve the existing module registry.")
    return updated


def register_questions(raw, key, queries, selected, dependencies, *, fixture=None):
    cases = json.loads(raw)
    citation_scopes = [case["modules"] for case in cases.values() if CITATIONS in case["queries"]]
    if len(citation_scopes) != 1 or set(citation_scopes[0]) != selected:
        raise ValueError("The citation question must use the complete package selection.")
    if key in cases or any(set(queries) & set(case["queries"]) for case in cases.values()):
        raise ValueError("The competency registry already has the proposed module or query.")
    added_case = {"modules": sorted({key, *dependencies}), "queries": queries, "default_graph_shapes": [key]}
    if fixture is not None:
        added_case.update(fixture)

    def update_modules(match):
        prefix, modules, suffix = match.groups()
        if set(json.loads("[" + modules + "]")) != selected:
            return match[0]
        return prefix + modules.rstrip() + ", " + json.dumps(key) + suffix

    text = re.sub(r'("modules"\s*:\s*\[)([^\]]*?)(\s*\])', update_modules, raw.decode("utf-8"))
    enclosed = text.rstrip()
    tail = json.dumps({key: added_case}, indent=2)[2:-2]
    result = enclosed[:-1].rstrip() + ",\n" + tail + "\n}\n"
    for case in cases.values():
        if set(case["modules"]) == selected:
            case["modules"].append(key)
    cases[key] = added_case
    if json.loads(result) != cases:
        raise ValueError("The competency registration would change a case outside the approved module scope.")
    return result.encode("utf-8")


def citation_answers(checkout, combined, terms):
    path = REGRESSION / f"answers/{CITATIONS}.csv"
    query = (checkout / REGRESSION / f"queries/{CITATIONS}.rq").read_text(encoding="utf-8")
    header, before = read_answer(checkout / path)
    after_header, after = answer_rows(combined, query)
    added = Counter(after) - Counter(before)
    if header != after_header or Counter(before) - Counter(after) or {row[0] for row in added} != terms:
        raise ValueError("Citation replay must retain the existing answers and add only the staged module's citations.")
    original = (checkout / path).read_bytes()
    if not original.endswith(b"\n"):
        raise ValueError("The existing citation answers need a final newline.")
    buffer = StringIO()
    csv.writer(buffer, lineterminator="\n").writerows(sorted(added.elements()))
    return path, original + buffer.getvalue().encode("utf-8")


def dependency_closure(module, dependencies):
    visited, remaining = set(), [module]
    while remaining:
        key = remaining.pop()
        if key not in visited:
            visited.add(key)
            remaining.extend(dependencies[key])
    return visited - {module}


def verify_dependency_versions(requires, selected_rows):
    if any(owner not in selected_rows or selected_rows[owner]["version"] != version
           for owner, version in requires.items()):
        raise ValueError("The proposal's source dependency versions differ from the selected packages.")


def register_projection_namespace(raw, key):
    """Give a registered module namespace a stable projection prefix."""
    profile = json.loads(raw)
    prefixes = profile["prefixes"]
    namespace = f"{DSBP}modules/{key}/"
    prefix = "dsbp" + "".join(part.capitalize() for part in key.split("-"))
    if prefix in prefixes or namespace in prefixes.values():
        raise ValueError(f"The projection profile already contains {prefix} or {namespace}.")
    prefixes[prefix] = namespace
    return (json.dumps(profile, indent=2) + "\n").encode("utf-8")


def module_documents(key, version, pattern, queries, decision):
    """Record the first source registration without implying that a package has issued."""
    authority = (
        f"This registration is a disposable rehearsal under {decision}."
        if decision.startswith("TRAINING-")
        else f"See {decision} in the [decision register](../../registers/decision-register.md) "
             "for the approval and module ownership."
    )
    query_list = "".join(
        f"- [{name}](../../regression/queries/{name}.rq) · [Expected answers](../../regression/answers/{name}.csv)\n"
        for name in queries
    )
    readme = (
        f"# {key}\n\n"
        f"The [{key} model]({key}.ttl) records the scope, definitions and public citations. "
        f"The [SHACL shapes]({key}-shapes.ttl) constrain its data. "
        "The [working manifest](manifest.json) records the package dependencies.\n\n"
        f"Source registration uses the {pattern.replace('-', ' ')} pattern. {authority}\n\n"
        "## Competency questions\n\n"
        + query_list
    )
    changelog = (
        f"# {key} changelog\n\n"
        f"## {version} source registration\n\n"
        f"Add the model, shapes and competency questions under {decision}. "
        "Record package issuance through the release process.\n"
    )
    return {"README.md": readme.encode("utf-8"), "CHANGELOG.md": changelog.encode("utf-8")}


def registration_changes(checkout, bundle, selected, document, archive_bytes, decision, *,
                         pattern, citation_terms, draft=None, include_guide=True):
    proposal = document["proposal"]
    key = proposal["module"]
    selected_keys = set(selected["modules"])
    registration = PROJECT / "ontology" / key
    query = f"{key}-{pattern}"
    if (checkout / registration).exists():
        raise ValueError("The new module already has a source directory.")
    fixture = None
    if draft is not None:
        from ds_business_process.intake import draft_registration

        runner = checkout / REGISTRY.with_name("replay_questions.py")
        declarations = ast.parse(runner.read_bytes()).body
        if not any(isinstance(node, ast.FunctionDef) and node.name == "check_draft_controls" for node in declarations):
            raise ValueError("Build a new package selection from a source commit with specialist draft replay.")
        files, changes, queries, fixture = draft_registration.registration_files(draft, proposal)
        requires = proposal["requires"]
    else:
        with ZipFile(BytesIO(archive_bytes)) as archive:
            files = {name: archive.read(name) for name in (f"{key}.ttl", f"{key}-shapes.ttl")}
            changes = {
                REGRESSION / f"queries/{query}.rq": archive.read(f"{pattern}.rq"),
                REGRESSION / f"answers/{query}.csv": archive.read("expected.csv"),
            }
            requires = json.loads(archive.read("source-selection.json"))["requires"]
        queries = [query]
    if any((checkout / path).exists() for path in changes):
        raise ValueError("A new regression file already exists.")
    changes.update({registration / name: data for name, data in files.items()})
    graph = Graph().parse(data=files[f"{key}.ttl"], format="turtle")
    selected_rows = {row["module"]: row for row in selected["inputs"]}
    verify_dependency_versions(requires, selected_rows)
    dependencies = {}
    verifier = build_picklists.package_index()
    for name in selected_keys:
        record = selected["packageRecords"][name]["manifest"]
        content = verifier.read_package_file(bundle, record["path"])
        if sha256(content).hexdigest() != record["sha256"]:
            raise ValueError(f"The selected {name} manifest changed during registration.")
        dependencies[name] = set(json.loads(content)["depends_on"])
    dependencies[key] = set(requires)
    graphs = {name: build_picklists.read_graph(bundle, row) for name, row in selected_rows.items()}
    reference = Graph()
    for module in graphs.values():
        reference += module
    graphs[key] = graph
    combined = reference + graph
    findings = package_bibliography(graphs, dependencies) + evidence(Graph(), graph, [], records=combined)
    if findings:
        raise ValueError("New module evidence failed:\n" + "\n".join(findings))
    if pattern == "reference-table":
        from ds_business_process.intake import reference_table_source

        reference_table_source.verify_item_evidence(proposal, graph, reference)
    module = f"{DSBP}modules/{key}"
    changes[PROJECTION_PROFILE] = register_projection_namespace((checkout / PROJECTION_PROFILE).read_bytes(), key)
    if draft is not None:
        from rdflib.namespace import DCTERMS

        citation_terms = set(map(str, graph.subjects(DCTERMS.source)))
    citations, answers = citation_answers(checkout, combined, citation_terms)
    changes[citations] = answers
    cases = REGRESSION / "cases.json"
    changes[cases] = register_questions((checkout / cases).read_bytes(), key, queries, selected_keys,
                                        dependency_closure(key, dependencies), fixture=fixture)
    changes[REGISTRY] = register_module((checkout / REGISTRY).read_bytes(), key, selected_keys)
    if include_guide:
        guide = module_guide.GUIDE
        changes[guide] = module_guide.register_guide(
            (checkout / guide).read_bytes(), proposal, pattern, graph, selected_keys, requires,
        )
    manifest = {
        "module": key, "version": proposal["moduleVersion"], "released": False,
        "ontology_iri": module,
        "requires": requires, "decisions": [decision], "questions": {name: f"regression/queries/{name}.rq" for name in queries},
        "files": {name: sha256(data).hexdigest() for name, data in files.items()},
    }
    changes[registration / "manifest.json"] = (json.dumps(manifest, indent=2) + "\n").encode("utf-8")
    if include_guide:
        for name, content in module_documents(key, manifest["version"], pattern, queries, decision).items():
            changes[registration / name] = content
    return changes


def new_file_patch(path, content):
    if not content.endswith(b"\n"):
        raise ValueError(f"A new registration file requires a trailing newline: {path}.")
    name = path.as_posix().encode("utf-8")
    return b"diff --git a/" + name + b" b/" + name + b"\nnew file mode 100644\n" + b"".join(
        diff_bytes(unified_diff, [], content.splitlines(keepends=True), fromfile=b"/dev/null", tofile=b"b/" + name)
    )


@contextmanager
def registration(bundle, index, document, plan_bytes, approval_bytes, decision, *, draft, include_guide=True):
    """Restore the selected checkout and calculate the approved registration once."""
    selection = document["selection"]
    bundle = Path(bundle).resolve()
    proposal = document["proposal"]
    module = f"{DSBP}modules/{proposal['module']}"
    kind = proposal["kind"]
    if (kind == "new-drafted-module") != (draft is not None):
        raise ValueError("Select the five approved draft files only for specialist module registration.")
    if kind == "new-vocabulary":
        from ds_business_process.intake import vocabulary_source

        pattern, label = "vocabulary", "Vocabulary"
        citation_terms = {f"{module}/scheme", *(f"{module}/term/{term['key']}" for term in proposal["terms"])}
    elif kind == "new-reference-table":
        from ds_business_process.intake import reference_table_source

        pattern, label = "reference-table", "Reference table"
        citation_terms = {f"{module}/item/{row['key']}" for row in proposal["items"]}
    elif kind == "new-drafted-module" and draft is not None:
        pattern, label = "specialist-draft", "Specialist draft"
        citation_terms = None
    else:
        raise ValueError("A module registration needs an approved vocabulary, reference table or specialist draft.")
    verifier = build_picklists.package_index()
    index_bytes = verifier.read_operator_file(index)
    if sha256(index_bytes).hexdigest() != selection["packageIndexSha256"]:
        raise ValueError("The approved module identifies a different package index.")
    selected = verifier.verify_index_bytes(bundle, index_bytes, allow_preview=selection["preview"])
    if selected["commit"] != selection["commit"]:
        raise ValueError("The approved module identifies a different source commit.")
    rehearsal = selection["preview"]
    proposal_sha = sha256(plan_bytes).hexdigest()
    approval_sha = sha256(approval_bytes).hexdigest()
    register = "" if rehearsal else (source_patch.ROOT / core_process_source.DECISIONS).read_text(encoding="utf-8")
    core_process_source.verify_reference_decision(register, rehearsal=rehearsal, decision=decision,
                                                  proposal_digest=proposal_sha, approval_digest=approval_sha)
    if kind == "new-vocabulary":
        snapshot = vocabulary_source.source_archive(document, plan_bytes, approval_bytes, decision)
    elif kind == "new-reference-table":
        snapshot = reference_table_source.source_archive(bundle, index, document, plan_bytes, approval_bytes, decision)
    else:
        snapshot = None
    with TemporaryDirectory(prefix="module-registration-") as folder:
        checkout = source_patch.restore_commit(selection["commit"], Path(folder))
        changes = registration_changes(
            checkout, bundle, selected, document, snapshot, decision,
            pattern=pattern, citation_terms=citation_terms, draft=draft, include_guide=include_guide,
        )
        scope = "rehearsal" if rehearsal else "reference"
        header = (f"{label} registration ({scope})\nSource commit: {selection['commit']}\nDecision: {decision}\n"
                  f"Proposal SHA-256: {proposal_sha}\nApproval SHA-256: {approval_sha}\n\n").encode("ascii")
        yield checkout, changes, header


def build_patch(bundle, index, document, plan_bytes, approval_bytes, decision, *, draft=None):
    """Produce a reviewable registration patch for the exact package selection."""
    with registration(bundle, index, document, plan_bytes, approval_bytes, decision, draft=draft) as (
        checkout, changes, header
    ):
        patches = []
        for path, data in sorted(changes.items()):
            original = checkout / path
            patches.append(source_patch.patch_file(path, original.read_bytes(), data) if original.is_file()
                           else new_file_patch(path, data))
        return header + b"".join(patches)


def rehearse(work, bundle, index, document, plan_bytes, approval_bytes, decision, *, draft=None):
    """Apply an approved training patch to a private checkout and validate the preview."""
    selection = document["selection"]
    if not selection["preview"]:
        raise ValueError("A module registration rehearsal requires a marked preview and a training approval.")
    verifier = build_picklists.package_index()
    work = verifier.operator_directory(work.parent) / work.name
    if work.exists() or work.is_symlink():
        raise ValueError("Use a new directory for the module registration rehearsal.")
    patch = build_patch(bundle, index, document, plan_bytes, approval_bytes, decision, draft=draft)
    work.mkdir(mode=0o700)
    patch_file = work / "registration.patch"
    patch_file.write_bytes(patch)
    checkout = work / "checkout"
    preview = work / "preview"
    batch = PROJECT / "batches/B72-release-package-inputs"
    module = document["proposal"]["module"]
    environment = {name: value for name, value in os.environ.items() if not name.startswith("GIT_")}
    environment.update(GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull, GIT_TERMINAL_PROMPT="0")
    with (work / "rehearsal.log").open("w", encoding="utf-8") as log:
        log.write(f"Source commit: {selection['commit']}\n"
                  f"Source package index SHA-256: {selection['packageIndexSha256']}\n"
                  f"Proposal SHA-256: {sha256(plan_bytes).hexdigest()}\n"
                  f"Approval SHA-256: {sha256(approval_bytes).hexdigest()}\n"
                  f"Patch SHA-256: {sha256(patch).hexdigest()}\n"
                  f"Decision: {decision}\n")
        log.flush()
        def run(command):
            source_patch.command(command, cwd=checkout, stdout=log, env=environment)

        try:
            checkout.mkdir()
            run(["git", "-c", "init.templateDir=", "init", "--quiet"])
            run(["git", "fetch", "--no-tags", str(source_patch.ROOT), selection["commit"]])
            run(["git", "checkout", "--detach", selection["commit"]])
            run(["git", "apply", "--check", str(patch_file)])
            run(["git", "apply", str(patch_file)])
            verify_registered(checkout, bundle, index, document, plan_bytes, approval_bytes, decision, draft=draft)
            renderer = checkout / "scripts/build_docs_html.py"
            run([sys.executable, str(renderer)])
            if not (checkout / PROJECT / "ontology" / module / "README.html").is_file():
                raise ValueError("Use a source commit whose guide builder renders new module README pages.")
            run([sys.executable, str(renderer), "--check"])
            verify_registered(checkout, bundle, index, document, plan_bytes, approval_bytes, decision,
                              draft=draft, rendered_guide=True)
            log.write("Every approved registration file verified after guide rendering.\n")
            run(["git", "add", "--", str(PROJECT)])
            run(["git", "diff", "--cached", "--check"])
            date = subprocess.check_output(["git", "show", "-s", "--format=%cI", "HEAD"], cwd=checkout,
                                           env=environment, text=True).strip()
            environment.update(GIT_AUTHOR_DATE=date, GIT_COMMITTER_DATE=date)
            run(["git", "-c", "user.name=Ontology rehearsal", "-c", "user.email=rehearsal@example.org",
                 "-c", "commit.gpgsign=false", "commit", "-m", "Rehearse an approved module registration"])
            run([sys.executable, str(batch / "assemble_preview.py"), "--out", str(preview)])
            run([sys.executable, str(batch / "replay_questions.py"), "--release-tree", str(preview),
                 "--index", str(preview / "preview-index.json"), "--preview"])
        except Exception as error:
            log.write(f"Rehearsal failed. {error}\n")
            raise ValueError(f"Module registration rehearsal failed. See {work / 'rehearsal.log'}.") from error
        log.write("Rehearsal complete. Package checks and competency replay passed.\n")


def verify_registered(target, bundle, index, document, plan_bytes, approval_bytes, decision, *,
                      draft=None, source_only=False, rendered_guide=False):
    """Check the installed registration files against values regenerated from the approval."""
    verifier = build_picklists.package_index()
    target = verifier.operator_directory(target)
    module = PROJECT / "ontology" / document["proposal"]["module"]
    with registration(bundle, index, document, plan_bytes, approval_bytes, decision,
                      draft=draft, include_guide=not source_only) as (original, changes, _):
        if source_only:
            model_files = {module / f"{module.name}.ttl", module / f"{module.name}-shapes.ttl"}
            if model_files - changes.keys():
                raise ValueError(f"The approved registration must include its model and shapes for {module.name}.")
            changes = {
                path: expected for path, expected in changes.items()
                if path in model_files or (path.is_relative_to(REGRESSION) and not (original / path).exists())
            }
        for path, expected in sorted(changes.items()):
            if verifier.read_package_file(target, path) != expected:
                commit = document["selection"]["commit"]
                message = f"The registered file differs from the approved registration: {path}."
                if not (source_only or rendered_guide):
                    message += f" Compare immediately after applying the patch to source commit {commit}."
                raise ValueError(message)
        if source_only:
            return
        expected_paths = {path.name for path in changes if path.parent == module}
        if rendered_guide:
            expected_paths.add("README.html")
        actual_paths = {path.name for path in (target / module).iterdir()}
        if unexpected := sorted(actual_paths - expected_paths):
            raise ValueError(
                f"The registered {module.name} source directory contains unexpected entries: {', '.join(unexpected)}."
            )
