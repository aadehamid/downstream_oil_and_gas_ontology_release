"""Check a new module's five draft files against an exact reference selection."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re

from pyparsing import ParseResults
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.exceptions import ParserError
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS, XSD
from rdflib.plugins.parsers.notation3 import BadSyntax
from rdflib.plugins.sparql.algebra import translateQuery
from rdflib.plugins.sparql.parser import parseQuery
from rdflib.plugins.sparql.parserutils import CompValue

from ds_business_process.intake import approval, build_picklists, check_answers, draft_reasoning, module_registration, request_validation
from ds_business_process.validation import dsbp_checks
from ds_business_process.validation.dsbp_checks import DSBP, fixture_defects, require_public_bibliography

FILES = ("model.ttl", "shapes.ttl", "questions.json", "examples.json", "summary.json")
KINDS = {OWL.Class, OWL.ObjectProperty, OWL.DatatypeProperty, OWL.NamedIndividual}
WORDS = {RDFS.label, RDFS.comment, SKOS.definition, SKOS.altLabel, SKOS.scopeNote, SKOS.example,
         DCTERMS.source, DCTERMS.bibliographicCitation}
SCHEMA = {RDF.type, RDFS.domain, RDFS.range, RDFS.subClassOf, RDFS.subPropertyOf, OWL.disjointWith}
TARGETS = {SH.targetClass, SH.targetNode, SH.targetSubjectsOf, SH.targetObjectsOf}
SHACL_CORE = {RDF.type, RDF.first, RDF.rest, RDFS.label, RDFS.comment} | {SH[name] for name in (
    "targetClass", "targetNode", "targetSubjectsOf", "targetObjectsOf", "property", "path",
    "inversePath", "alternativePath", "zeroOrMorePath", "oneOrMorePath", "zeroOrOnePath", "class", "datatype", "nodeKind",
    "minCount", "maxCount", "minExclusive", "minInclusive", "maxExclusive", "maxInclusive", "minLength", "maxLength",
    "pattern", "flags", "languageIn", "uniqueLang", "equals", "disjoint", "lessThan", "lessThanOrEquals",
    "not", "and", "or", "xone", "node", "qualifiedValueShape", "qualifiedMinCount", "qualifiedMaxCount",
    "qualifiedValueShapesDisjoint", "closed", "ignoredProperties", "hasValue", "in", "message", "severity",
    "name", "description", "order",
)}


def turtle(text, path):
    try:
        return Graph().parse(data=text, format="turtle")
    except (BadSyntax, ParserError) as error:
        raise ValueError(f"Invalid Turtle in {path}: {error}") from None


def query_nodes(tree):
    pending = [tree]
    while pending:
        value = pending.pop()
        yield value
        if isinstance(value, dict):
            pending.extend(value.values())
        elif isinstance(value, (list, tuple, ParseResults)):
            pending.extend(value)


def local_query(text):
    """Parse an ASK or SELECT over supplied graphs. Refuse external and named graph clauses."""
    try:
        tree = parseQuery(text)
    except Exception as error:
        raise ValueError(f"Invalid competency query: {error}") from None

    unavailable = {"ServiceGraphPattern", "DatasetClause", "GraphGraphPattern"}
    if any(isinstance(value, CompValue) and value.name in unavailable for value in query_nodes(tree)):
        raise ValueError("Draft queries must use the supplied graph. SERVICE, GRAPH and dataset clauses are unavailable.")
    if tree[1].name == "SelectQuery" and not tree[1].projection:
        raise ValueError("List the SELECT result variables in the intended answer column order.")
    try:
        query = translateQuery(tree)
    except Exception as error:
        raise ValueError(f"Invalid competency query: {error}") from None
    if query.algebra.name not in {"SelectQuery", "AskQuery"}:
        raise ValueError("A draft competency question needs an ASK or SELECT query.")
    return query


def model_terms(model, reference, namespace):
    terms = set(model.subjects())
    declared = set(reference.subjects())
    if not terms or not set(model.subjects(RDF.type, OWL.Class)):
        raise ValueError("The draft model needs at least one class.")
    if any(not isinstance(term, URIRef) or not str(term).startswith(namespace) or term in declared for term in terms):
        raise ValueError("The draft model may declare only new terms in its module namespace.")
    term_kinds = {term: set(model.objects(term, RDF.type)) & KINDS for term in terms}
    classes = {term for graph in (model, reference) for kind in (OWL.Class, RDFS.Class)
               for term in graph.subjects(RDF.type, kind)}
    known_values = terms | declared | KINDS | {RDF.langString, RDFS.Literal}
    if (None, RDF.type, SKOS.Concept) in reference:
        # Core uses the standard SKOS class without declaring it locally.
        classes.add(SKOS.Concept)
        known_values.add(SKOS.Concept)
    properties = {term for term, kinds in term_kinds.items() if kinds & {OWL.ObjectProperty, OWL.DatatypeProperty}}
    known_properties = properties | {term for kind in (OWL.ObjectProperty, OWL.DatatypeProperty, RDF.Property)
                                     for term in reference.subjects(RDF.type, kind)}
    for term, kinds in term_kinds.items():
        if len(kinds) != 1 or str(term).startswith(namespace + "shapes/"):
            raise ValueError(f"Give {term} exactly one kind of model term outside the shapes namespace.")
        for predicate in (RDFS.label, SKOS.definition):
            text = list(model.objects(term, predicate))
            if len(text) != 1 or not isinstance(text[0], Literal) or text[0].language != "en" or not str(text[0]).strip():
                raise ValueError(f"Give {term} exactly one nonblank English {predicate}.")
        if kinds != {OWL.NamedIndividual}:
            citations = list(model.objects(term, DCTERMS.source))
            if not citations or any(not isinstance(citation, URIRef) for citation in citations):
                raise ValueError(f"Give {term} a selected public bibliography IRI.")
            for citation in citations:
                require_public_bibliography(reference, citation)
    for prop in properties:
        if any(len(set(model.objects(prop, predicate))) != 1 for predicate in (RDFS.domain, RDFS.range)):
            raise ValueError(f"Give {prop} one domain and one range.")
    for subject, predicate, value in model:
        kind = next(iter(term_kinds[subject]))
        datatype = isinstance(value, URIRef) and (value == RDF.langString or str(value).startswith(str(XSD)))
        if (predicate == RDF.type and value != kind
                and (kind != OWL.NamedIndividual or value not in classes)):
            raise ValueError(f"Unexpected type {value} for {subject}.")
        if ((predicate in {RDFS.subClassOf, OWL.disjointWith} and (kind != OWL.Class or value not in classes))
                or (predicate == RDFS.subPropertyOf and (subject not in properties or value not in known_properties))
                or (predicate == RDFS.domain and (subject not in properties or value not in classes))
                or (predicate == RDFS.range and not (
                    kind == OWL.ObjectProperty and value in classes or kind == OWL.DatatypeProperty and datatype))):
            raise ValueError(f"Invalid schema relationship {predicate} for {subject}.")
        if (isinstance(value, BNode) or predicate not in WORDS | SCHEMA | properties
                or (predicate in properties and term_kinds[subject] != {OWL.NamedIndividual})):
            raise ValueError(f"The draft contains an unsupported model statement about {subject}.")
        if isinstance(value, URIRef) and value not in known_values and not str(value).startswith(str(XSD)):
            raise ValueError(f"The draft refers to an undeclared term: {value}.")
    return terms, properties


def validate_shape_scope(shapes, namespace, terms, properties):
    roots = set(shapes.subjects(RDF.type, SH.NodeShape))
    named = {subject for subject in shapes.subjects() if isinstance(subject, URIRef)}
    if not roots or named != roots or any(not isinstance(root, URIRef) or not str(root).startswith(namespace + "shapes/")
                                          for root in roots):
        raise ValueError("Use named node shapes in the module's shapes namespace.")
    if any(predicate not in SHACL_CORE for predicate in shapes.predicates()):
        raise ValueError("Use active SHACL Core constraints in the draft.")
    if any(subject not in roots for target in TARGETS for subject in shapes.subjects(target, None)):
        raise ValueError("Only named root shapes may declare a target.")
    reached_by_root = {}
    for root in roots:
        reachable, pending = set(), [root]
        targets = {value for predicate in TARGETS for value in shapes.objects(root, predicate)}
        if not targets or not targets <= terms:
            raise ValueError(f"Shape {root} must target terms declared by this module.")
        while pending:
            node = pending.pop()
            if node not in reachable:
                reachable.add(node)
                pending.extend(obj for obj in shapes.objects(node) if isinstance(obj, BNode))
        reached_by_root[root] = reachable
    if set(shapes.subjects()) - set().union(*reached_by_root.values()):
        raise ValueError("Every shape statement must belong to a named node shape.")
    for prop in properties:
        if not any((shape, SH.minCount, None) in shapes or (shape, SH.maxCount, None) in shapes
                   for shape in shapes.subjects(SH.path, prop)):
            raise ValueError(f"Give {prop} a SHACL cardinality.")
    return reached_by_root


def question_key(value):
    if not re.fullmatch(r"[a-zA-Z][a-zA-Z0-9_-]{0,19}", value):
        raise ValueError("Start each competency question ID with a letter. Use up to 20 letters, digits, hyphens or underscores.")
    return value.lower()


def question_ids(data, questions, namespaces):
    if not isinstance(questions, list) or not questions:
        raise ValueError("Provide at least one competency question.")
    seen = set()
    for row in questions:
        if (not isinstance(row, dict) or set(row) != {"id", "question", "sparql", "expected"}
                or any(not isinstance(row[key], str) or not row[key].strip() for key in ("id", "question", "sparql"))
                or question_key(row["id"]) in seen):
            raise ValueError("Each competency question needs a distinct ID, question, query and expected result.")
        query = local_query(row["sparql"])
        from rdflib.paths import Path as RDFPath

        references = list(query_nodes(query.algebra))
        values = []
        while references:
            term = references.pop()
            if isinstance(term, URIRef):
                values.append(term)
            elif isinstance(term, RDFPath):
                parts = vars(term).values()
                references.extend(value for part in parts for value in (part if isinstance(part, list) else [part]))
        if not any(str(term).startswith(namespaces) for term in values):
            raise ValueError(f"Competency question {row['id']} must refer to a draft term or example.")
        expected = row["expected"]
        try:
            result = data.query(query)
            if result.type == "ASK":
                matches = type(expected) is bool and result.askAnswer == expected
            else:
                matches = (isinstance(expected, list) and bool(expected)
                           and all(isinstance(item, list) and len(item) == len(result.vars)
                                   and all(isinstance(value, str) for value in item) for item in expected)
                           and Counter(tuple(str(v) if v is not None else "" for v in record) for record in result)
                           == Counter(tuple(record) for record in expected))
        except Exception as error:
            raise ValueError(f"Could not run draft competency question {row['id']}: {error}") from None
        if not matches:
            raise ValueError(f"Competency answer differs for {row['id']}.")
        seen.add(question_key(row["id"]))
    return sorted(row["id"] for row in questions)


def validate_draft_shapes(data, shapes, *, focus=None, advanced=False):
    from pyshacl import validate

    try:
        conforms, report, summary = validate(data, shacl_graph=shapes, advanced=advanced, focus_nodes=focus)
    except Exception as error:
        raise ValueError(f"Could not validate draft shapes: {error}") from None
    if not isinstance(report, Graph):
        raise ValueError(f"Could not validate draft shapes: {summary}")
    return conforms, report, summary


def require_passing_targets(reference, examples, shapes, roots):
    example_nodes = set(examples.subjects()) | set(examples.objects())
    data = reference + examples
    for root in roots:
        focus = set(shapes.objects(root, SH.targetNode))
        for cls in shapes.objects(root, SH.targetClass):
            for child in data.transitive_subjects(RDFS.subClassOf, cls):
                focus.update(data.subjects(RDF.type, child))
        for predicate in shapes.objects(root, SH.targetSubjectsOf):
            focus.update(data.subjects(predicate, None))
        for predicate in shapes.objects(root, SH.targetObjectsOf):
            focus.update(data.objects(None, predicate))
        if not focus & example_nodes:
            raise ValueError(f"Give shape {root} a focus node in the passing example.")


def check_examples(reference, data, shapes, examples, example_namespace, reachable):
    require_passing_targets(reference, data, shapes, reachable)
    conforms, _, report = validate_draft_shapes(reference + data, shapes)
    if not conforms:
        raise ValueError(f"The passing draft example violates its shapes:\n{report}")
    broken, ids = set(), set()
    for item in examples:
        if (not isinstance(item, dict) or set(item) != {"id", "breaks", "shape", "add", "remove"}
                or any(not isinstance(value, str) for value in item.values())
                or not item["id"].strip() or not item["breaks"].strip() or item["id"] in ids):
            raise ValueError("Each failing example needs a distinct ID, shape, explanation and Turtle patch.")
        root = URIRef(item["shape"])
        if root not in reachable:
            raise ValueError(f"Unknown draft shape in {item['id']}.")
        add = turtle(item["add"], item["id"])
        remove = turtle(item["remove"], item["id"])
        if (not (len(add) or len(remove)) or any(triple not in data for triple in remove)
                or fixture_defects(add, reference, example_namespace)):
            raise ValueError(f"{item['id']} must edit the isolated example graph only.")
        changed = reference + (data - remove) + add
        conforms, reports, _ = validate_draft_shapes(changed, shapes)
        failed = set(reports.objects(None, SH.sourceShape))
        if conforms or not failed & reachable[root]:
            raise ValueError(f"{item['id']} did not fail its named shape {root}.")
        broken.add(root)
        ids.add(item["id"])
    if broken != reachable.keys():
        raise ValueError("Provide a failing example for every named node shape.")
    return sorted(ids)


def summary_terms(summary, terms):
    if not isinstance(summary, list):
        raise ValueError("The summary needs one entry per draft class, property and shape.")
    seen = set()
    for row in summary:
        if (not isinstance(row, dict) or set(row) != {"term", "meaning", "example"}
                or any(not isinstance(value, str) or not value.strip() for value in row.values())
                or row["term"] in seen):
            raise ValueError("Each summary entry needs a distinct term IRI, meaning and example.")
        seen.add(row["term"])
    if seen != set(map(str, terms)):
        raise ValueError("Summarize every draft class, property and node shape.")


def review_draft(files, key, dependency_data, dependency_shapes):
    namespace = f"{DSBP}modules/{key}/"
    example_namespace = f"https://example.org/ds-bp/draft/{key}/"
    model = turtle(files["model.ttl"], "model.ttl")
    shapes = turtle(files["shapes.ttl"], "shapes.ttl")
    terms, properties = model_terms(model, dependency_data, namespace)
    reachable = validate_shape_scope(shapes, namespace, terms, properties)
    reference = dependency_data + model
    examples = json.loads(files["examples.json"], object_pairs_hook=approval.unique_fields)
    if (not isinstance(examples, dict) or set(examples) != {"pass", "fail"}
            or not isinstance(examples["pass"], str) or not isinstance(examples["fail"], list)):
        raise ValueError("Examples need passing Turtle and a list of failing cases.")
    passing = turtle(examples["pass"], "examples.json pass")
    defects = fixture_defects(passing, reference, example_namespace)
    if not passing or defects:
        raise ValueError("The passing example needs local example facts. " + " ".join(defects))
    failed = check_examples(reference, passing, shapes, examples["fail"], example_namespace, reachable)
    focus = sorted(terms | set(passing.subjects()), key=str)
    if dependency_shapes:
        conforms, _, report = validate_draft_shapes(reference + passing, dependency_shapes, advanced=True, focus=focus)
        if not conforms:
            raise ValueError(f"A new term or example violates a dependency shape:\n{report}")
    questions = question_ids(reference + passing,
                             json.loads(files["questions.json"], object_pairs_hook=approval.unique_fields),
                             (namespace, example_namespace))
    summary_terms(json.loads(files["summary.json"], object_pairs_hook=approval.unique_fields),
                  set(model.subjects(RDF.type, OWL.Class)) | properties | reachable.keys())
    draft_reasoning.check_reasoning(dependency_data, model, passing, (namespace, example_namespace))
    return {"questions": questions, "failingExamples": failed, "summary": "pass", "reasoning": "pass"}


def inspect_draft(source, index_path, folder, module, requires, *, preview):
    """Run the mechanical gates and bind them to the exact draft and package bytes."""
    verifier = build_picklists.package_index()
    if (not request_validation.MODULE_KEY.fullmatch(module)
            or len(module) > request_validation.NAME_LIMIT
            or module.replace("-", "") in request_validation.RESERVED_PREFIXES):
        raise ValueError("Choose a valid new module key outside the reserved prefixes.")
    folder = verifier.operator_directory(folder)
    paths = {name: folder / name for name in FILES}
    files = {name: verifier.read_regular(path) for name, path in paths.items()}
    index = verifier.read_operator_file(index_path)
    selected = verifier.verify_index_bytes(source, index, allow_preview=preview)
    inputs = {row["module"]: row for row in selected["inputs"]}
    if module in inputs or set(requires) - inputs.keys() or len(set(requires)) != len(requires):
        raise ValueError("Choose a new module key and distinct dependencies from the package selection.")
    dependencies = {}
    for key, package in selected["packageRecords"].items():
        manifest = package["manifest"]
        content = verifier.read_package_file(source, manifest["path"])
        if sha256(content).hexdigest() != manifest["sha256"]:
            raise ValueError(f"Selected manifest changed for {key}.")
        dependencies[key] = set(json.loads(content)["depends_on"])
    dependencies[module] = set(requires)
    closure = module_registration.dependency_closure(module, dependencies)
    data, shapes = Graph(), Graph()
    for key in sorted(closure):
        data += build_picklists.read_graph(source, inputs[key])
        shapes += build_picklists.read_graph(source, selected["packageRecords"][key]["shapes"])
    result = review_draft(files, module, data, shapes)
    root = Path(__file__).resolve().parents[2]
    checker_paths = [__file__, approval.__file__, build_picklists.__file__, check_answers.__file__,
                     draft_reasoning.__file__, dsbp_checks.__file__, module_registration.__file__,
                     request_validation.__file__, verifier.__file__, verifier.selector.__file__]
    return {
        "checks": ["model", "shapes", "competency", "examples", "summary", "owl-rl"],
        "checker": {Path(path).resolve().relative_to(root).as_posix(): sha256(Path(path).read_bytes()).hexdigest()
                    for path in checker_paths},
        "toolVersions": {name: version(name) for name in ("rdflib", "pyshacl", "owlrl", "pyparsing")},
        "format": 1, "module": module, "preview": bool(selected.get("preview")), "commit": selected["commit"],
        "packageIndexSha256": sha256(index).hexdigest(), "requires": {key: inputs[key]["version"] for key in requires},
        "files": {name: sha256(content).hexdigest() for name, content in files.items()}, **result,
    }


def report_bytes(document):
    return (json.dumps(document, sort_keys=True, indent=2) + "\n").encode("utf-8")


def main(argv=None, *, prog=None):
    parser = ArgumentParser(prog=prog, description=__doc__)
    parser.add_argument("draft", type=Path)
    parser.add_argument("--module", required=True)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--index", required=True, type=Path)
    parser.add_argument("--requires", action="append", default=[])
    parser.add_argument("--preview", action="store_true")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args(argv)
    verifier = build_picklists.package_index()
    try:
        folder = verifier.operator_directory(args.draft)
        for root in (args.source, folder, Path(__file__).resolve().parents[2]):
            verifier.protect_output_paths([args.out], [args.index, *(folder / name for name in FILES)], root)
        report = inspect_draft(args.source, args.index, folder, args.module, args.requires, preview=args.preview)
        check_answers.write_new_file(verifier, args.out, report_bytes(report),
                                     "draft check report")
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print("The draft's competency questions, examples, summary and OWL RL check passed.")
    return 0
