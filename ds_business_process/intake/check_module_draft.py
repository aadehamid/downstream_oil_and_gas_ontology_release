"""Check a new module's five draft files against an exact reference selection."""

from argparse import ArgumentParser
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from pyparsing import ParseResults
from rdflib import BNode, Graph, Literal, URIRef
from rdflib.exceptions import ParserError
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS, SH, SKOS, XSD
from rdflib.plugins.parsers.notation3 import BadSyntax
from rdflib.plugins.sparql.algebra import translateQuery
from rdflib.plugins.sparql.parser import parseQuery
from rdflib.plugins.sparql.parserutils import CompValue

from ds_business_process.intake import approval, build_picklists, check_answers, module_registration, request_validation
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


def local_query(text):
    """Parse an ASK or SELECT over supplied graphs. Refuse remote clauses before evaluation."""
    from pyparsing import ParseBaseException

    try:
        tree = parseQuery(text)
    except ParseBaseException as error:
        raise ValueError(f"Invalid competency query: {error}") from None

    pending = [tree]
    while pending:
        value = pending.pop()
        if isinstance(value, CompValue) and value.name in {"ServiceGraphPattern", "DatasetClause"}:
            raise ValueError("Draft queries must use the supplied graph. SERVICE and dataset clauses are unavailable.")
        if isinstance(value, dict):
            pending.extend(value.values())
        elif isinstance(value, (list, tuple, ParseResults)):
            pending.extend(value)
    query = translateQuery(tree)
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


def question_ids(data, questions):
    if not isinstance(questions, list) or not questions:
        raise ValueError("Provide at least one competency question.")
    seen = set()
    for row in questions:
        if (not isinstance(row, dict) or set(row) != {"id", "question", "sparql", "expected"}
                or any(not isinstance(row[key], str) or not row[key].strip() for key in ("id", "question", "sparql"))
                or row["id"] in seen):
            raise ValueError("Each competency question needs a distinct ID, question, query and expected result.")
        result = data.query(local_query(row["sparql"]))
        expected = row["expected"]
        if result.type == "ASK":
            matches = type(expected) is bool and result.askAnswer == expected
        else:
            matches = (isinstance(expected, list) and bool(expected)
                       and all(isinstance(item, list) and len(item) == len(result.vars)
                               and all(isinstance(value, str) for value in item) for item in expected)
                       and Counter(tuple(str(v) if v is not None else "" for v in record) for record in result)
                       == Counter(tuple(record) for record in expected))
        if not matches:
            raise ValueError(f"Competency answer differs for {row['id']}.")
        seen.add(row["id"])
    return sorted(seen)


def check_examples(reference, data, shapes, examples, example_namespace, reachable):
    from pyshacl import validate

    conforms, _, report = validate(reference + data, shacl_graph=shapes)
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
        conforms, reports, _ = validate(changed, shacl_graph=shapes)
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
    from pyshacl import validate

    focus = sorted(terms | set(passing.subjects()), key=str)
    if dependency_shapes:
        conforms, _, report = validate(reference + passing, shacl_graph=dependency_shapes, advanced=True, focus_nodes=focus)
        if not conforms:
            raise ValueError(f"A new term or example violates a dependency shape:\n{report}")
    questions = question_ids(reference + passing, json.loads(files["questions.json"], object_pairs_hook=approval.unique_fields))
    summary_terms(json.loads(files["summary.json"], object_pairs_hook=approval.unique_fields),
                  set(model.subjects(RDF.type, OWL.Class)) | properties | reachable.keys())
    return {"questions": questions, "failingExamples": failed, "summary": "pass"}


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
        if (not request_validation.MODULE_KEY.fullmatch(args.module)
                or len(args.module) > request_validation.NAME_LIMIT
                or args.module.replace("-", "") in request_validation.RESERVED_PREFIXES):
            raise ValueError("Choose a valid new module key outside the reserved prefixes.")
        folder = verifier.operator_directory(args.draft)
        paths = {name: folder / name for name in FILES}
        for root in (args.source, folder, Path(__file__).resolve().parents[2]):
            verifier.protect_output_paths([args.out], [args.index, *paths.values()], root)
        files = {name: verifier.read_regular(path) for name, path in paths.items()}
        index = verifier.read_operator_file(args.index)
        selected = verifier.verify_index_bytes(args.source, index, allow_preview=args.preview)
        inputs = {row["module"]: row for row in selected["inputs"]}
        if args.module in inputs or set(args.requires) - inputs.keys() or len(set(args.requires)) != len(args.requires):
            raise ValueError("Choose a new module key and distinct dependencies from the package selection.")
        dependencies = {}
        for key, package in selected["packageRecords"].items():
            manifest = package["manifest"]
            content = verifier.read_package_file(args.source, manifest["path"])
            if sha256(content).hexdigest() != manifest["sha256"]:
                raise ValueError(f"Selected manifest changed for {key}.")
            dependencies[key] = set(json.loads(content)["depends_on"])
        dependencies[args.module] = set(args.requires)
        closure = module_registration.dependency_closure(args.module, dependencies)
        data, shapes = Graph(), Graph()
        for key in sorted(closure):
            data += build_picklists.read_graph(args.source, inputs[key])
            shapes += build_picklists.read_graph(args.source, selected["packageRecords"][key]["shapes"])
        result = review_draft(files, args.module, data, shapes)
        report = {
            "checks": ["model", "shapes", "competency", "examples", "summary"],
            "format": 1, "module": args.module, "preview": bool(selected.get("preview")), "commit": selected["commit"],
            "packageIndexSha256": sha256(index).hexdigest(), "requires": {key: inputs[key]["version"] for key in args.requires},
            "files": {name: sha256(content).hexdigest() for name, content in files.items()}, **result,
        }
        check_answers.write_new_file(verifier, args.out, (json.dumps(report, sort_keys=True, indent=2) + "\n").encode(),
                                     "draft check report")
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    print("The draft's competency questions, examples and summary passed.")
    return 0
