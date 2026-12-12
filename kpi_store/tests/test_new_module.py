"""The new-module form and its two patterns, a vocabulary and a reference table, through the check, the propose command
and the apply command (KPI-DEC-0002, Q4, Q10 form 6 and Q11; KPI-DEC-0004, item 1).

The check and the propose command read this tree's own pack and packages, and write proposals into a temporary folder
only. The KGCL lines and facts they expect are written by hand from the shipped examples. The apply tests run on a
temporary copy of the whole release; the tree itself is never written.
"""
import ast
import json
import re
import shutil
import sys
from pathlib import Path

import pytest
from rdflib import Graph, URIRef
from rdflib.namespace import SKOS

from kpi_store import apply as apply_cmd, cut, propose as propose_cmd
from kpi_store.change import ChangeRefused, approval, new_module as nm, proposal
from kpi_store.intake import answers as answer_files, catalogue, check, picklists, rules
from kpi_store.tests import support
from kpi_store.tests.test_propose_apply import NOW, git, no_global_git, quiet  # noqa: F401

ROOT = support.ROOT
EXAMPLES = ROOT / "kpi-intake" / "examples"
VOCABULARY = EXAMPLES / "sample-equipment-terms.new-module.json"
TABLE = EXAMPLES / "sample-products.new-module.json"
PARTY = "https://w3id.org/mpc/ontology/modules/party/"
SIGNED = {"data-owner": {"name": "A Data Owner", "date": "2026-11-20"},
          "ontology-owner": {"name": "An Ontology Owner", "date": "2026-11-20"},
          "architect": {"name": "An Architect", "date": "2026-11-20"}}
TERM_LINES = [
    "create node term:rotating-equipment 'Rotating equipment'",
    "add definition 'Made-up equipment whose main part turns while it works.' to term:rotating-equipment",
    "create node term:pump 'Pump'",
    "add definition 'Made-up rotating equipment that moves a liquid through a pipe.' to term:pump",
    "create exact synonym 'pump unit' for term:pump",
    "create edge term:pump skos:broader term:rotating-equipment",
    "create node term:compressor 'Compressor'",
    "add definition 'Made-up rotating equipment that raises the pressure of a gas.' to term:compressor",
    "create exact synonym 'gas compressor' for term:compressor",
    "create edge term:compressor skos:broader term:rotating-equipment",
    "create node term:static-equipment 'Static equipment'",
    "add definition 'Made-up equipment that has no main part that moves while it works.' to term:static-equipment",
    "create exact synonym 'fixed equipment' for term:static-equipment",
    "create node term:heat-exchanger 'Heat exchanger'",
    "add definition 'Made-up static equipment that moves heat from one fluid to another.' to term:heat-exchanger",
    "create exact synonym 'exchanger' for term:heat-exchanger",
    "create exact synonym 'HX' for term:heat-exchanger",
    "create edge term:heat-exchanger skos:broader term:static-equipment"]
TERM_FACTS = [
    ("module:sample-equipment-terms", "pattern", "vocabulary"),
    ("module:sample-equipment-terms", "title", "Sample Equipment Terms"),
    ("module:sample-equipment-terms", "description",
     "The made-up terms that the maintenance planners of a made-up refinery use for its equipment."),
    ("module:sample-equipment-terms", "source", "A made-up equipment glossary, 2026-11-20")]
ITEM_LINES = [
    "create node item:sample-marine-diesel 'Sample Marine Diesel'",
    "create edge item:sample-marine-diesel rdf:type party:Product",
    "add definition 'A made-up marine diesel fuel that the made-up terminal sells to ships.' to item:sample-marine-diesel",
    "create edge item:sample-marine-diesel skos:inScheme party:product",
    "create node item:sample-bunker-blend 'Sample Bunker Blend'",
    "create edge item:sample-bunker-blend rdf:type party:Product",
    "add definition 'A made-up blend of residual fuel that the made-up terminal sells to ships.' to item:sample-bunker-blend",
    "create edge item:sample-bunker-blend skos:inScheme party:product"]
ITEM_FACTS = [
    ("module:sample-products", "pattern", "reference-table"),
    ("module:sample-products", "title", "Sample Products"),
    ("module:sample-products", "description",
     "The made-up products that a made-up marine terminal sells, beside the products the party module lists."),
    ("module:sample-products", "source", "A made-up product list of a made-up marine terminal, 2026-11-20"),
    ("module:sample-products", "property", "skos:definition"),
    ("module:sample-products", "property", "skos:inScheme"),
    ("module:sample-products", "property", "party:pidxProductFamily"),
    ("item:sample-marine-diesel", "party:pidxProductFamily", "D"),
    ("item:sample-bunker-blend", "party:pidxProductFamily", "F")]
HAS_EXAMPLES = (ROOT / cut.ONTOLOGY / "sample-equipment-terms").exists() or (ROOT / cut.ONTOLOGY / "sample-products").exists()
needs_fresh = pytest.mark.skipif(HAS_EXAMPLES, reason="this copy holds a module of the guide's examples already")


def answers_of(path):
    return json.loads(path.read_text(encoding="utf-8"))["answers"]


def form(folder, example, answers=None, drop=(), sign_offs=SIGNED, name="module", number=""):
    """A new-module answers file: a shipped example's answers with some replaced or left out."""
    given = {k: v for k, v in answers_of(example).items() if k not in drop}
    data = {"format": 1, "form": "new-module", "catalogue_version": "1.2", "kpi_name": name,
            "request": {"number": number} if number else {}, "answers": {**given, **(answers or {})},
            "sign_offs": sign_offs, "consulted": {}, "example_of": "", "comment": ""}
    path = Path(folder) / f"{name}.new-module.json"
    path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8", newline="\n")
    return path


def report(path):
    pack = ROOT / "kpi-intake"
    return check.run(path, pack)


# The check refuses a module whose short key the release holds already, and then skips a vocabulary's own checks. A
# reader who follows the guide applies its example modules, so the check's tests give the module a name of its own.
OWN_NAME = "Sample Checked Terms"


def checked(folder, example, answers=None, **given):
    """The check's report on a shipped example's form, under OWN_NAME unless the answers name the module."""
    return report(form(folder, example, {"N1": OWN_NAME, **(answers or {})}, **given))


# ---------- the form and its check ----------

def test_the_catalogue_has_the_new_module_form_and_the_ontology_owner_signs_it_always():
    cat = catalogue.load(ROOT / "kpi-intake")
    assert catalogue.FORMS["new-module"] == "New module"
    assert [q["id"] for q in cat.questions_of("new-module")] == [f"N{i}" for i in range(1, 14)]
    signers = {s["id"]: s for s in cat.signers("new-module")}
    assert sorted(signers) == ["architect", "data-owner", "ontology-owner"]
    assert cat.is_needed(signers["ontology-owner"], "new-module", {})
    assert not cat.is_needed(signers["ontology-owner"], "term-change", {"T8": "yes"})


@needs_fresh
@pytest.mark.parametrize("example", [VOCABULARY, TABLE])
def test_each_shipped_example_is_complete_and_signed(example):
    assert report(example).complete, report(example).lines


def test_a_module_without_the_ontology_owners_signature_is_not_complete(tmp_path):
    signed = {k: v for k, v in SIGNED.items() if k != "ontology-owner"}
    found = checked(tmp_path, VOCABULARY, sign_offs=signed)
    assert not found.complete
    assert any("Ontology Owner has not signed" in b for b in found.blocking)


def test_new_modelling_asks_what_the_module_must_say_and_points_to_the_ai_draft(tmp_path):
    found = checked(tmp_path, VOCABULARY, {"N3": "new-modelling"}, drop=("N4", "N5", "N6", "N7"))
    assert not found.complete   # N13 is not answered
    assert any("New modelling: an AI draft or a specialist" in line for line in found.lines)
    found = checked(tmp_path, VOCABULARY, {"N3": "new-modelling", "N13": "Inspections of tanks, each on one date."},
                    drop=("N4", "N5", "N6", "N7"))
    assert found.complete, found.blocking
    assert any("--ai-draft" in line for line in found.lines)


@pytest.mark.parametrize("answers,message", [
    ({"N1": "Lane"}, 'the ontology has a module with the short key "lane" already'),
    ({"N7": ["", "Rotating equipment", "Valve", "", "Static equipment"]}, 'is under "Valve", which is not a term of N4'),
    ({"N4": ["Rotating equipment", "Pump", "pump", "Static equipment", "Heat exchanger"]}, "has the short key pump"),
])
def test_the_check_refuses_a_vocabulary_that_does_not_reconcile(tmp_path, answers, message):
    found = checked(tmp_path, VOCABULARY, answers)
    assert not found.complete
    assert any(message in b for b in found.blocking), found.blocking


GUIDES = ("HOW-TO-UPDATE.md", "HANDOUT.md")   # the documents that walk a reader through applying a new module


def python_n1_values(body, where):
    """The values a Python block gives N1: in a dict, as a keyword, by assignment to ["N1"], or in a JSON text the block
    holds. Fails when the block names N1 in any other way, except to read it with ["N1"] or .get("N1")."""
    tree = ast.parse(body)
    assigned = {id(target): node.value for node in ast.walk(tree) if isinstance(node, ast.Assign) for target in node.targets}
    found, texts, accounted, named = [], [], 0, 0
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and node.value == "N1" or isinstance(node, ast.Name) and node.id == "N1":
            named += 1
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and re.search(r"\bN1\b", node.value):
            try:
                texts += json_n1_values(json.loads(node.value))
            except ValueError:
                raise AssertionError(f"{where} names N1 inside a text that is no JSON") from None
        if isinstance(node, ast.Dict):
            given = [v for k, v in zip(node.keys, node.values) if isinstance(k, ast.Constant) and k.value == "N1"]
            found, accounted = found + given, accounted + len(given)
        elif isinstance(node, ast.keyword) and node.arg == "N1":
            found.append(node.value)
        elif isinstance(node, ast.Subscript) and isinstance(node.slice, ast.Constant) and node.slice.value == "N1":
            accounted += 1
            if isinstance(node.ctx, ast.Store):
                assert id(node) in assigned, f"{where} changes N1 in a way not read"
                found.append(assigned[id(node)])
        elif (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "get"
              and node.args and isinstance(node.args[0], ast.Constant) and node.args[0].value == "N1"):
            accounted += 1
    assert named == accounted, f"{where} names N1 in a place not read"
    return [ast.literal_eval(value) for value in found] + texts


def json_n1_values(data):
    """The N1 values anywhere in a JSON document."""
    if isinstance(data, dict):
        return [v for k, v in data.items() if k == "N1"] + [x for v in data.values() for x in json_n1_values(v)]
    return [x for v in data for x in json_n1_values(v)] if isinstance(data, list) else []


def guide_module_names(doc, text):
    """The N1 answers that a guide's code blocks give, read as Python or JSON reads them. Prose, a command's output and
    an excerpt of one of the two guides, whose own block this reads, may name N1. A block of another language may
    not, as this could not read the name."""
    from doc_snippets_parts.extract import extract
    names = []
    blocks, problems = extract(doc, text)
    assert not problems, problems   # a block the document test cannot read is a block this cannot read
    for block in blocks:
        shown = block.tag == "expect" or block.tag == "excerpt" and block.value in GUIDES
        if shown or not re.search(r"\bN1\b", block.body):
            continue   # a Python block may be an excerpt that is no whole program
        where = f"{doc}:{block.line}"
        if block.lang == "python":
            names += python_n1_values(block.body, where)
        elif block.lang == "json":
            names += json_n1_values(json.loads(block.body))
        else:
            raise AssertionError(f"{where} names N1 outside a Python block")
    assert all(isinstance(name, str) for name in names), names
    return names


def test_the_check_s_tests_name_a_module_that_no_guide_applies_and_the_release_does_not_hold(monkeypatch):
    """OWN_NAME's key is none of the modules that the shipped examples, the guides and the onboarding helper add, and
    none that the check finds in the release's pick lists, which is where the check looks."""
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    pack = ROOT / "kpi-intake"
    lists, names = picklists.load(pack)["lists"], []
    # A JSON form says which form it is; a workbook holds every form. Excel's lock file of an open workbook is no form.
    for path in sorted(p for p in EXAMPLES.rglob("*") if p.is_file() and not p.name.startswith("~$")):
        if path.suffix.lower() == ".json" and answer_files.read_json(path).form == "new-module" or path.suffix.lower() in (
                ".xlsx", ".xlsm"):
            names += rules.values(answer_files.read(path, catalogue.load(pack), lists, "new-module").answers, "N1")[:1]
    keys = set()
    for guide in GUIDES:
        text = (ROOT / guide).read_text(encoding="utf-8")
        names += guide_module_names(guide, text)
        keys |= set(re.findall(r"([a-z0-9-]+)\.new-module\.json", text))
        keys |= set(re.findall(r"Done\. ([a-z0-9-]+) \S+ is a new module", text))   # what the apply says it added
    helper = (ROOT / cut.ONTOLOGY / "release" / "onboard_example.py").read_text(encoding="utf-8")
    keys |= set(re.findall(r'^MODULE = "([^"]+)"', helper, re.MULTILINE))
    keys |= {nm.module_key(name) for name in names}
    assert {"sample-equipment-terms", "sample-products", "sample-tank-inspections", "sample-area"} <= keys, keys
    assert "Sample Tank Inspections" in names, names
    held = {m["id"] for m in lists["modules"]}
    assert {"core", "lane"} <= held, held
    key = nm.module_key(OWN_NAME)
    assert key not in keys | held, key


@pytest.mark.parametrize("written", ['"Sample Checked Terms"', '"Sample Checked " "Terms"', '("Sample Checked "\n "Terms")'])
def test_a_guide_s_module_name_is_read_as_python_reads_it(monkeypatch, written):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    block = (f'```python run=x\nanswers = {{"N1": {written}, "N2": "A text."}}\nform = {{}}\nform["N1"] = {written}\n'
             f'form.update(N1={written})\nanswers.update(N12=["Equipment glossary #2"], N1={written})\n```\n')
    assert guide_module_names("guide.md", block) == ["Sample Checked Terms"] * 4


def test_a_guide_may_name_n1_in_prose_comments_and_output_and_quote_an_excerpt(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    text = ('The JSON key "N1" holds the module\'s name, and N1 asks for it.\n\n'
            '```python run=x\n   "N13": "An inspection checks one tank "\n          "on one date."}\n```\n\n'
            '```python run=x\n# N1 gives the module its short key\nanswers = {"N1": "Sample Checked Terms"}\n```\n\n'
            '```text expect\nN1: the ontology has a module with the short key "lane" already.\n```\n\n'
            '```text excerpt=HOW-TO-UPDATE.md\nN1: the ontology has a module with the short key "lane" already.\n```\n\n'
            '```python run=x\nprint("signed", form["answers"]["N1"], answers.get("N1", ""))\n```\n\n'
            '```python run=x\nPath("f.json").write_text(\'{"answers": {"N1": "Sample Area"}}\')\n```\n\n'
            '```json file=form.json\n{"answers": {"N1": "Sample Products"}}\n```\n')
    assert guide_module_names("guide.md", text) == ["Sample Checked Terms", "Sample Area", "Sample Products"]


@pytest.mark.parametrize("text,message", [
    ('```bash run=x\necho \'{"N1": "Sample Checked Terms"}\' > form.json\n```\n', "names N1 outside a Python block"),
    ("```powershell run=x\npython -c \"f['answers'].update(N1='Sample Checked Terms')\"\n```\n", "names N1 outside a Python"),
    ('```python run=x\nN1 = "Sample Checked Terms"\nanswers = {"N1": N1}\n```\n', "names N1 in a place not read"),
    ('```python run=x\nanswers = {"N1": "Sample " + "Checked Terms"}\n```\n', "malformed node"),
    ('```python run=x\nform["N1"] += " Terms"\n```\n', "changes N1 in a way not read"),
    ("```python run=x\nPath('f.txt').write_text('N1 = Sample Checked Terms')\n```\n", "inside a text that is no JSON"),
    ('```text excerpt=kpi-intake/examples/x.json\n"N1": "Sample Checked Terms"\n```\n', "names N1 outside a Python"),
])
def test_a_guide_whose_n1_cannot_be_read_is_refused(monkeypatch, text, message):
    monkeypatch.syspath_prepend(str(ROOT / "scripts"))
    with pytest.raises((AssertionError, ValueError), match=message):
        guide_module_names("guide.md", text)


def test_the_check_refuses_an_item_with_a_value_missing(tmp_path):
    found = checked(tmp_path, TABLE, {"N11": ["A made-up fuel. | product", "A made-up blend. | product | F"]})
    assert any('"Sample Marine Diesel" has 2 values, and N9 picks 3' in b for b in found.blocking), found.blocking


def test_the_pick_lists_offer_classes_with_items_outside_ref_mpc_and_their_properties():
    lists = picklists.load(ROOT / "kpi-intake")["lists"]
    classes = {c["id"] for c in lists["classes"]}
    assert PARTY + "Product" in classes
    assert PARTY + "Brand" not in classes          # its items are MPC's own brands, in ref-mpc only
    assert "https://w3id.org/mpc/ontology/modules/system/System" not in classes   # the reference-item form adds systems
    properties = {p["id"]: p for p in lists["properties"]}
    assert properties[PARTY + "pidxProductFamily"]["kind"] == "typed"
    assert properties[str(SKOS.inScheme)]["kind"] == "item"
    assert not any(p["domain"] == str(SKOS.Concept) for p in lists["properties"])


# ---------- propose ----------

def propose(tmp_path, *paths):
    return propose_cmd.propose(paths, out=tmp_path / "proposals", release_root=ROOT, now=NOW, say=quiet)


def read(folder):
    return proposal.read(folder)


@needs_fresh
def test_a_vocabulary_becomes_its_terms_lines_and_the_modules_facts(tmp_path):
    folder, = propose(tmp_path, form(tmp_path, VOCABULARY, number="NM-1"))
    p = read(folder)
    assert (p.lines, p.facts, p.route, p.record["new_module"]) == (TERM_LINES, TERM_FACTS, "major", True)
    assert [s["role"] for s in p.record["signatures"]] == ["Data Owner", "Ontology Owner", "Architect"]
    assert 'The term "Pump" (under "Rotating equipment")' in (folder / "summary.txt").read_text(encoding="utf-8")


@needs_fresh
def test_a_reference_table_becomes_its_items_lines_and_facts(tmp_path):
    folder, = propose(tmp_path, form(tmp_path, TABLE, number="NM-2"))
    p = read(folder)
    assert (p.lines, p.facts, p.route) == (ITEM_LINES, ITEM_FACTS, "major")


@needs_fresh
@pytest.mark.parametrize("answers,message", [
    # A property of another class.
    ({"N9": [str(SKOS.definition), str(SKOS.inScheme), PARTY + "carries"]}, "is a property of data flow, and the items are of product"),
    # A value that names nothing the release holds.
    ({"N11": ["A made-up fuel. | no-such-list | D", "A made-up blend. | product | F"]}, 'the value "no-such-list", which names no'),
    # A value of the wrong datatype is refused by the table's checks, a shape the release holds by the shapes.
    ({"N11": ["A made-up fuel. | product | DD", "A made-up blend. | product | F"]}, "PIDX product family is one capital letter"),
    # A class's own rule that the properties leave unmet: a product is in the product list.
    ({"N9": [str(SKOS.definition)], "N11": ["A made-up fuel.", "A made-up blend."]}, "does not meet the release's shapes"),
])
def test_propose_refuses_a_reference_table_the_release_cannot_take(tmp_path, answers, message):
    with pytest.raises(propose_cmd.ProposeRefused) as refused:
        propose_cmd.propose([form(tmp_path, TABLE, answers)], out=tmp_path / "proposals", release_root=ROOT,
                            pack=ROOT / "kpi-intake", now=NOW, say=quiet)
    assert message in str(refused.value)
    assert not (tmp_path / "proposals").exists()


@needs_fresh
def test_check_changes_refuses_a_line_the_pattern_does_not_take():
    lines = [nm.kgcl.read_line(line) for line in TERM_LINES]
    with pytest.raises(ChangeRefused, match="a vocabulary's lines are about its terms"):
        nm.check_changes(lines + [nm.kgcl.read_line("create edge measure:x skos:broader term:pump")], TERM_FACTS, ROOT)
    with pytest.raises(ChangeRefused, match="a vocabulary takes no property"):
        nm.check_changes(lines, TERM_FACTS + [("term:pump", "skos:notation", "P1")], ROOT)
    cycle = lines + [nm.kgcl.read_line("create edge term:rotating-equipment skos:broader term:pump")]
    with pytest.raises(ChangeRefused, match="comes back to"):
        nm.check_changes(cycle, TERM_FACTS, ROOT)


@needs_fresh
def test_a_class_the_form_does_not_offer_is_refused_with_the_reason():
    lines = [nm.kgcl.read_line(line.replace("party:Product", "sys:System")) for line in ITEM_LINES]
    with pytest.raises(ChangeRefused, match="the reference-item form adds systems"):
        nm.check_changes(lines, ITEM_FACTS, ROOT)


@needs_fresh
def test_the_table_checks_refuse_a_row_that_does_not_reconcile():
    mp = nm.patterns(ROOT)
    spec = {"module": "x", "pattern": "reference-table", "properties": [
        {"iri": "http://purl.org/dc/terms/date", "curie": "dcterms:date", "label": "date", "kind": "typed",
         "datatype": "http://www.w3.org/2001/XMLSchema#date"}], "prefixes": {}, "depends_on": []}
    found = mp.problems(spec, [{"item_id": "a", "name": "A", "dcterms:date": "2026-13-40"},
                               {"item_id": "a", "name": "a", "dcterms:date": "2026-11-20"}])
    assert any("is not a value of the datatype" in f for f in found)
    assert any("the key is used twice" in f for f in found)
    assert any("is used twice" in f and "name" in f for f in found)


# ---------- apply ----------

def full_release(tmp_path):
    """A Git copy of the whole release, as a reader's copy is."""
    root = tmp_path / "release"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv", ".pytest_cache"))
    git(root, "init", "-q", "-b", "work")
    git(root, "config", "user.name", "Sample Runner")
    git(root, "config", "user.email", "runner@example.invalid")
    git(root, "add", "-A")
    git(root, "commit", "-q", "-m", "The release as received")
    return root


@needs_fresh
def test_apply_refuses_a_new_module_without_the_ontology_owner(tmp_path):
    folder, = propose(tmp_path, form(tmp_path, VOCABULARY, number="NM-3"))
    record = json.loads((folder / "approval.json").read_text(encoding="utf-8"))
    record["signatures"] = [s for s in record["signatures"] if s["role"] != "Ontology Owner"]
    (folder / "approval.json").write_text(json.dumps(record), encoding="utf-8")
    with pytest.raises(ChangeRefused, match="a new module needs the signature of the Ontology Owner"):
        apply_cmd.plan([folder], ROOT)


@needs_fresh
def test_apply_takes_one_new_module_a_run(tmp_path):
    one, two = propose(tmp_path, form(tmp_path, VOCABULARY, number="NM-4", name="a"),
                       form(tmp_path, TABLE, number="NM-5", name="b"))
    with pytest.raises(ChangeRefused, match="a new module is applied in a run of its own"):
        apply_cmd.plan([one, two], ROOT)


@needs_fresh
def test_compare_refuses_a_triple_no_line_states(tmp_path):
    root = tmp_path / "release"
    shutil.copytree(ROOT / cut.ONTOLOGY / "release", root / cut.ONTOLOGY / "release",
                    ignore=shutil.ignore_patterns("__pycache__", "frozen"))
    mp = nm.patterns(root)
    spec, rows = nm.split([nm.kgcl.read_line(line) for line in TERM_LINES], TERM_FACTS, ROOT)
    folder = root / cut.ONTOLOGY / spec["module"]
    folder.mkdir()
    (folder / mp.builder_name(spec["module"])).write_text(mp.builder_text(spec, "NM-6"), encoding="utf-8")
    g = mp.build(spec, rows)
    assert nm.compare_graph(g, spec, mp) == (sorted(TERM_LINES), TERM_FACTS)
    g.add((URIRef(mp.item_base(spec) + "pump"), SKOS.note, nm_literal("A note no line states.")))
    with pytest.raises(ChangeRefused, match="1 triples that no line and no fact"):
        nm.compare_graph(g, spec, mp)


def nm_literal(text):
    from rdflib import Literal
    return Literal(text, lang="en")


@needs_fresh
@pytest.mark.skipif(shutil.which("git") is None, reason="Git is not installed")
@pytest.mark.parametrize("example,key,lines,output", [
    (VOCABULARY, "sample-equipment-terms", TERM_LINES, "terms.ttl"),
    (TABLE, "sample-products", ITEM_LINES, "items.ttl")])
def test_apply_writes_registers_and_releases_the_module(tmp_path, no_global_git, example, key, lines, output):
    root = full_release(tmp_path)
    folder, = propose_cmd.propose([form(tmp_path, example, number="NM-2026-009")], out=tmp_path / "proposals",
                                  release_root=root, now=NOW, say=quiet)
    said = []
    files = apply_cmd.apply([folder], root, say=said.append, now=NOW)
    assert said[-1].startswith("Run the full check before you load: ")  # the line the ontology-change skill reads
    assert said[-2].startswith(f"Done. {key} 1.0.0 is a new module (major).")
    change = folder.name   # NM-2026-009, or NM-2026-009-2 in a copy that holds that number already
    assert change == "NM-2026-009" or (change.startswith("NM-2026-009-") and change[12:].isdigit()), change
    assert git(root, "log", "-1", "--format=%s").strip() == f"Apply the new module {change}: {key} 1.0.0"
    assert git(root, "status", "--porcelain") == ""
    ont = root / cut.ONTOLOGY
    package = Graph().parse(ont / "releases" / key / "1.0.0" / f"{key}.ttl")
    assert nm.compare(root, key)[0] == sorted(lines)
    assert len(package) > len(Graph().parse(ont / key / output))   # the header of the package is added
    manifest = json.loads((ont / "releases" / key / "1.0.0" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["approved_by"]["who"] == "The Ontology Owner"
    assert manifest["approved_by"]["recorded_in"] == f"approvals/{change}.json"
    assert approval.read_record(ont / "approvals" / f"{change}.json")["new_module"] is True
    for place in ("scripts/check.sh", f"{cut.ONTOLOGY.as_posix()}/projection/pipeline.py",
                  f"{cut.ONTOLOGY.as_posix()}/MODULES.md", f"{cut.ONTOLOGY.as_posix()}/competency-questions.md"):
        assert place in files and key in (root / place).read_text(encoding="utf-8")
    # A role names the approver in the graph files; the signer's name stays in the approval record only.
    for path in (ont / "releases" / key / "1.0.0").iterdir():
        assert "A Data Owner" not in path.read_text(encoding="utf-8")
    # The same proposal again is refused: the release holds its approval record and the module.
    with pytest.raises(ChangeRefused):
        apply_cmd.apply([folder], root, say=quiet, now=NOW)


# ---------- the first review round's findings ----------

def renamed(facts, key, title):
    """The facts of a module under another name."""
    return [(f"module:{key}" if s.startswith("module:") else s, p, title if p == "title" else v) for s, p, v in facts]


@needs_fresh
@pytest.mark.parametrize("lines,facts,key,title", [
    (TERM_LINES, TERM_FACTS, "dp", "DP"),        # the data-product module's prefix
    (TERM_LINES, TERM_FACTS, "term", "Term"),    # the prefix of a vocabulary's own terms
    (TERM_LINES, TERM_FACTS, "skos", "SKOS"),    # a standard prefix
    (ITEM_LINES, ITEM_FACTS, "item", "Item"),    # the prefix of a reference table's own items
])
def test_split_refuses_a_module_whose_prefix_is_taken_or_reserved(lines, facts, key, title):
    with pytest.raises(ChangeRefused, match=f"the prefix {key} that the module's name gives is taken"):
        nm.split([nm.kgcl.read_line(line) for line in lines], renamed(facts, key, title), ROOT)


def test_a_hyphenated_module_name_gives_a_prefix_the_neo4j_load_accepts():
    """The prefix is the key with its hyphens dropped. The Neo4j load refuses a prefix that holds its separator, so
    the old form, an underscore for each hyphen, would make a release the load refuses."""
    import importlib.util
    scripts = ROOT / "skills" / "ontology-to-lpg" / "scripts"
    sys.path.insert(0, str(scripts))
    try:
        spec = importlib.util.spec_from_file_location("kpi_store_test_lpg_build", scripts / "build.py")
        build = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(build)
    finally:
        sys.path.remove(str(scripts))
    sep = nm._separator(ROOT)
    assert sep == json.loads((ROOT / cut.ONTOLOGY / nm.RUN_CONFIG).read_text(encoding="utf-8"))["separator"] == "_"
    release = sorted(nm._taken_prefixes(ROOT))
    for key in ("sample-tank-inspections", "crack-spreads", "tier-a"):
        assert nm.prefix_of(key) == key.replace("-", "")
        build.check_prefixes(release + [nm.prefix_of(key)], sep)   # no Refusal
        with pytest.raises(build.Refusal):
            build.check_prefixes(release + [key.replace("-", "_")], sep)


@needs_fresh
def test_split_refuses_a_prefix_that_holds_the_load_s_separator(monkeypatch):
    monkeypatch.setattr(nm, "_separator", lambda root: "er")   # a separator that the prefix "termsofx" holds
    with pytest.raises(ChangeRefused, match="the prefix termsofx that the module's name gives holds 'er' or two underscores"):
        nm.split([nm.kgcl.read_line(line) for line in TERM_LINES], renamed(TERM_FACTS, "terms-of-x", "Terms of X"), ROOT)


@needs_fresh
def test_registering_refuses_a_prefix_the_release_binds_already():
    spec, rows = nm.split([nm.kgcl.read_line(line) for line in TERM_LINES], TERM_FACTS, ROOT)
    spec["prefix"] = "dp"
    module = nm.module_of(spec, rows, "NM-7", "The words.", "2026-11-20", ROOT)
    with pytest.raises(Exception, match="binds dp twice"):
        nm.places(ROOT).register(module, str(ROOT), "2026-11-20", write=False)


@needs_fresh
def test_split_refuses_a_module_key_that_starts_with_a_digit():
    with pytest.raises(ChangeRefused, match="must start with a letter"):
        nm.split([nm.kgcl.read_line(line) for line in TERM_LINES], renamed(TERM_FACTS, "3pl-terms", "3PL Terms"), ROOT)


@pytest.mark.parametrize("name,message", [
    ("3PL Terms", "must start with a letter"), ("Term", "is a prefix the ontology keeps for itself")])
def test_the_check_refuses_a_module_name_that_gives_no_prefix(tmp_path, name, message):
    found = report(form(tmp_path, VOCABULARY, {"N1": name}))
    assert any(message in b for b in found.blocking), found.blocking


@needs_fresh
def test_compare_refuses_a_vocabulary_that_lost_its_scheme_or_has_a_wrong_notation():
    mp = nm.patterns(ROOT)
    spec, rows = nm.split([nm.kgcl.read_line(line) for line in TERM_LINES], TERM_FACTS, ROOT)
    scheme = URIRef(mp.scheme(spec))
    g = mp.build(spec, rows)
    for triple in [t for t in g if scheme in (t[0], t[2]) or t[1] in (SKOS.notation, SKOS.inScheme)]:
        g.remove(triple)
    with pytest.raises(ChangeRefused, match="does not hold"):
        nm.compare_graph(g, spec, mp)
    g = mp.build(spec, rows)
    pump = URIRef(mp.item_base(spec) + "pump")
    g.remove((pump, SKOS.notation, None))
    g.add((pump, SKOS.notation, nm_literal("pump")))
    with pytest.raises(ChangeRefused):
        nm.compare_graph(g, spec, mp)


@needs_fresh
def test_compare_refuses_an_item_value_of_the_wrong_datatype_or_language():
    from rdflib import Literal
    from rdflib.namespace import XSD
    mp = nm.patterns(ROOT)
    spec, rows = nm.split([nm.kgcl.read_line(line) for line in ITEM_LINES], ITEM_FACTS, ROOT)
    diesel = URIRef(mp.item_base(spec) + "sample-marine-diesel")
    lines, facts = nm.compare_graph(mp.build(spec, rows), spec, mp)
    assert (lines, sorted(facts)) == (sorted(ITEM_LINES), sorted(ITEM_FACTS))
    for prop, wrong in ((URIRef(PARTY + "pidxProductFamily"), nm_literal("D")),
                        (SKOS.definition, Literal("A made-up marine diesel fuel that the made-up terminal sells to ships.", lang="fr")),
                        (SKOS.definition, Literal("A made-up marine diesel fuel that the made-up terminal sells to ships.",
                                                  datatype=XSD.string))):
        g = mp.build(spec, rows)
        g.remove((diesel, prop, None))
        g.add((diesel, prop, wrong))
        with pytest.raises(ChangeRefused):
            nm.compare_graph(g, spec, mp)


def test_the_round_trip_compares_the_properties_in_their_order():
    lines, facts = list(ITEM_LINES), [list(f) for f in ITEM_FACTS]
    apply_cmd._holds_the_proposal("sample-products", lines, facts, ITEM_LINES, ITEM_FACTS)
    moved = [f for f in facts if f[1] != "property"] + [f for f in reversed(facts) if f[1] == "property"]
    with pytest.raises(cut.CutFailed, match="in the order"):
        apply_cmd._holds_the_proposal("sample-products", lines, moved, ITEM_LINES, ITEM_FACTS)


TST = nm.MODULES_NS + "tst/"


def small_release(*triples):
    """A release of one module, tst, that holds the triples."""
    from rdflib import Namespace
    g = Graph()
    g.bind("tst", Namespace(TST))
    for s, p, o in triples:
        g.add((URIRef(TST + s), URIRef(p), o if not isinstance(o, str) else URIRef(TST + o)))
    return nm.Release(ROOT, graphs={"tst": g})


def test_an_item_of_a_subclass_of_the_range_is_a_value_of_the_property():
    from rdflib import Literal
    release = small_release(("Pump", nm.RDFS + "subClassOf", "Equipment"), ("p-101", nm.RDF + "type", "Pump"),
                            ("p-101", nm.SKOS + "prefLabel", Literal("P-101", lang="en")))
    info = {"range": TST + "Equipment", "label": "equipment (tst:equipment)"}
    assert nm._item_named(release, info, "P-101", "An item") == "tst:p-101"


def test_a_subject_with_no_type_belongs_to_the_module_that_holds_it():
    from rdflib import Literal
    release = small_release(("note", nm.SKOS + "prefLabel", Literal("A note", lang="en")))
    assert nm._owner(release, TST + "note") == ["tst"]


def test_a_warning_or_an_info_of_a_shape_does_not_refuse_the_module():
    from rdflib import BNode, Literal
    report_ = Graph()
    own = nm.MODULES_NS + "x/"
    for severity, message in (("Warning", "a warning"), ("Info", "a note"), ("Violation", "a violation")):
        r = BNode()
        report_.add((r, URIRef(nm.RDF + "type"), URIRef(nm.SH + "ValidationResult")))
        report_.add((r, URIRef(nm.SH + "focusNode"), URIRef(own + "item/a")))
        report_.add((r, URIRef(nm.SH + "resultSeverity"), URIRef(nm.SH + severity)))
        report_.add((r, URIRef(nm.SH + "resultMessage"), Literal(message)))
    assert nm._violations(report_, small_release(), own) == ["item:a: a violation"]


def test_a_closed_shape_refuses_a_citation_on_an_item_so_the_form_says_where_n12_goes():
    """A reference table's items carry no citation: the market-data module's closed shape mkt:NoPrices refuses
    dcterms:bibliographicCitation on a benchmark, a class a reference table may hold items of. N12 says so."""
    from pyshacl import validate
    from rdflib import Literal
    mkt = "https://w3id.org/mpc/ontology/modules/market-data/"
    shapes = Graph().parse(ROOT / cut.ONTOLOGY / "market-data" / "shapes.ttl")
    data = Graph()
    item = URIRef(nm.MODULES_NS + "x/item/a")
    data.add((item, URIRef(nm.RDF + "type"), URIRef(mkt + "Benchmark")))
    data.add((item, URIRef(mkt + "benchmarkKind"), URIRef(mkt + "benchmark-kind/product-benchmark")))
    before = validate(data, shacl_graph=shapes, advanced=True)[1]   # other shapes ask for more of a benchmark
    data.add((item, URIRef(nm.DCTERMS + "bibliographicCitation"), Literal("A document, 2026", lang="en")))
    conforms_after, after, text = validate(data, shacl_graph=shapes, advanced=True)
    release, own = small_release(), nm.MODULES_NS + "x/"
    price = "item:a: A series or benchmark carries its definition, never a price."
    assert price not in nm._violations(before, release, own), nm._violations(before, release, own)
    assert not conforms_after and price in nm._violations(after, release, own), text
    n12 = catalogue.load(ROOT / "kpi-intake").by_id["N12"]["feeds"]
    assert "each term or item" not in n12 and "README" in n12


@pytest.mark.parametrize("answers,message", [
    ({"N7": ["", "Pump", "Rotating equipment", "", "Static equipment"]}, "comes back to"),            # self
    ({"N7": ["Pump", "Rotating equipment", "Rotating equipment", "", "Static equipment"]}, "comes back to"),  # a cycle
    ({"N6": ["", "Pump", "gas compressor", "fixed equipment", "exchanger; HX"]}, "the term's own name"),
    ({"N6": ["", "pump unit; Pump Unit", "gas compressor", "fixed equipment", "exchanger; HX"]}, "named twice"),
])
def test_the_check_refuses_a_vocabulary_whose_hierarchy_or_other_names_do_not_reconcile(tmp_path, answers, message):
    found = checked(tmp_path, VOCABULARY, answers)
    assert not found.complete
    assert any(message in b for b in found.blocking), found.blocking


@pytest.mark.parametrize("answers,message", [
    ({"N11": ["A made-up fuel. |  | D", "A made-up blend. | product | F"]}, "has an empty value"),
    ({"N10": ["Marine Diesel", "Marine-Diesel"]}, "the same short key"),
    ({"N10": ["Marine Diesel", "--"]}, "no letter or digit"),
])
def test_the_check_refuses_an_item_with_an_empty_value_or_a_short_key_that_does_not_fit(tmp_path, answers, message):
    found = checked(tmp_path, TABLE, answers)
    assert not found.complete
    assert any(message in b for b in found.blocking), found.blocking


@pytest.mark.parametrize("row", ["pump,Pump", "pump,Pump,A pump.,,,extra"])
def test_a_table_row_with_too_few_or_too_many_cells_is_refused_in_words(tmp_path, row):
    mp = nm.patterns(ROOT)
    spec = {"module": "x", "pattern": "vocabulary"}
    (tmp_path / "terms.csv").write_text("term_id,name,definition,other_names,broader\n" + row + "\n", encoding="utf-8")
    with pytest.raises(mp.TableError, match="row 2"):
        mp.read_table(str(tmp_path), spec)


@pytest.mark.parametrize("title", ['Tier """ A', 'Tier "A"', "Tier ''' A"])
def test_a_title_with_quotes_gives_builder_and_test_files_that_parse(title):
    import ast
    mp = nm.patterns(ROOT)
    spec = {"module": "tier-a", "pattern": "vocabulary", "prefix": "tiera", "title": title, "description": "D.",
            "citation": "C."}
    for text in (mp.builder_text(spec, "NM-8"), mp.test_text(spec, [{"term_id": "a", "name": "A"}])):
        assert title in ast.get_docstring(ast.parse(text))


@pytest.mark.parametrize("text, match", [
    ("[]", "JSON object"), ("null", "JSON object"), ("{not json", "JSON object"),
    ('{"separator": 1}', "not a non-empty string"), ('{"separator": ""}', "not a non-empty string"),
    ('{"separator": false}', "not a non-empty string"), ('{"separator": ["_"]}', "not a non-empty string"),
])
def test_a_malformed_run_configuration_is_refused(tmp_path, text, match):
    """Review round 1: a run configuration that is not an object, or whose separator is not a non-empty string, is
    refused, never read as n10s's separator and never a crash."""
    path = tmp_path / cut.ONTOLOGY / nm.RUN_CONFIG
    path.parent.mkdir(parents=True)
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ChangeRefused, match=match):
        nm._separator(tmp_path)


def test_a_run_configuration_without_a_separator_gives_n10s_s_own(tmp_path):
    path = tmp_path / cut.ONTOLOGY / nm.RUN_CONFIG
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    assert nm._separator(tmp_path) == nm.N10S_SEPARATOR
