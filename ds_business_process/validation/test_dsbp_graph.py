#!/usr/bin/env python3
"""Tests for dsbp_graph.py. Installed from the consistency-graph skill.

Keep the generic tests as they are. Replace the example fixture and the
example-specific tests with ones that cover every source form your parsers
read and every kind of finding your check can raise: each check needs a test
that fails when the check is removed. The relate tests skip where relate is
not installed, as on CI.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "dsbp_graph.py")
sys.path.insert(0, HERE)
import dsbp_graph  # noqa: E402

REGISTER = """# Decision register

| ID | Question | Decision | Owner's words | Date, place |
|---|---|---|---|---|
| DSBP-DEC-0001 | Q1 | First. Superseded on 2026-11-24 by DSBP-DEC-0003. | "yes" | 2026-11-23, thread |
| DSBP-DEC-0002 | Q2 | Second. Amended on 2026-11-25 by DSBP-DEC-0004. | "yes" | 2026-11-23, thread |
| DSBP-DEC-0003 | Q3 | Third, replacing 0001. | "yes" | 2026-11-24, thread |
| DSBP-DEC-0004 | Q4 (amends DSBP-DEC-0002) | Fourth. | "yes" | 2026-11-25, thread |
## Open questions

| ID | Question | Raised | Closed by |
|---|---|---|---|
| DSBP-Q-1 | Is it loading? | 2026-11-27 | DSBP-DEC-0004 |
"""

QUESTIONS = """# Competency questions

Status: 2 of the 3 questions are locked; 1 held.

1. Which process is the parent of P?
2. Which role does R hold? *(Held: evidence needed.)*
3. Which measure does M feed?
"""

B3 = """key,baseline_id,change,decision
,CM-1,rename,DSBP-DEC-0001
,CM-2,move,DSBP-DEC-0002
,CM-3,exclude,DSBP-DEC-0003
NEW:a,,new,DSBP-DEC-0004
"""

GAPS = "id,need\nSG-01,a\nSG-02,b\n"

STATUS = """# Build status

B3 has 1 renames, 1 moves, 1 exclusions and 1 new concepts (DSBP-DEC-0001 to 0004).
Turn `registers/skill-gaps.csv` (2 rows; SG-01 is done) into a pull request. 2 Step 4 relationship facts.
See `registers/decision-register.md`.
"""

GOAL = "# Goal\n\n1. Every file has a row in `migration/files.csv`.\n"

FACTS = "subject,predicate,object\na,b,c\nd,e,f\n"

GENERIC_TABLE = "| Decision | Title |\n|---|---|\n| D1 | Use a queue |\n| D2 | Use a cache |\n"

SOURCES = {
    dsbp_graph.REGISTER: REGISTER, dsbp_graph.QUESTIONS: QUESTIONS, dsbp_graph.B3_CHANGES: B3,
    dsbp_graph.SKILL_GAPS: GAPS, dsbp_graph.BUILD_STATUS: STATUS, dsbp_graph.GOAL: GOAL,
    dsbp_graph.STEP4_FACTS: FACTS,
}


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


class Fixture(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        for rel, text in SOURCES.items():
            write(self.root, rel, text)

    def tearDown(self):
        self.tmp.cleanup()

    def findings(self):
        return dsbp_graph.check(dsbp_graph.build(self.root))

    def cli(self, *args):
        env = dict(os.environ, DSBP_GRAPH_ROOT=self.root)
        return subprocess.run([sys.executable, SCRIPT, *args], env=env, capture_output=True, text=True, timeout=60)


class Generic(Fixture):
    def test_markdown_tables_read_rows_by_header(self):
        tables = dsbp_graph.markdown_tables(GENERIC_TABLE + "\ntext\n\n| A | B |\n|:-|-:|\n| 1 | 2 |\n")
        self.assertEqual([h for h, _ in tables], [["Decision", "Title"], ["A", "B"]])
        self.assertEqual(tables[1][1][0]["B"], "2")

    def test_an_empty_last_cell_with_no_space_is_kept(self):
        # "| 1 ||" ends with two pipes: removing every outer pipe would lose the empty cell.
        tables = dsbp_graph.markdown_tables("| A | B | C |\n|---|---|---|\n| 1 | 2 ||\n")
        row = tables[0][1][0]
        self.assertEqual((row["_cells"], row["C"]), (3, ""))

    def test_a_separator_needs_dashes(self):
        # "| : | : |" holds only colons; it is a row, not the line under a header.
        self.assertEqual(dsbp_graph.markdown_tables("| P | Q |\n| : | : |\n| r | s |\n"), [])

    def test_tables_in_fenced_code_are_skipped(self):
        text = "```\n| X | Y |\n|---|---|\n| in | code |\n```\n| A |\n|---|\n| 1 |\n"
        self.assertEqual([h for h, _ in dsbp_graph.markdown_tables(text)], [["A"]])

    def test_clashes_compare_type_as_well_as_value(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Valve", "V-1", "a.md", size="3", open=True)
        g.node("Valve", "V-1", "b.json", size=3, open=1)
        clashes = g.clashes()
        self.assertEqual(len(clashes), 2, clashes)
        self.assertTrue(any("size" in c and "'3'" in c and "says 3" in c for c in clashes), clashes)

    def test_one_source_stating_a_value_twice_compares_type(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Valve", "V-1", "a.json", open=True, n=1)
        g.node("Valve", "V-1", "a.json", open=1, n=1.0)
        self.assertEqual(len([p for p in g.problems if "states" in p and "twice" in p]), 2, g.problems)

    def test_one_source_stating_a_list_twice_compares_element_types(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Valve", "V-1", "a.json", nums=[1], flags=[True], same=[1, "a"])
        g.node("Valve", "V-1", "a.json", nums=[1.0], flags=[1], same=[1, "a"])
        self.assertEqual(sorted(p.split(" states ")[1].split(" ")[0] for p in g.problems), ["flags", "nums"])

    def test_list_properties_reach_the_cypher_and_other_shapes_are_refused(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Pump", "P-1", "a.md", tags=["a", "b"], size=3, spec={"x": 1})
        self.assertIn('`tags`: ["a", "b"]', dsbp_graph.cypher_seed(g))
        self.assertEqual([p for p in g.problems if "gives spec a dict" in p], [
            "P-1: a.md gives spec a dict; use text, a number, true/false or a list of those"])

    def test_labels_and_link_types_must_be_plain_names(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Work Request", "WR-1", "a.md")
        g.node("Pump", "P-1", "a.md")
        g.node("Pump", "P-2", "a.md")
        g.link("P-1", "clarified by", "P-2", "a.md")
        self.assertIn("WR-1: a.md gives the label 'Work Request'; use letters, digits and _", g.problems)
        self.assertIn("P-1: a.md gives the link type 'clarified by'; use letters, digits and _", g.problems)
        seed = dsbp_graph.cypher_seed(g)
        self.assertNotIn("Work Request", seed)
        self.assertNotIn("clarified by", seed)

    def test_missing_sources_are_reported_once_each(self):
        empty = tempfile.TemporaryDirectory()
        try:
            findings = dsbp_graph.check(dsbp_graph.build(empty.name))
        finally:
            empty.cleanup()
        self.assertEqual(sorted(f for f in findings if "missing" in f),
                         sorted(f"{rel}: source is missing" for rel in
                                (dsbp_graph.REGISTER, dsbp_graph.QUESTIONS, dsbp_graph.B3_CHANGES,
                                 dsbp_graph.SKILL_GAPS, dsbp_graph.BUILD_STATUS)))

    def test_reserved_property_names_are_refused(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Pump", "P-1", "a.md", id="other", sources="x")
        self.assertEqual(len([p for p in g.problems if "reserved property" in p]), 2, g.problems)
        self.assertNotIn('"other"', dsbp_graph.cypher_seed(g))

    def test_a_bad_required_link_direction_is_reported(self):
        saved = dsbp_graph.REQUIRED_LINKS
        dsbp_graph.REQUIRED_LINKS = [("Change", "CITES", "outbound", "x")]
        try:
            self.assertIn("REQUIRED_LINKS: Change CITES has direction 'outbound'; use 'out' or 'in'",
                          self.findings())
        finally:
            dsbp_graph.REQUIRED_LINKS = saved

    def test_argument_errors_come_before_reading_sources(self):
        empty = tempfile.TemporaryDirectory()
        try:
            env = dict(os.environ, DSBP_GRAPH_ROOT=empty.name)
            for args in (("nonsense",), ("summary", "x"), ("impact",)):
                with self.subTest(args):
                    p = subprocess.run([sys.executable, SCRIPT, *args], env=env, capture_output=True, text=True, timeout=60)
                    self.assertEqual(p.returncode, 2, p.stderr)
                    self.assertNotIn("Traceback", p.stderr)
        finally:
            empty.cleanup()

    def test_two_sources_that_disagree_make_a_clash_not_a_choice(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Pump", "P-1", "spec.md", name="Feed pump")
        g.node("Pump", "P-1", "sheet.py", name="FEED PUMP A")
        g.node("Pump", "P-1", "other.md")
        clashes = g.clashes()
        self.assertEqual(len(clashes), 1)
        self.assertIn("sheet.py says 'FEED PUMP A'", clashes[0])
        self.assertIn("spec.md says 'Feed pump'", clashes[0])

    def test_one_id_with_two_labels_names_every_source_on_each_side(self):
        g = dsbp_graph.Graph(self.root)
        g.node("Pump", "X-1", "a.md")
        g.node("Valve", "X-1", "b.md")
        g.node("Pump", "X-1", "c.md")
        g.node("Tank", "X-1", "d.md")
        self.assertEqual(g.clashes(), ["X-1: sources disagree on its label: a.md, c.md call it a Pump; "
                                       "d.md calls it a Tank; b.md calls it a Valve"])

    def test_cli_arguments(self):
        self.assertEqual(self.cli("summary").returncode, 0)
        for args in (("summary", "x"), ("check", "--strict"), ("export", "x"), ("impact",),
                     ("impact", "nope"), ("query",), ("nonsense",), ("help", "x")):
            with self.subTest(args):
                self.assertEqual(self.cli(*args).returncode, 2, args)


class Project(Fixture):
    def test_consistent_sources_pass(self):
        self.assertEqual(self.findings(), [])
        p = self.cli("check")
        self.assertEqual((p.returncode, p.stdout.strip()), (0, "dsbp_graph: the sources agree"))

    def test_summary_counts(self):
        self.assertEqual(json.loads(self.cli("summary").stdout), {
            "nodes": {"Change": 4, "Decision": 4, "Document": 6, "PendingPath": 1, "Question": 3, "SkillGap": 2},
            "links": {"AMENDED_BY": 1, "AMENDS": 1, "CITES": 16, "PROMISES": 1, "SUPERSEDED_BY": 1}})

    def test_short_and_range_citations_expand(self):
        self.assertEqual([i for _, i in dsbp_graph.cited("DSBP-DEC-0012 and 0016 to 0018, 0020")],
                         ["DSBP-DEC-0012", "DSBP-DEC-0016", "DSBP-DEC-0017", "DSBP-DEC-0018", "DSBP-DEC-0020"])

    def test_decision_amendment_checks_each_target_in_an_instruction(self):
        for clause in ("Amend DSBP-DEC-0002, DSBP-DEC-0001, and 0003.",
                       "Amend DSBP-DEC-0002 and 0003.",
                       "Amend DSBP-DEC-0002 to DSBP-DEC-0003."):
            with self.subTest(clause=clause):
                write(self.root, dsbp_graph.REGISTER, REGISTER.replace("Fourth.", clause))
                findings = self.findings()
                self.assertTrue(any("DSBP-DEC-0004 amends DSBP-DEC-0003" in item for item in findings))
                self.assertFalse(any("DSBP-DEC-0004 amends DSBP-DEC-0002" in item for item in findings))
                if "0001" in clause:
                    self.assertTrue(any("DSBP-DEC-0004 amends DSBP-DEC-0001" in item for item in findings))

    def test_decision_extension_requires_the_other_row_to_name_it(self):
        text = REGISTER.replace("Fourth.", "Extend DSBP-DEC-0003.")
        write(self.root, dsbp_graph.REGISTER, text)
        self.assertTrue(any("DSBP-DEC-0004 extends DSBP-DEC-0003" in item for item in self.findings()))
        write(self.root, dsbp_graph.REGISTER,
              text.replace("replacing 0001.", "replacing 0001. Extended on 2026-11-25 by DSBP-DEC-0004."))
        self.assertEqual(self.findings(), [])

    def test_each_kind_of_finding_is_reported(self):
        # (finding, file to change, old text, new text): one case per check, so removing a check fails its case.
        cases = [
            # Link to nothing: a cited decision the register does not hold.
            ("DSBP-DEC-0009 is not defined by any source", dsbp_graph.BUILD_STATUS, "0001 to 0004", "0001 to 0004, 0009"),
            ("DSBP-DEC-0009 is not defined by any source", dsbp_graph.B3_CHANGES, "new,DSBP-DEC-0004", "new,DSBP-DEC-0009"),
            # Link stated on one side only.
            ("DSBP-DEC-0004 amends DSBP-DEC-0002, but DSBP-DEC-0002's row does not name DSBP-DEC-0004",
             dsbp_graph.REGISTER, " Amended on 2026-11-25 by DSBP-DEC-0004.", ""),
            ("DSBP-DEC-0001 superseded by DSBP-DEC-0003, but DSBP-DEC-0003's row does not name DSBP-DEC-0001",
             dsbp_graph.REGISTER, "Third, replacing 0001.", "Third."),
            # Element with a required link missing.
            ("B3:CM-2: a Change with no CITES link", dsbp_graph.B3_CHANGES, "move,DSBP-DEC-0002", "move,"),
            # Counts that do not add up.
            ("says 2 of 3 questions are locked; ds_business_process/foundations/competency-questions.md locks 1 of 3",
             dsbp_graph.QUESTIONS, "3. Which measure does M feed?", "3. Which measure does M feed? *(Held)*"),
            ("says 2 questions are held", dsbp_graph.QUESTIONS, "1 held.", "2 held."),
            # A question moved to the company layer is neither locked nor held.
            ("says 2 of 3 questions are locked; ds_business_process/foundations/competency-questions.md locks 1 of 3",
             dsbp_graph.QUESTIONS, "3. Which measure does M feed?", "3. Which measure does M feed? *(Moved)*"),
            ("says 1 questions are moved", dsbp_graph.QUESTIONS, "1 held.", "1 held; 1 moved."),
            # A count after "locked and" or "locked," is a count, not the end of a list.
            ("says 9 questions are moved", dsbp_graph.QUESTIONS, "1 held.", "1 held, 2 locked and 9 moved."),
            ("says 9 questions are moved", dsbp_graph.QUESTIONS, "1 held.", "1 held, 2 locked, 9 moved."),
            ("says B3 has {'rename': 2, 'move': 1, 'exclude': 1, 'new': 1}", dsbp_graph.BUILD_STATUS,
             "1 renames", "2 renames"),
            ("SkillGap: the sources define 2, but ds_business_process/BUILD-STATUS.md says 3",
             dsbp_graph.BUILD_STATUS, "(2 rows;", "(3 rows;"),
            ("says 3 Step 4 facts", dsbp_graph.BUILD_STATUS, "2 Step 4", "3 Step 4"),
            ("promises no skill-gap count", dsbp_graph.BUILD_STATUS, "(2 rows;", "(two rows;"),
            # Link to nothing: a path no file holds; in GOAL it is pending, not a finding.
            ("points to registers/gone.md, which is not in the repository", dsbp_graph.BUILD_STATUS,
             "registers/decision-register.md", "registers/gone.md"),
            # Unreadable source form.
            ("row has 4 cells, the header 5", dsbp_graph.REGISTER, '| "yes" | 2026-11-25, thread |', "| x |"),
            ("'DSBP-DEC-4' is not a decision ID", dsbp_graph.REGISTER, "| DSBP-DEC-0004 |", "| DSBP-DEC-4 |"),
            ("row has neither a key nor a baseline ID", dsbp_graph.B3_CHANGES, ",CM-3,", ",,"),
            # Review round 1 (Gemini) cases.
            ("DSBP-DEC-00045 is not defined by any source", dsbp_graph.BUILD_STATUS, "0001 to 0004)", "0001 to 0004) and DSBP-DEC-00045"),
            ("does not run upwards", dsbp_graph.BUILD_STATUS, "DSBP-DEC-0001 to 0004", "DSBP-DEC-0004 to 0001"),
            ("DSBP-DEC-0002 amended by DSBP-DEC-0004, but DSBP-DEC-0004's row does not name DSBP-DEC-0002",
             dsbp_graph.REGISTER, "| Q4 (amends DSBP-DEC-0002) |", "| Q4 |"),
            ("DSBP-DEC-0004 amends DSBP-DEC-0002, but DSBP-DEC-0002's row does not name DSBP-DEC-0004",
             dsbp_graph.REGISTER, " Amended on 2026-11-25 by DSBP-DEC-0004.", " See DSBP-P-0004."),
            ("is a second row for an ID already used", dsbp_graph.REGISTER, "| DSBP-DEC-0004 | Q4", "| DSBP-DEC-0003 | Q4"),
            ("points to scripts/gone.sh, which is not in the repository", dsbp_graph.BUILD_STATUS,
             "registers/decision-register.md", "scripts/gone.sh"),
            ("points to registers/typo.md, which is not in the repository", dsbp_graph.GOAL,
             "# Goal", "# Goal\n\nSee `registers/typo.md`."),
            ("the decision cell 'see above' names no decision", dsbp_graph.B3_CHANGES, "move,DSBP-DEC-0002", "move,see above"),
            ("skill-gaps.csv:3: row has no id", dsbp_graph.SKILL_GAPS, "SG-02,b", ",b"),
            # Review (Gemini): the back-note forms the register uses, "Confirmed on ... by" and "Widens", are read too.
            ("DSBP-DEC-0003 widens DSBP-DEC-0002, but DSBP-DEC-0002's row does not name DSBP-DEC-0003",
             dsbp_graph.REGISTER, "Third, replacing 0001.", "Third, replacing 0001. Widens DSBP-DEC-0002."),
            ("DSBP-DEC-0004 confirmed by DSBP-DEC-0001, but DSBP-DEC-0001's row does not name DSBP-DEC-0004",
             dsbp_graph.REGISTER, "| Fourth. |", "| Fourth. Confirmed on 2026-11-26 by DSBP-DEC-0001. |"),
        ]
        for message, rel, old, new in cases:
            with self.subTest(message):
                self.tearDown()
                self.setUp()
                self.assertIn(old, SOURCES[rel])
                write(self.root, rel, SOURCES[rel].replace(old, new, 1))
                findings = self.findings()
                self.assertTrue(any(message in f for f in findings), findings)
                p = self.cli("check")
                self.assertEqual(p.returncode, 1)
                self.assertIn("finding(s)", p.stderr)

    def test_a_date_after_a_citation_is_not_a_decision(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nRecorded as DSBP-DEC-0004, 2026-11-28.\n")
        self.assertEqual(self.findings(), [])

    def test_a_moved_question_counts_as_neither_locked_nor_held(self):
        moved = QUESTIONS.replace("2 of the 3 questions are locked; 1 held.",
                                  "1 of the 3 questions are locked; 1 held; 1 moved.").replace(
            "3. Which measure does M feed?", "3. Which measure does M feed? *(Moved to the company layer.)*")
        write(self.root, dsbp_graph.QUESTIONS, moved)
        self.assertEqual(self.findings(), [])
        # The last number in a list of question numbers is not a count; the count after it is read.
        for line in ("Of the questions, 1 and 3 moved; 1 moved in all.", "Of the questions, 1, 2 and 3 moved; 1 moved.",
                     "Of the questions, 1, 3 moved; 1 moved.", "Of the questions, DSBP-DEC-0004 moved 3; 1 moved."):
            with self.subTest(line):
                write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\n" + line + "\n")
                self.assertEqual(self.findings(), [])
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nOf the questions, 1 and 3 moved; 2 moved in all.\n")
        self.assertTrue(any("says 2 questions are moved" in f for f in self.findings()), self.findings())

    def test_counts_are_read_only_where_they_speak_of_questions(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nOf the reviews, 2 are held.\n1 of the 3 questions is held.\n")
        self.assertEqual(self.findings(), [])

    def test_the_build_documents_forms_of_the_locked_count_are_read(self):
        # Review round 2 (Gemini): the register's and BUILD-STATUS's own wordings, each with a wrong count.
        for line in ("1 of the 3 questions in `foundations/competency-questions.md` are locked.",
                     "1 of the 3 questions in competency-questions.md are locked.",
                     "Q-CQ by 0044, which locks 1 of the 3 questions in `foundations/competency-questions.md`"):
            with self.subTest(line):
                write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\n" + line + "\n")
                self.assertTrue(any("says 1 of 3 questions are locked" in f for f in self.findings()), self.findings())

    def test_a_locked_count_off_a_questions_line_is_not_read(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nOf the gates, 4 of the 10 are locked.\n")
        self.assertEqual(self.findings(), [])

    def test_a_reversed_range_in_b3_is_reported_once_with_its_line(self):
        write(self.root, dsbp_graph.B3_CHANGES, B3.replace("move,DSBP-DEC-0002", "move,DSBP-DEC-0004 to 0002"))
        found = [f for f in self.findings() if "does not run upwards" in f]
        self.assertEqual(len(found), 1, found)
        self.assertTrue(found[0].startswith(f"{dsbp_graph.B3_CHANGES}:3: "), found)

    def test_an_emptied_source_still_has_its_counts_checked(self):
        # Bugbot on afdcdfd: a source that parses to no rows must not switch off the count it backs.
        for rel, text, message in ((dsbp_graph.B3_CHANGES, B3.split("\n")[0] + "\n", "says B3 has"),
                                   (dsbp_graph.QUESTIONS, "# Questions\n", "questions are locked")):
            with self.subTest(rel):
                self.tearDown()
                self.setUp()
                write(self.root, rel, text)
                # The questions file states its own count, so the claim that outlives it is made in BUILD-STATUS.
                write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\n2 of the 3 questions are locked.\n")
                self.assertTrue(any(message in f for f in self.findings()), self.findings())

    def test_a_path_into_the_ontology_folder_is_checked(self):
        # Bugbot on 8dc043e: the working core lives under ontology/.
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `ontology/core/gone.ttl`.\n")
        self.assertTrue(any("points to ontology/core/gone.ttl" in f for f in self.findings()), self.findings())

    def test_a_range_names_each_decision_in_it(self):
        self.assertTrue(dsbp_graph.names("see DSBP-DEC-0001 to 0005", "DSBP-DEC-0003"))
        self.assertFalse(dsbp_graph.names("see DSBP-P-0003", "DSBP-DEC-0003"))
        self.assertTrue(dsbp_graph.names("replacing 0003.", "DSBP-DEC-0003"))

    def test_two_decisions_in_one_b3_cell_are_both_cited(self):
        write(self.root, dsbp_graph.B3_CHANGES, B3.replace("move,DSBP-DEC-0002", "move,DSBP-DEC-0002 and 0003"))
        self.assertEqual(self.findings(), [])
        self.assertIn(("B3:CM-2", "CITES", "DSBP-DEC-0003"), dsbp_graph.build(self.root).edges)

    def test_a_path_into_the_skills_master_copy_is_not_checked(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `skills/data/ontology/SKILL.md`.\n")
        self.assertEqual(self.findings(), [])

    def test_without_git_the_root_is_the_folder_above_ds_business_process(self):
        start = os.path.join(self.root, "ds_business_process", "validation")
        os.makedirs(start, exist_ok=True)
        self.assertEqual(dsbp_graph.repo_root(start), self.root)

    def test_a_listed_outside_file_is_recorded_not_reported(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `research/peer-hierarchy-findings.md`.\n")
        self.assertEqual(self.findings(), [])
        graph = dsbp_graph.build(self.root)
        self.assertEqual(graph.nodes["research/peer-hierarchy-findings.md"]["label"], "OutsideFile")

    def renamed(self):
        # The fixture's IDs stand in for the real entry: DSBP-DEC-0004 renamed the file, DSBP-DEC-0003's row quotes it.
        patch = mock.patch.dict(dsbp_graph.RENAMED_FILES, {"migration/old.txt": ("migration/new.txt", "DSBP-DEC-0004",
                                                                                 "DSBP-DEC-0003")}, clear=True)
        patch.start()
        self.addCleanup(patch.stop)
        write(self.root, dsbp_graph.REGISTER, REGISTER.replace("Third, replacing 0001.",
                                                               'Third, replacing 0001. Review: "see `migration/old.txt`".'))

    def test_a_renamed_file_on_its_quoting_row_is_recorded_while_its_new_name_exists(self):
        self.renamed()
        write(self.root, "ds_business_process/migration/other.txt", "x\n")  # a copy with the migration map
        self.assertTrue(any("points to migration/old.txt" in f for f in self.findings()), self.findings())
        write(self.root, "ds_business_process/migration/new.txt", "x\n")
        self.assertEqual(self.findings(), [])
        graph = dsbp_graph.build(self.root)
        self.assertEqual(graph.nodes["migration/old.txt"]["label"], "RenamedPath")
        self.assertEqual(graph.nodes["ds_business_process/migration/new.txt"]["label"], "File")
        for edge in [("DSBP-DEC-0003", "CITES_RENAMED", "migration/old.txt"),
                     ("migration/old.txt", "RENAMED_TO", "ds_business_process/migration/new.txt"),
                     ("migration/old.txt", "RENAMED_BY", "DSBP-DEC-0004")]:
            self.assertIn(edge, graph.edges)

    def test_a_renamed_map_file_is_a_local_file_in_a_copy_without_the_map(self):
        self.renamed()
        dsbp_graph.RENAMED_FILES["migration/old.txt"] = ("migration/core-approved.txt", "DSBP-DEC-0004",
                                                         "DSBP-DEC-0003")
        write(self.root, "ds_business_process/migration/skills-source.json", "{}\n")  # the tracked receipt only
        self.assertEqual(self.findings(), [])
        graph = dsbp_graph.build(self.root)
        self.assertEqual(graph.nodes["migration/old.txt"]["label"], "RenamedPath")
        self.assertEqual(graph.nodes["ds_business_process/migration/core-approved.txt"]["label"], "LocalFile")
        dsbp_graph.RENAMED_FILES["migration/old.txt"] = ("migration/unknown.txt", "DSBP-DEC-0004", "DSBP-DEC-0003")
        self.assertTrue(any("points to migration/old.txt" in f for f in self.findings()), self.findings())

    def test_a_renamed_file_cited_anywhere_else_is_still_reported(self):
        self.renamed()
        write(self.root, "ds_business_process/migration/new.txt", "x\n")
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `migration/old.txt`.\n")
        self.assertEqual([f for f in self.findings() if "migration/old.txt" in f],
                         [f"{dsbp_graph.BUILD_STATUS}:{STATUS.count(chr(10)) + 2}: points to migration/old.txt, "
                          "which is not in the repository"])

    def test_a_renamed_file_whose_decision_is_unknown_is_reported(self):
        self.renamed()
        write(self.root, "ds_business_process/migration/new.txt", "x\n")
        dsbp_graph.RENAMED_FILES["migration/old.txt"] = ("migration/new.txt", "DSBP-DEC-0099", "DSBP-DEC-0003")
        self.assertTrue(any("DSBP-DEC-0099" in f for f in self.findings()), self.findings())

    def test_the_evidence_table_a_done_line_promises_stays_pending(self):
        write(self.root, dsbp_graph.GOAL, GOAL + "6. Each node has a row in `research/peer-hierarchy-evidence.csv`.\n")
        graph = dsbp_graph.build(self.root)
        self.assertEqual(graph.nodes["research/peer-hierarchy-evidence.csv"]["label"], "PendingPath")

    def test_an_unlisted_research_path_is_still_reported(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `research/gone.md`.\n")
        self.assertTrue(any("points to research/gone.md" in f for f in self.findings()), self.findings())

    def test_a_path_a_done_line_promises_is_pending(self):
        graph = dsbp_graph.build(self.root)
        self.assertEqual(graph.nodes["migration/files.csv"]["label"], "PendingPath")
        self.assertEqual(self.findings(), [])

    def test_a_map_path_is_a_local_file_in_a_copy_without_the_map(self):
        write(self.root, "ds_business_process/migration/skills-source.json", "{}\n")  # the tracked receipt only
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `migration/core-process-map.csv`.\n")
        self.assertEqual(self.findings(), [])
        graph = dsbp_graph.build(self.root)
        self.assertEqual(graph.nodes["migration/core-process-map.csv"]["label"], "LocalFile")
        self.assertIn((dsbp_graph.BUILD_STATUS, "CITES_LOCAL", "migration/core-process-map.csv"), graph.edges)

    def test_a_missing_map_path_is_reported_in_a_copy_with_the_map(self):
        write(self.root, "ds_business_process/migration/core-process-map.csv", "baseline_iri\n")
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `migration/gone.csv`.\n")
        self.assertTrue(any("points to migration/gone.csv" in f for f in self.findings()), self.findings())

    def test_an_unknown_map_path_or_the_receipt_is_reported_in_a_copy_without_the_map(self):
        write(self.root, "ds_business_process/migration/skills-source.json", "{}\n")  # the tracked receipt only
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `migration/core-process-maps.csv`, "
                                                           "`ds_business_process/migration/skills-souce.json` and "
                                                           "`migration/skills-source.json`.\n")
        os.remove(os.path.join(self.root, "ds_business_process/migration/skills-source.json"))
        findings = self.findings()
        for path in ("migration/core-process-maps.csv", "ds_business_process/migration/skills-souce.json",
                     "migration/skills-source.json"):
            self.assertTrue(any(f"points to {path}," in f for f in findings), (path, findings))

    def test_a_dot_file_or_a_folder_is_not_the_map(self):
        write(self.root, "ds_business_process/migration/.DS_Store", "x")
        write(self.root, "ds_business_process/migration/sub/notes.md", "DSBP-DEC-0099\n")
        self.assertFalse(dsbp_graph.has_migration_map(self.root))
        self.assertEqual(self.findings(), [])  # the folder of a copy without the map is not read

    def test_the_migration_map_is_read_where_it_exists(self):
        write(self.root, "ds_business_process/migration/notes.md", "DSBP-DEC-0099 and `registers/none.md`\n")
        findings = self.findings()
        self.assertTrue(any("DSBP-DEC-0099" in f for f in findings), findings)
        self.assertTrue(any("registers/none.md" in f for f in findings), findings)

    def test_check_names_the_reason_when_it_records_local_files(self):
        write(self.root, "ds_business_process/migration/skills-source.json", "{}\n")
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\nSee `migration/core-process-map.csv`.\n")
        p = self.cli("check")
        self.assertEqual((p.returncode, p.stdout.splitlines()), (0, [
            "dsbp_graph: the sources agree",
            f"dsbp_graph: 1 cited map file(s) not checked: this copy {dsbp_graph.migration_map.REASON}"]))

    def test_the_validation_folder_is_not_read(self):
        write(self.root, "ds_business_process/validation/notes.md", "DSBP-DEC-0099 and `registers/none.md`\n")
        self.assertEqual(self.findings(), [])

    def test_text_inside_fenced_code_is_not_read(self):
        write(self.root, dsbp_graph.BUILD_STATUS, STATUS + "\n```\nDSBP-DEC-0099 (9 rows)\n```\n")
        self.assertEqual(self.findings(), [])


@unittest.skipUnless(shutil.which("relate"), "relate is not installed")
class Queries(Fixture):
    def test_reserved_words_as_labels_and_link_types_load(self):
        g = dsbp_graph.Graph(self.root)
        for label, ident in (("Order", "O-1"), ("Match", "M-1"), ("NULL", "N-1"), ("WHERE", "W-1")):
            g.node(label, ident, "a.md", tags=["x"])
        g.link("O-1", "IN", "M-1", "a.md")
        g.link("N-1", "true", "W-1", "a.md")
        rows = dsbp_graph.run_relate(g, "MATCH (a)-[r]->(b) RETURN a.id AS a, type(r) AS t ORDER BY a", {})
        self.assertEqual([json.loads(r) for r in rows], [{"a": "N-1", "t": "true"}, {"a": "O-1", "t": "IN"}])

    def test_impact_reaches_linked_nodes(self):
        p = self.cli("impact", "DSBP-DEC-0002")
        self.assertEqual(p.returncode, 0, p.stderr)
        rows = {r["id"]: r["hops"] for r in map(json.loads, p.stdout.splitlines())}
        self.assertEqual(rows["DSBP-DEC-0004"], 1)
        self.assertEqual(rows["B3:CM-2"], 1)
        self.assertEqual(rows[dsbp_graph.BUILD_STATUS], 1)

    def test_query_is_read_only(self):
        p = self.cli("query", "MATCH (c:Change) RETURN count(c) AS n")
        self.assertEqual(json.loads(p.stdout.splitlines()[0]), {"n": 4})
        self.assertNotEqual(self.cli("query", "MATCH (c:Change) DETACH DELETE c").returncode, 0)
        p = self.cli("query", "--version")
        self.assertNotEqual(p.returncode, 0)
        # relate read it as a statement and rejected its syntax; read as a flag it would print its version.
        self.assertIn("syntax error", p.stderr)
        self.assertNotIn("Relate v", p.stderr + p.stdout)

    def test_export_loads_and_keeps_sources(self):
        rows = dsbp_graph.run_relate(dsbp_graph.build(self.root),
                                     "MATCH (:Change {id: 'B3:CM-2'})-[r:CITES]->(d) RETURN d.id AS d, r.sources AS s", {})
        self.assertEqual([json.loads(r) for r in rows],
                         [{"d": "DSBP-DEC-0002", "s": [f"{dsbp_graph.B3_CHANGES}:3"]}])


if __name__ == "__main__":
    unittest.main()
