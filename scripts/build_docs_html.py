#!/usr/bin/env python3
"""Build the HTML pages of the ontology's reading documents from their Markdown.

Run from the repository root:
  python3 scripts/build_docs_html.py            write every page
  python3 scripts/build_docs_html.py --check    exit 1 when a committed page differs from a fresh build

Markdown is the source for generated pages. Each page normally sits beside its source with the same
base name. The reference pages under ds_business_process/ choose their own guide links and skip the
historical decision navigation. The historical decision index combines its DEC-NNNN records into
decisions.html with an anchor for each record. scripts/test_docs_html.py checks the generated pages.

A relative link to a generated Markdown document points to its HTML page. On historical pages with a
decision index, relative links to records and DEC-NNNN references point to the corresponding anchor.
Other relative links keep their file targets. Standard library only. The renderer
covers the Markdown these files use: ATX headings, paragraphs, thematic breaks (dropped), HTML comments
(dropped), fenced code (also inside list items), tables, nested ordered and unordered lists, block quotes,
`code`, **bold**, *italic*, ~~strikethrough~~, [links](...), bare https URLs, and an escaped pipe in a table
cell. Markdown it does not cover stops the build with its file and line, so a source edit cannot lose
structure silently: an image, inline HTML (also across lines), a comment inside a line, a + or 1) list item,
a reference-style link, a link with a title, a backslash escape, a code span opened with two backticks, a
nested block quote, a tilde fence, a fence never closed, an indented code block and a Setext heading
(unsupported()). The renderer started as
the skills folder' scripts/build_playbook_html.py; the look is the stores runbook's (framed-sheet).
"""
import functools
import glob
import html
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def relpath(path, start):
    """The path from start, written with /. A page's links and names must be the same on Windows, where
    os.path.relpath gives \\."""
    return os.path.relpath(path, start).replace(os.sep, "/")


TEMPLATE = os.path.join(ROOT, "scripts", "docs_template.html")
# Every generated page carries this mark. marked_pages() uses it to find orphaned HTML.
GENERATOR = "scripts/build_docs_html.py"
MARK = f'<meta name="generator" content="{GENERATOR}">'

# A page whose source is not in the tree is not built (pages()). The decisions page is built only when the tree
# holds decision records under DECISIONS_DIR; without it, nothing links to it (the decision of 2026-10-31).

GUIDE = "business_architecture/ontology/epm-ontology-guide.html"
REFERENCE_GUIDE = "ds_business_process/ontology/MODULES.md"
ONT = "business_architecture/ontology"
DECISIONS_DIR = "business_architecture/domain/decisions"
DECISIONS_PAGE = f"{DECISIONS_DIR}/decisions.html"
DEC_FILE = re.compile(r"DEC-(\d{4})-[\w-]+\.md$")
DEC_ID = re.compile(r"(?<![\w/#-])DEC-(\d{4})(?![\w-])")

# The folders the twelve released packages are built from, each documented by its README; technical-graph joined
# them with its 1.0.0 on 2026-11-02 (the decision of 2026-11-02). The logical-model module's README is listed
# with the module's own sources (the decision of 2026-11-02). core is built
# from the process map and release/; its changelog is its own document.
MODULE_READMES = ["kpi", "lane", "market-data", "organization", "party", "system", "value-stream",
                  "data-product", "consumer", "authority", "placement", "population", "provenance", "validation",
                  "regression", "apqc", "technical-graph", "logical-model"]


def single(src, lead, scope="EPM ontology"):
    """A page for one Markdown source; its title is the source's own H1, word for word."""
    # A source that is not in this tree makes no page: pages() drops it.
    title = source_title(src) if os.path.exists(os.path.join(ROOT, src)) else None
    return {"out": src[:-3] + ".html", "title": title, "scope": scope, "lead": lead, "sources": [src]}


def source_title(rel):
    """The Markdown text of a source's H1 (outside fenced code); a source without one cannot be a page."""
    titles = [ln[2:].strip() for ln in outside_fences(read_lines(rel)) if ln.startswith("# ")]
    if not titles:
        raise ValueError(f"{rel}: no H1 to title its page")
    return titles[0]


def read_lines(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read().split("\n")


def outside_fences(lines):
    """The lines that are not inside fenced code or an HTML comment block."""
    out, fenced, comment = [], False, False
    for line in lines:
        if not fenced and line.strip().startswith("<!--"):
            comment = "-->" not in line
            continue
        if comment:
            comment = "-->" not in line
            continue
        if re.match(r"^ *```", line):
            fenced = not fenced
            continue
        if not fenced:
            out.append(line)
    return out


def drop_title(lines):
    """The lines without the H1 that titles the page (the first "# " line outside fenced code); a "# "
    line inside a fence, such as a shell comment, stays."""
    fenced = False
    for i, line in enumerate(lines):
        if re.match(r"^ *```", line):
            fenced = not fenced
        elif not fenced and line.startswith("# "):
            return lines[:i] + lines[i + 1:]
    return lines


def record_meta(rel, lines):
    """A decision record's displayed H1, Status and Date, read outside fenced code and comments. A record
    must have exactly one of each, so an example in a fence can never stand in for the record."""
    shown = outside_fences(lines)
    h1 = [ln[2:].strip() for ln in shown if ln.startswith("# ")]
    rows = {name: [m.group(1).strip() for ln in shown for m in [re.match(rf"^\|\s*{name}\s*\|(.*)\|\s*$", ln)] if m]
            for name in ("Status", "Date")}
    problems = [f"{rel}: {len(v)} {k} rows, not one" for k, v in (("H1", h1), *rows.items()) if len(v) != 1]
    if problems:
        raise ValueError("; ".join(problems))
    return h1[0], rows["Status"][0], rows["Date"][0]


def all_pages():
    """Every page: its output, its title, one sentence on what it is, and its sources."""
    out = [
        single(f"{ONT}/README.md",
               "Where the ontology build stands, what each part of this folder holds, and where to start."),
        single(f"{ONT}/MODULES.md",
               "Each module of the ontology: what it holds, how it links to the others, and an example quoted "
               "from its release."),
        single(f"{ONT}/competency-questions.md",
               "The questions the ontology must answer, which decide what it holds."),
        single(f"{ONT}/OPEN-ITEMS.md",
               "What stays open on the ontology, who answers each item, and the record that holds it."),
        single(f"{ONT}/business-closeout.md",
               "The points about the ontology that only the business can settle, and the record each answer goes to."),
        single(f"{ONT}/release/CHANGELOG.md",
               "What each release of the core module changed, and why."),
        single(f"{ONT}/projection/README.md",
               "How the released packages are projected into a Neo4j property graph and checked."),
        single(f"{ONT}/projection/skill-run/README.md",
               "How the ontology-to-lpg skill's driver runs on these releases, with every store and check."),
        single(f"{ONT}/projection/ontology-stores-runbook.md",
               "The first run on the client sandbox, step by step: the setup, the first report, the cut, the loads "
               "of the three stores and the sync check.", scope="KPI Store"),
        single("business_architecture/domain/business-glossary.md",
               "The business terms the ontology and its documents use, each defined once."),
    ]
    # A dual-tree checkout can also rebuild historical reference-module pages.
    historical_reference = sorted(glob.glob(os.path.join(ROOT, ONT, "ref-*", "README.md")))
    module_sources = [f"{ONT}/{module}/README.md" for module in MODULE_READMES]
    module_sources.extend(relpath(path, ROOT) for path in historical_reference)
    for src in module_sources:
        m = os.path.basename(os.path.dirname(src))
        out.append(single(src, f"The {m} folder of the ontology build: what it holds, "
                          "how it is built and checked, and its releases.", scope="Module"))
    for source, lead in {
        "README.md": "Use, build and validate the downstream ontology release.",
        "CHANGELOG.md": "What each release of the downstream ontology contains.",
        "CODE-WALKTHROUGH.md": "A walk through the release folder: what each folder holds and does, and who edits it.",
        "ONTOLOGY-GUIDE.md": "Follow the process, measurement and evidence graphs from definition through deployment.",
        "best-practices/README.md": "Find the working guides for modeling and validating the ontology.",
    }.items():
        spec = single(f"ds_business_process/{source}", lead, scope="DS_Business_Process ontology")
        spec.update(guide=REFERENCE_GUIDE, legacy_decision_nav=False)
        out.append(spec)
    module_guide = single("ds_business_process/ontology/MODULES.md",
                          "Select the package set and follow the connections between its modules.",
                          scope="DS_Business_Process ontology")
    module_guide.update(guide="ds_business_process/README.md", legacy_decision_nav=False)
    out.append(module_guide)
    vocabulary_guide = single("ds_business_process/best-practices/controlled-vocabulary.md",
                              "Collect terms, approve meanings and map local keys using source evidence.",
                              scope="DS_Business_Process modeling")
    vocabulary_guide.update(guide="ds_business_process/best-practices/README.md", legacy_decision_nav=False)
    out.append(vocabulary_guide)
    for source, lead in {
        "HANDOUT.md": "Use the viewers, check a preview, and rehearse a store load.",
        "PREDECESSOR-TRACE.md": "Find where each part of the 1.2 release went in 1.0.",
        "KNOWN-OPEN-ITEMS.md": "Find the checks, rehearsals and decisions that stay open after release 1.0.0.",
        "HOW-TO-UPDATE.md": "Route ontology changes and validate them against the selected packages.",
        "BUSINESS-GLOSSARY.md": "Find the current meaning of terms used in ontology guides and requests.",
        "DATA-DOMAIN-REGISTER.md": "Find the data responsibilities and boundaries for commercial records.",
        "MARKET-DATA-AND-COMMERCIAL-RISK.md": "Trace market inputs and commercial risk responsibilities to the current reference.",
        "VIEWERS.md": "Open the two offline viewers, check the release data they carry and rebuild them.",
    }.items():
        spec = single(f"ds_business_process/{source}", lead, scope="DS_Business_Process operations")
        spec.update(guide=REFERENCE_GUIDE, legacy_decision_nav=False)
        out.append(spec)
    for document, lead in {
        "authority": "Review evidence and locate an adopted definition source or official wording.",
        "placement": "Read context and ownership in the process placement links.",
    }.items():
        spec = single(f"ds_business_process/ontology/integration/{document}.md", lead,
                      scope="DS_Business_Process Integration")
        spec.update(guide="ds_business_process/ontology/MODULES.md", legacy_decision_nav=False)
        out.append(spec)
    process_run = single("ds_business_process/profiles/process-run/README.md",
                         "Validate selected deployment runs against an eligible Core process.",
                         scope="DS_Business_Process deployment")
    process_run.update(guide="ds_business_process/ontology/MODULES.md", legacy_decision_nav=False)
    out.append(process_run)
    for source, lead in {
        "foundations/competency-questions.md": "Read the acceptance questions and the scope of the deployment regressions.",
        "regression/README.md": "Run the saved competency questions against an assembled package.",
        "validation/SHACL.md": "Check the release and its combined package shapes.",
        "projection/README.md": "Check the selected packages against the Neo4j projection design rules.",
        "projection/ontology-stores-runbook.md": "Prepare and rehearse the indexed release on disposable stores.",
    }.items():
        scope = "DS_Business_Process projection" if source.startswith("projection/") else "DS_Business_Process validation"
        spec = single(f"ds_business_process/{source}", lead, scope=scope)
        spec.update(guide="ds_business_process/README.md", legacy_decision_nav=False)
        out.append(spec)
    for source, lead in {
        "registers/README.md": "Find the decision, source, coverage and check registers and what writes each one.",
        "research/README.md": "Find the evidence notes, their status and what each supports.",
    }.items():
        scope = "DS_Business_Process records"
        spec = single(f"ds_business_process/{source}", lead, scope=scope)
        spec.update(guide="ds_business_process/README.md", legacy_decision_nav=False)
        out.append(spec)
    downstream_module_leads = {
        "core": "How the process tree is organized and where each process is defined.",
        "data-product": "How the reference profile describes declared inputs and process links.",
        "integration": "How cross-module rules, authority and placement links fit together.",
        "kpi": "How to read measure definitions, calculations and population boundaries.",
        "lane": "How the reference classifies commercial processes by office function.",
        "logical-model": "How to record logical entities and declared keys and replay the model questions.",
        "market-data": "How to identify benchmarks and verify the issue available at a cutoff.",
        "organization": "How role types and responsibility assignments relate to Core processes.",
        "party": "How to read parties, roles and accounts and run the synthetic examples.",
        "system": "How system capabilities support Core processes.",
        "technical-graph": "How to record asset evidence and compare a deployment with its design.",
        "transport-mode": "How the reference classifies the modes that move product.",
        "value-stream": "How to read and regenerate the Commercial Hydrocarbon Lifecycle and Order to Cash exports.",
    }
    for manifest in sorted(glob.glob(os.path.join(ROOT, "ds_business_process/ontology/*/manifest.json"))):
        module = os.path.basename(os.path.dirname(manifest))
        downstream_module_leads.setdefault(module, "Read the module scope, dependencies and competency questions.")
    for module, lead in downstream_module_leads.items():
        spec = single(f"ds_business_process/ontology/{module}/README.md", lead, scope="DS_Business_Process module")
        spec.update(guide="ds_business_process/README.md", legacy_decision_nav=False)
        out.append(spec)
    for path in sorted(glob.glob(os.path.join(ROOT, "business_architecture/business_process/proposals/*.md"))):
        rel = relpath(path, ROOT)
        out.append(single(rel, "A proposed change to the process map. A proposal is not applied until it is accepted.",
                          scope="Process-map proposal"))
    records = sorted(glob.glob(os.path.join(ROOT, DECISIONS_DIR, "DEC-*.md")))
    if not (records and os.path.exists(os.path.join(ROOT, DECISIONS_DIR, "README.md"))):
        return out  # no decision records in the tree: no decisions page
    numbers = [record_id(p) for p in records]
    twice = sorted({n for n in numbers if numbers.count(n) > 1})
    if twice:
        raise ValueError(f"two records share a number: {', '.join(twice)}")
    out.append({"out": DECISIONS_PAGE, "title": source_title(f"{DECISIONS_DIR}/README.md"), "scope": "the decision records",
                "lead": "Every decision behind the ontology and its build: context, decision, alternatives, the "
                        "decision owner's recorded words, evidence, status and date.",
                "sources": [relpath(p, ROOT) for p in records], "intro": f"{DECISIONS_DIR}/README.md",
                "decisions": True})
    return out


LIST_ITEM = re.compile(r"^( *)([-*]|\d+\.) (.*)$")
# After its language an opening fence may carry a tag for scripts/doc_snippets.py (```bash run=scratch). The tag
# tells the test what to do with the block; the page shows the block as before, without the tag.
FENCE = re.compile(r"^( *)```(\S*)(?:[ \t]+\S.*)?\s*$")
HEADING = re.compile(r"^(#{1,6}) (.+?)\s*#*\s*$")


UNSUPPORTED = [
    (re.compile(r"!\[[^\]]*\]\("), "an image (embed pictures in the page instead)"),
    # The start of any HTML tag, closing tag, declaration or autolink, also one that runs onto the next line
    # (the skills builder's pattern); a comment is left to the next rule.
    (re.compile(r"<(?:[A-Za-z][A-Za-z0-9-]*(?=[\s/>]|$)|/[A-Za-z]|!(?!--)|[A-Za-z][A-Za-z0-9+.-]*:)"),
     "inline HTML or an autolink (the page would show it as text)"),
    (re.compile(r"\S\s*<!--|<!--.*-->\s*\S"), "an HTML comment inside a line (only a comment on its own lines is dropped)"),
    (re.compile(r"^ *\+ "), "a list item marked with +"),
    (re.compile(r"^ *\d+\) "), "a list item numbered with a parenthesis"),
    (re.compile(r"^\s*\[[^\]]+\]:"), "a reference-style link definition"),
    (re.compile(r"\]\([^)\s]+\s+[\"'(]"), "a link with a title"),
    (re.compile(r"\\[\\`*_{}\[\]()#+.!>~-]"), "a backslash escape"),
    (re.compile(r"^\s*>\s*>"), "a nested block quote"),
    (re.compile(r"^\s*~~~"), "a tilde code fence (use backticks)"),
    (re.compile(r"^\s*=+\s*$"), "a Setext heading underline (use # headings)"),
]


def unsupported(rel, lines):
    """Each line of a source that holds Markdown the renderer does not cover, as "path:line: what", so a
    source edit cannot lose structure without the build saying so. Fenced code, comment blocks and code spans
    are skipped; an escaped pipe in a table row is covered."""
    problems, fenced, opened, comment, prev, in_list = [], False, 0, False, "", False
    for n, line in enumerate(lines, 1):
        if not fenced and not comment and line.strip().startswith("<!--"):
            comment = "-->" not in line
            if comment or line.strip().endswith("-->"):
                prev = ""
                continue
        if comment:
            comment = "-->" not in line
            continue
        if FENCE.match(line):
            fenced, opened, prev = not fenced, n, ""
            continue
        if fenced:
            continue
        if re.search(r"`{2,}", line):
            problems.append(f"{rel}:{n}: a code span opened with more than one backtick")
        text = re.sub(r"`[^`]*`", "", line)
        if text.lstrip().startswith("|"):
            text = text.replace("\\|", "")
        for pattern, what in UNSUPPORTED:
            if pattern.search(text):
                problems.append(f"{rel}:{n}: {what}")
        if LIST_ITEM.match(line):
            in_list = True
        elif line.strip() and not line.startswith(" "):
            in_list = False
        if not in_list and not prev.strip() and re.match(r"^ {4,}\S", line):
            problems.append(f"{rel}:{n}: an indented code block (use a fence)")
        if re.fullmatch(r" {0,3}-+\s*", line) and prev.strip() \
                and not prev.lstrip().startswith(("|", "#")) and not LIST_ITEM.match(prev):
            problems.append(f"{rel}:{n}: a Setext heading (use # headings)")
        prev = line
    if fenced:
        problems.append(f"{rel}:{opened}: a code fence that is never closed")
    return problems


def slug(text):
    """A heading's anchor: lower case, words joined by hyphens, punctuation dropped."""
    text = re.sub(r"<[^>]+>", "", text)
    text = html.unescape(text).lower()
    text = re.sub(r"[`*_~]", "", text)
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-")
    return text or "section"


# Ported from the github-slugger package, the slugger built to match GitHub's heading anchors (repository
# Flet/github-slugger, commit 3461c4350868329c8530904d170358bca1d31448). Its regex.js is copied as
# GITHUB_SLUG_REMOVE, and slug() in its index.js is github_slug's last three steps. That regex runs, as in JavaScript, on UTF-16 code units: a
# character outside the Basic Multilingual Plane is matched as its surrogate pair.
GITHUB_SLUG_REMOVE = re.compile(
    r"[\0-\x1F!-,\.\/:-@\[-\^`\{-\xA9\xAB-\xB4\xB6-\xB9\xBB-\xBF\xD7\xF7\u02C2-\u02C5\u02D2-\u02DF\u02E5-\u02E"
    r"B\u02ED\u02EF-\u02FF\u0375\u0378\u0379\u037E\u0380-\u0385\u0387\u038B\u038D\u03A2\u03F6\u0482\u0530\u055"
    r"7\u0558\u055A-\u055F\u0589-\u0590\u05BE\u05C0\u05C3\u05C6\u05C8-\u05CF\u05EB-\u05EE\u05F3-\u060F\u061B-\u"
    r"061F\u066A-\u066D\u06D4\u06DD\u06DE\u06E9\u06FD\u06FE\u0700-\u070F\u074B\u074C\u07B2-\u07BF\u07F6-\u07F9"
    r"\u07FB\u07FC\u07FE\u07FF\u082E-\u083F\u085C-\u085F\u086B-\u089F\u08B5\u08C8-\u08D2\u08E2\u0964\u0965\u09"
    r"70\u0984\u098D\u098E\u0991\u0992\u09A9\u09B1\u09B3-\u09B5\u09BA\u09BB\u09C5\u09C6\u09C9\u09CA\u09CF-\u09"
    r"D6\u09D8-\u09DB\u09DE\u09E4\u09E5\u09F2-\u09FB\u09FD\u09FF\u0A00\u0A04\u0A0B-\u0A0E\u0A11\u0A12\u0A29\u0"
    r"A31\u0A34\u0A37\u0A3A\u0A3B\u0A3D\u0A43-\u0A46\u0A49\u0A4A\u0A4E-\u0A50\u0A52-\u0A58\u0A5D\u0A5F-\u0A65\u"
    r"0A76-\u0A80\u0A84\u0A8E\u0A92\u0AA9\u0AB1\u0AB4\u0ABA\u0ABB\u0AC6\u0ACA\u0ACE\u0ACF\u0AD1-\u0ADF\u0AE4\u"
    r"0AE5\u0AF0-\u0AF8\u0B00\u0B04\u0B0D\u0B0E\u0B11\u0B12\u0B29\u0B31\u0B34\u0B3A\u0B3B\u0B45\u0B46\u0B49\u0"
    r"B4A\u0B4E-\u0B54\u0B58-\u0B5B\u0B5E\u0B64\u0B65\u0B70\u0B72-\u0B81\u0B84\u0B8B-\u0B8D\u0B91\u0B96-\u0B98"
    r"\u0B9B\u0B9D\u0BA0-\u0BA2\u0BA5-\u0BA7\u0BAB-\u0BAD\u0BBA-\u0BBD\u0BC3-\u0BC5\u0BC9\u0BCE\u0BCF\u0BD1-\u"
    r"0BD6\u0BD8-\u0BE5\u0BF0-\u0BFF\u0C0D\u0C11\u0C29\u0C3A-\u0C3C\u0C45\u0C49\u0C4E-\u0C54\u0C57\u0C5B-\u0C5"
    r"F\u0C64\u0C65\u0C70-\u0C7F\u0C84\u0C8D\u0C91\u0CA9\u0CB4\u0CBA\u0CBB\u0CC5\u0CC9\u0CCE-\u0CD4\u0CD7-\u0C"
    r"DD\u0CDF\u0CE4\u0CE5\u0CF0\u0CF3-\u0CFF\u0D0D\u0D11\u0D45\u0D49\u0D4F-\u0D53\u0D58-\u0D5E\u0D64\u0D65\u0"
    r"D70-\u0D79\u0D80\u0D84\u0D97-\u0D99\u0DB2\u0DBC\u0DBE\u0DBF\u0DC7-\u0DC9\u0DCB-\u0DCE\u0DD5\u0DD7\u0DE0-"
    r"\u0DE5\u0DF0\u0DF1\u0DF4-\u0E00\u0E3B-\u0E3F\u0E4F\u0E5A-\u0E80\u0E83\u0E85\u0E8B\u0EA4\u0EA6\u0EBE\u0EB"
    r"F\u0EC5\u0EC7\u0ECE\u0ECF\u0EDA\u0EDB\u0EE0-\u0EFF\u0F01-\u0F17\u0F1A-\u0F1F\u0F2A-\u0F34\u0F36\u0F38\u0"
    r"F3A-\u0F3D\u0F48\u0F6D-\u0F70\u0F85\u0F98\u0FBD-\u0FC5\u0FC7-\u0FFF\u104A-\u104F\u109E\u109F\u10C6\u10C8"
    r"-\u10CC\u10CE\u10CF\u10FB\u1249\u124E\u124F\u1257\u1259\u125E\u125F\u1289\u128E\u128F\u12B1\u12B6\u12B7\u"
    r"12BF\u12C1\u12C6\u12C7\u12D7\u1311\u1316\u1317\u135B\u135C\u1360-\u137F\u1390-\u139F\u13F6\u13F7\u13FE-\u"
    r"1400\u166D\u166E\u1680\u169B-\u169F\u16EB-\u16ED\u16F9-\u16FF\u170D\u1715-\u171F\u1735-\u173F\u1754-\u17"
    r"5F\u176D\u1771\u1774-\u177F\u17D4-\u17D6\u17D8-\u17DB\u17DE\u17DF\u17EA-\u180A\u180E\u180F\u181A-\u181F\u"
    r"1879-\u187F\u18AB-\u18AF\u18F6-\u18FF\u191F\u192C-\u192F\u193C-\u1945\u196E\u196F\u1975-\u197F\u19AC-\u1"
    r"9AF\u19CA-\u19CF\u19DA-\u19FF\u1A1C-\u1A1F\u1A5F\u1A7D\u1A7E\u1A8A-\u1A8F\u1A9A-\u1AA6\u1AA8-\u1AAF\u1AC"
    r"1-\u1AFF\u1B4C-\u1B4F\u1B5A-\u1B6A\u1B74-\u1B7F\u1BF4-\u1BFF\u1C38-\u1C3F\u1C4A-\u1C4C\u1C7E\u1C7F\u1C89"
    r"-\u1C8F\u1CBB\u1CBC\u1CC0-\u1CCF\u1CD3\u1CFB-\u1CFF\u1DFA\u1F16\u1F17\u1F1E\u1F1F\u1F46\u1F47\u1F4E\u1F4"
    r"F\u1F58\u1F5A\u1F5C\u1F5E\u1F7E\u1F7F\u1FB5\u1FBD\u1FBF-\u1FC1\u1FC5\u1FCD-\u1FCF\u1FD4\u1FD5\u1FDC-\u1F"
    r"DF\u1FED-\u1FF1\u1FF5\u1FFD-\u203E\u2041-\u2053\u2055-\u2070\u2072-\u207E\u2080-\u208F\u209D-\u20CF\u20F"
    r"1-\u2101\u2103-\u2106\u2108\u2109\u2114\u2116-\u2118\u211E-\u2123\u2125\u2127\u2129\u212E\u213A\u213B\u2"
    r"140-\u2144\u214A-\u214D\u214F-\u215F\u2189-\u24B5\u24EA-\u2BFF\u2C2F\u2C5F\u2CE5-\u2CEA\u2CF4-\u2CFF\u2D"
    r"26\u2D28-\u2D2C\u2D2E\u2D2F\u2D68-\u2D6E\u2D70-\u2D7E\u2D97-\u2D9F\u2DA7\u2DAF\u2DB7\u2DBF\u2DC7\u2DCF\u"
    r"2DD7\u2DDF\u2E00-\u2E2E\u2E30-\u3004\u3008-\u3020\u3030\u3036\u3037\u303D-\u3040\u3097\u3098\u309B\u309C"
    r"\u30A0\u30FB\u3100-\u3104\u3130\u318F-\u319F\u31C0-\u31EF\u3200-\u33FF\u4DC0-\u4DFF\u9FFD-\u9FFF\uA48D-\u"
    r"A4CF\uA4FE\uA4FF\uA60D-\uA60F\uA62C-\uA63F\uA673\uA67E\uA6F2-\uA716\uA720\uA721\uA789\uA78A\uA7C0\uA7C1\u"
    r"A7CB-\uA7F4\uA828-\uA82B\uA82D-\uA83F\uA874-\uA87F\uA8C6-\uA8CF\uA8DA-\uA8DF\uA8F8-\uA8FA\uA8FC\uA92E\uA"
    r"92F\uA954-\uA95F\uA97D-\uA97F\uA9C1-\uA9CE\uA9DA-\uA9DF\uA9FF\uAA37-\uAA3F\uAA4E\uAA4F\uAA5A-\uAA5F\uAA7"
    r"7-\uAA79\uAAC3-\uAADA\uAADE\uAADF\uAAF0\uAAF1\uAAF7-\uAB00\uAB07\uAB08\uAB0F\uAB10\uAB17-\uAB1F\uAB27\uA"
    r"B2F\uAB5B\uAB6A-\uAB6F\uABEB\uABEE\uABEF\uABFA-\uABFF\uD7A4-\uD7AF\uD7C7-\uD7CA\uD7FC-\uD7FF\uE000-\uF8F"
    r"F\uFA6E\uFA6F\uFADA-\uFAFF\uFB07-\uFB12\uFB18-\uFB1C\uFB29\uFB37\uFB3D\uFB3F\uFB42\uFB45\uFBB2-\uFBD2\uF"
    r"D3E-\uFD4F\uFD90\uFD91\uFDC8-\uFDEF\uFDFC-\uFDFF\uFE10-\uFE1F\uFE30-\uFE32\uFE35-\uFE4C\uFE50-\uFE6F\uFE"
    r"75\uFEFD-\uFF0F\uFF1A-\uFF20\uFF3B-\uFF3E\uFF40\uFF5B-\uFF65\uFFBF-\uFFC1\uFFC8\uFFC9\uFFD0\uFFD1\uFFD8\u"
    r"FFD9\uFFDD-\uFFFF]|\uD800[\uDC0C\uDC27\uDC3B\uDC3E\uDC4E\uDC4F\uDC5E-\uDC7F\uDCFB-\uDD3F\uDD75-\uDDFC\uD"
    r"DFE-\uDE7F\uDE9D-\uDE9F\uDED1-\uDEDF\uDEE1-\uDEFF\uDF20-\uDF2C\uDF4B-\uDF4F\uDF7B-\uDF7F\uDF9E\uDF9F\uDF"
    r"C4-\uDFC7\uDFD0\uDFD6-\uDFFF]|\uD801[\uDC9E\uDC9F\uDCAA-\uDCAF\uDCD4-\uDCD7\uDCFC-\uDCFF\uDD28-\uDD2F\uD"
    r"D64-\uDDFF\uDF37-\uDF3F\uDF56-\uDF5F\uDF68-\uDFFF]|\uD802[\uDC06\uDC07\uDC09\uDC36\uDC39-\uDC3B\uDC3D\uD"
    r"C3E\uDC56-\uDC5F\uDC77-\uDC7F\uDC9F-\uDCDF\uDCF3\uDCF6-\uDCFF\uDD16-\uDD1F\uDD3A-\uDD7F\uDDB8-\uDDBD\uDD"
    r"C0-\uDDFF\uDE04\uDE07-\uDE0B\uDE14\uDE18\uDE36\uDE37\uDE3B-\uDE3E\uDE40-\uDE5F\uDE7D-\uDE7F\uDE9D-\uDEBF"
    r"\uDEC8\uDEE7-\uDEFF\uDF36-\uDF3F\uDF56-\uDF5F\uDF73-\uDF7F\uDF92-\uDFFF]|\uD803[\uDC49-\uDC7F\uDCB3-\uDC"
    r"BF\uDCF3-\uDCFF\uDD28-\uDD2F\uDD3A-\uDE7F\uDEAA\uDEAD-\uDEAF\uDEB2-\uDEFF\uDF1D-\uDF26\uDF28-\uDF2F\uDF5"
    r"1-\uDFAF\uDFC5-\uDFDF\uDFF7-\uDFFF]|\uD804[\uDC47-\uDC65\uDC70-\uDC7E\uDCBB-\uDCCF\uDCE9-\uDCEF\uDCFA-\u"
    r"DCFF\uDD35\uDD40-\uDD43\uDD48-\uDD4F\uDD74\uDD75\uDD77-\uDD7F\uDDC5-\uDDC8\uDDCD\uDDDB\uDDDD-\uDDFF\uDE1"
    r"2\uDE38-\uDE3D\uDE3F-\uDE7F\uDE87\uDE89\uDE8E\uDE9E\uDEA9-\uDEAF\uDEEB-\uDEEF\uDEFA-\uDEFF\uDF04\uDF0D\u"
    r"DF0E\uDF11\uDF12\uDF29\uDF31\uDF34\uDF3A\uDF45\uDF46\uDF49\uDF4A\uDF4E\uDF4F\uDF51-\uDF56\uDF58-\uDF5C\u"
    r"DF64\uDF65\uDF6D-\uDF6F\uDF75-\uDFFF]|\uD805[\uDC4B-\uDC4F\uDC5A-\uDC5D\uDC62-\uDC7F\uDCC6\uDCC8-\uDCCF\u"
    r"DCDA-\uDD7F\uDDB6\uDDB7\uDDC1-\uDDD7\uDDDE-\uDDFF\uDE41-\uDE43\uDE45-\uDE4F\uDE5A-\uDE7F\uDEB9-\uDEBF\uD"
    r"ECA-\uDEFF\uDF1B\uDF1C\uDF2C-\uDF2F\uDF3A-\uDFFF]|\uD806[\uDC3B-\uDC9F\uDCEA-\uDCFE\uDD07\uDD08\uDD0A\uD"
    r"D0B\uDD14\uDD17\uDD36\uDD39\uDD3A\uDD44-\uDD4F\uDD5A-\uDD9F\uDDA8\uDDA9\uDDD8\uDDD9\uDDE2\uDDE5-\uDDFF\u"
    r"DE3F-\uDE46\uDE48-\uDE4F\uDE9A-\uDE9C\uDE9E-\uDEBF\uDEF9-\uDFFF]|\uD807[\uDC09\uDC37\uDC41-\uDC4F\uDC5A-"
    r"\uDC71\uDC90\uDC91\uDCA8\uDCB7-\uDCFF\uDD07\uDD0A\uDD37-\uDD39\uDD3B\uDD3E\uDD48-\uDD4F\uDD5A-\uDD5F\uDD"
    r"66\uDD69\uDD8F\uDD92\uDD99-\uDD9F\uDDAA-\uDEDF\uDEF7-\uDFAF\uDFB1-\uDFFF]|\uD808[\uDF9A-\uDFFF]|\uD809[\u"
    r"DC6F-\uDC7F\uDD44-\uDFFF]|[\uD80A\uD80B\uD80E-\uD810\uD812-\uD819\uD824-\uD82B\uD82D\uD82E\uD830-\uD833\u"
    r"D837\uD839\uD83D\uD83F\uD87B-\uD87D\uD87F\uD885-\uDB3F\uDB41-\uDBFF][\uDC00-\uDFFF]|\uD80D[\uDC2F-\uDFFF"
    r"]|\uD811[\uDE47-\uDFFF]|\uD81A[\uDE39-\uDE3F\uDE5F\uDE6A-\uDECF\uDEEE\uDEEF\uDEF5-\uDEFF\uDF37-\uDF3F\uD"
    r"F44-\uDF4F\uDF5A-\uDF62\uDF78-\uDF7C\uDF90-\uDFFF]|\uD81B[\uDC00-\uDE3F\uDE80-\uDEFF\uDF4B-\uDF4E\uDF88-"
    r"\uDF8E\uDFA0-\uDFDF\uDFE2\uDFE5-\uDFEF\uDFF2-\uDFFF]|\uD821[\uDFF8-\uDFFF]|\uD823[\uDCD6-\uDCFF\uDD09-\u"
    r"DFFF]|\uD82C[\uDD1F-\uDD4F\uDD53-\uDD63\uDD68-\uDD6F\uDEFC-\uDFFF]|\uD82F[\uDC6B-\uDC6F\uDC7D-\uDC7F\uDC"
    r"89-\uDC8F\uDC9A-\uDC9C\uDC9F-\uDFFF]|\uD834[\uDC00-\uDD64\uDD6A-\uDD6C\uDD73-\uDD7A\uDD83\uDD84\uDD8C-\u"
    r"DDA9\uDDAE-\uDE41\uDE45-\uDFFF]|\uD835[\uDC55\uDC9D\uDCA0\uDCA1\uDCA3\uDCA4\uDCA7\uDCA8\uDCAD\uDCBA\uDCB"
    r"C\uDCC4\uDD06\uDD0B\uDD0C\uDD15\uDD1D\uDD3A\uDD3F\uDD45\uDD47-\uDD49\uDD51\uDEA6\uDEA7\uDEC1\uDEDB\uDEFB"
    r"\uDF15\uDF35\uDF4F\uDF6F\uDF89\uDFA9\uDFC3\uDFCC\uDFCD]|\uD836[\uDC00-\uDDFF\uDE37-\uDE3A\uDE6D-\uDE74\u"
    r"DE76-\uDE83\uDE85-\uDE9A\uDEA0\uDEB0-\uDFFF]|\uD838[\uDC07\uDC19\uDC1A\uDC22\uDC25\uDC2B-\uDCFF\uDD2D-\u"
    r"DD2F\uDD3E\uDD3F\uDD4A-\uDD4D\uDD4F-\uDEBF\uDEFA-\uDFFF]|\uD83A[\uDCC5-\uDCCF\uDCD7-\uDCFF\uDD4C-\uDD4F\u"
    r"DD5A-\uDFFF]|\uD83B[\uDC00-\uDDFF\uDE04\uDE20\uDE23\uDE25\uDE26\uDE28\uDE33\uDE38\uDE3A\uDE3C-\uDE41\uDE"
    r"43-\uDE46\uDE48\uDE4A\uDE4C\uDE50\uDE53\uDE55\uDE56\uDE58\uDE5A\uDE5C\uDE5E\uDE60\uDE63\uDE65\uDE66\uDE6"
    r"B\uDE73\uDE78\uDE7D\uDE7F\uDE8A\uDE9C-\uDEA0\uDEA4\uDEAA\uDEBC-\uDFFF]|\uD83C[\uDC00-\uDD2F\uDD4A-\uDD4F"
    r"\uDD6A-\uDD6F\uDD8A-\uDFFF]|\uD83E[\uDC00-\uDFEF\uDFFA-\uDFFF]|\uD869[\uDEDE-\uDEFF]|\uD86D[\uDF35-\uDF3"
    r"F]|\uD86E[\uDC1E\uDC1F]|\uD873[\uDEA2-\uDEAF]|\uD87A[\uDFE1-\uDFFF]|\uD87E[\uDE1E-\uDFFF]|\uD884[\uDF4B-"
    r"\uDFFF]|\uDB40[\uDC00-\uDCFF\uDDF0-\uDFFF]")


def _utf16_units(text):
    raw = text.encode("utf-16-le", "surrogatepass")
    return "".join(chr(int.from_bytes(raw[i:i + 2], "little")) for i in range(0, len(raw), 2))


def github_slug(text):
    """The anchor GitHub gives a heading. The Markdown is first reduced to the text the heading shows; then, as
    github-slugger's slug(): lower case, the characters of GITHUB_SLUG_REMOVE removed, each space a hyphen. So
    "From 1.2" is "from-12" here and "from-1-2" from slug()."""
    codes = []

    def keep(m):
        codes.append(m.group(1))                                 # a code span is literal text
        return f"\x00{len(codes) - 1}\x00"
    text = re.sub(r"`([^`]*)`", keep, text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)          # a link shows its text
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"(?<!\w)(__?)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)   # emphasis pairs; a lone _ stays
    text = html.unescape(text.strip(" \t"))                     # CommonMark trims only literal spaces and tabs
    text = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text)
    kept = GITHUB_SLUG_REMOVE.sub("", _utf16_units(text.lower()))
    return kept.encode("utf-16-le", "surrogatepass").decode("utf-16-le").replace(" ", "-")


@functools.cache
def heading_offset():
    """The template's scroll-margin-top for headings, so a GitHub anchor lands below the sticky bar as its
    heading does. The template is kept as the predecessor's, so the alias carries the margin itself."""
    with open(TEMPLATE, encoding="utf-8") as f:
        return re.search(r"^h2, h3, h4, h5, h6 \{ scroll-margin-top: (\d+px);", f.read(), re.M).group(1)


class GithubSlugger:
    """GitHub's numbering of repeated anchors within one Markdown file: the first "a", then "a-1", "a-2"."""

    def __init__(self):
        self.seen = {}

    def slug(self, text):
        base = result = github_slug(text)
        while result in self.seen:
            self.seen[base] += 1
            result = f"{base}-{self.seen[base]}"
        self.seen[result] = 0
        return result


def record_id(path):
    m = DEC_FILE.fullmatch(os.path.basename(path))
    return f"DEC-{m.group(1)}" if m else None


class Page:
    """Renders the sources of one page; knows where every other generated page and record lives."""

    def __init__(self, spec, generated, decisions_page=True):
        self.spec = spec
        self.out = os.path.join(ROOT, spec["out"])
        self.out_dir = os.path.dirname(self.out)
        self.generated = generated     # normalised Markdown path -> its page's path
        self.decisions = spec.get("decisions", False)
        self.decisions_page = decisions_page and spec.get("legacy_decision_nav", True)
        self.toc, self.used = [], set()
        self.aliases, self.sluggers = set(), {}   # GitHub's anchors, and GitHub's numbering per source

    def github_anchor(self, src, text):
        """GitHub's anchor for this heading of src, with the page's record prefix."""
        gh = self.sluggers.setdefault(src, GithubSlugger()).slug(text)
        pre = self.prefix(src)
        return f"{pre}--{gh}" if pre else gh

    def untitled(self, src, lines):
        """The lines without their title. GitHub still numbers the title's anchor, so it is counted."""
        rest = drop_title(lines)
        if len(rest) < len(lines):
            title = next(ln for ln in outside_fences(lines) if ln.startswith("# "))
            self.github_anchor(src, HEADING.match(title).group(2))
        return rest

    # ---- anchors and links

    def prefix(self, src):
        return (record_id(src) or "") if self.decisions else ""

    def anchor(self, src, text):
        base = slug(text)
        pre = self.prefix(src)
        a = f"{pre}--{base}" if pre else base
        n, cand = 2, a
        while cand in self.used or cand in self.aliases:
            cand, n = f"{a}-{n}", n + 1
        self.used.add(cand)
        return cand

    def to(self, page):
        """A path from this page to another generated file, or "" when it is this page."""
        target = os.path.join(ROOT, page)
        if os.path.normpath(target) == os.path.normpath(self.out):
            return ""
        return relpath(target, self.out_dir)

    def link(self, src, url):
        """Where a Markdown link points on the generated pages."""
        if re.match(r"^[a-z]+:", url):
            return url
        if url.startswith("#"):
            pre = self.prefix(src)
            return f"#{pre}--{url[1:]}" if pre else url
        path, _, frag = url.partition("#")
        target = os.path.normpath(os.path.join(os.path.dirname(src), path))
        if self.decisions_page and os.path.dirname(target) == os.path.normpath(os.path.join(ROOT, DECISIONS_DIR)):
            if rid := record_id(target):
                return f"{self.to(DECISIONS_PAGE)}#{rid}--{frag}" if frag else f"{self.to(DECISIONS_PAGE)}#{rid}"
        if target in self.generated:
            page = self.to(self.generated[target])
            return page + (f"#{frag}" if frag else ("" if page else "#top"))
        return relpath(target, self.out_dir) + (f"#{frag}" if frag else "")

    # ---- inline

    def inline(self, src, text):
        # Code spans become placeholders first, so bold, italics and links may hold code.
        codes = []

        def keep(m):
            codes.append(f"<code>{html.escape(m.group(1), quote=False)}</code>")
            return f"\x00{len(codes) - 1}\x00"
        s = re.sub(r"`([^`]*)`", keep, text)
        s = html.escape(s, quote=False)
        links = []

        def hold(markup):
            # A finished link is set aside, so the bare-URL and decision-ID passes do not touch its text.
            links.append(markup)
            return f"\x01{len(links) - 1}\x01"

        def a(m):
            url = re.sub(r"\x00(\d+)\x00", lambda c: re.sub(r"<[^>]+>", "", codes[int(c.group(1))]), m.group(2))
            return hold(f'<a href="{html.escape(self.link(src, html.unescape(url)))}">{m.group(1)}</a>')
        s = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", a, s)
        s = re.sub(r'(?<![="\w/>])(https?://[^\s<)\x00]*[^\s<).,;:\x00])',
                   lambda m: hold(f'<a href="{m.group(1)}">{m.group(1)}</a>'), s)
        page = self.to(DECISIONS_PAGE)
        if self.decisions_page:
            s = DEC_ID.sub(lambda m: hold(f'<a href="{page}#DEC-{m.group(1)}">{m.group(0)}</a>'), s)
        s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
        s = re.sub(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])", r"<em>\1</em>", s)
        s = re.sub(r"~~(.+?)~~", r"<del>\1</del>", s)
        s = re.sub(r"\x01(\d+)\x01", lambda m: links[int(m.group(1))], s)
        return re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], s)

    # ---- blocks

    def blocks(self, src, lines, depth=0):
        out, i = [], 0
        while i < len(lines):
            line = lines[i]
            if not line.strip() or re.fullmatch(r" {0,3}(-{3,}|\*{3,})\s*", line):
                # A thematic break adds nothing the next heading does not already show.
                i += 1
                continue
            if line.strip().startswith("<!--"):
                # A comment marks the Markdown for a test (MODULES.md's module tags); readers do not see it.
                while i < len(lines) and "-->" not in lines[i]:
                    i += 1
                i += 1
                continue
            m = FENCE.match(line)
            if m:
                indent, lang = len(m.group(1)), m.group(2)
                body, i = [], i + 1
                while i < len(lines) and not FENCE.match(lines[i]):
                    body.append(lines[i][indent:] if lines[i][:indent].strip() == "" else lines[i])
                    i += 1
                i += 1
                cls = f' class="lang-{html.escape(lang)}"' if lang else ""
                out.append(f"<pre><code{cls}>{html.escape(chr(10).join(body), quote=False)}</code></pre>")
                continue
            m = HEADING.match(line)
            if m and depth == 0:
                level, text = len(m.group(1)), m.group(2)
                aid = self.anchor(src, text)
                gh = self.github_anchor(src, text)
                # A link written for GitHub uses GitHub's anchor; an empty target under that id serves it here.
                alias = ""
                if gh != aid and gh not in self.used and gh not in self.aliases:
                    self.aliases.add(gh)
                    alias = f'<span id="{html.escape(gh)}" style="scroll-margin-top: {heading_offset()}"></span>'
                level_out = min(level + (1 if self.decisions else 0), 6)
                if level_out <= 3 and not self.decisions:
                    self.toc.append((level_out, aid, text))
                out.append(f'{alias}<h{level_out} id="{aid}">{self.inline(src, text)}'
                           f'<a class="hl" href="#{aid}" aria-label="Link to this section">#</a></h{level_out}>')
                i += 1
                continue
            if line.lstrip().startswith(">"):
                quoted = []
                while i < len(lines) and lines[i].lstrip().startswith(">"):
                    quoted.append(re.sub(r"^\s*> ?", "", lines[i]))
                    i += 1
                out.append(f"<blockquote>{self.blocks(src, quoted, depth + 1)}</blockquote>")
                continue
            if line.lstrip().startswith("|"):
                rows = []
                while i < len(lines) and lines[i].lstrip().startswith("|"):
                    rows.append(lines[i].strip())
                    i += 1
                out.append(self.table(src, rows))
                continue
            if LIST_ITEM.match(line):
                html_list, i = self.list_block(src, lines, i, depth)
                out.append(html_list)
                continue
            para = [line.strip()]
            i += 1
            while (i < len(lines) and lines[i].strip() and not FENCE.match(lines[i])
                   and not HEADING.match(lines[i]) and not lines[i].lstrip().startswith("|")
                   and not lines[i].lstrip().startswith(">") and not LIST_ITEM.match(lines[i])):
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{self.inline(src, ' '.join(para))}</p>")
        return "\n".join(out)

    def table(self, src, rows):
        def cells(row):
            row = row.strip()
            if row.startswith("|"):
                row = row[1:]
            if row.endswith("|") and not row.endswith("\\|"):
                row = row[:-1]
            parts, cur, code, k = [], "", False, 0
            while k < len(row):
                ch = row[k]
                if ch == "\\" and row[k + 1:k + 2] == "|":
                    cur += "|"        # an escaped pipe is a pipe in the cell, as GitHub shows it
                    k += 2
                    continue
                if ch == "`":
                    code = not code
                if ch == "|" and not code:
                    parts.append(cur)
                    cur = ""
                else:
                    cur += ch
                k += 1
            parts.append(cur)
            return [p.strip() for p in parts]
        head = cells(rows[0])
        body = [cells(r) for r in rows[2:]] if len(rows) > 1 and re.match(r"^\|?[\s:|-]+\|?$", rows[1]) else \
            [cells(r) for r in rows[1:]]
        # A column whose every body cell is a figure is right-aligned (tabular figures come from the CSS).
        numeric = [bool(body) and all(re.fullmatch(r"[-+]?[\d.,]+%?", (r[k] if k < len(r) else "").strip())
                                      for r in body) for k in range(len(head))]
        cls = lambda k: ' class="num"' if k < len(numeric) and numeric[k] else ""
        th = "".join(f"<th{cls(k)}>{self.inline(src, c)}</th>" for k, c in enumerate(head))
        trs = "".join("<tr>" + "".join(f"<td{cls(k)}>{self.inline(src, c)}</td>" for k, c in enumerate(r)) + "</tr>"
                      for r in body)
        return f'<div class="tblwrap"><table><thead><tr>{th}</tr></thead><tbody>{trs}</tbody></table></div>'

    def list_block(self, src, lines, i, depth):
        m = LIST_ITEM.match(lines[i])
        base = len(m.group(1))
        ordered = m.group(2)[0].isdigit()
        start = int(m.group(2)[:-1]) if ordered else 1
        items = []
        while i < len(lines):
            m = LIST_ITEM.match(lines[i])
            if not m or len(m.group(1)) != base or m.group(2)[0].isdigit() != ordered:
                break
            content_col = base + len(m.group(2)) + 1
            body = [m.group(3)]
            i += 1
            while i < len(lines):
                ln = lines[i]
                if not ln.strip():
                    nxt = next((x for x in lines[i + 1:] if x.strip()), None)
                    if nxt is not None and len(nxt) - len(nxt.lstrip()) > base:
                        body.append("")
                        i += 1
                        continue
                    break
                ind = len(ln) - len(ln.lstrip())
                if ind <= base and (LIST_ITEM.match(ln) or HEADING.match(ln) or ln.lstrip().startswith("|")):
                    break
                if ind <= base and not body[-1].strip():
                    break
                cut = min(ind, content_col)
                body.append(ln[cut:])
                i += 1
            items.append(body)
        lis = []
        for body in items:
            first, rest = [], []
            for k, ln in enumerate(body):
                if k == 0 or (not rest and ln.strip() and not LIST_ITEM.match(ln) and not FENCE.match(ln)
                              and not ln.startswith(" ") and not ln.lstrip().startswith(">")):
                    first.append(ln.strip())
                else:
                    rest = body[k:]
                    break
            inner = self.inline(src, " ".join(first))
            if rest:
                inner += "\n" + self.blocks(src, rest, depth + 1)
            lis.append(f"<li>{inner}</li>")
        tag = "ol" if ordered else "ul"
        attr = f' start="{start}"' if ordered and start != 1 else ""
        return f"<{tag}{attr}>{''.join(lis)}</{tag}>", i

    # ---- the page

    @staticmethod
    def read(rel):
        with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
            return f.read().split("\n")

    def render_decisions(self):
        intro = self.spec["intro"]
        src_intro = os.path.normpath(os.path.join(ROOT, intro))
        # The intro is the folder README without its title and its table: the index below replaces the table.
        lines = [x for x in self.untitled(src_intro, self.read(intro)) if not x.lstrip().startswith("|")]
        parts = [self.blocks(src_intro, lines)]
        rows, sections = [], []
        for rel in self.spec["sources"]:
            src = os.path.normpath(os.path.join(ROOT, rel))
            rid = record_id(rel)
            lines = self.read(rel)
            h1, status, date = record_meta(rel, lines)
            title = h1.split(":", 1)[1].strip() if ":" in h1 else h1
            self.used.add(rid)
            body = self.untitled(src, lines)
            num = rid[-4:]
            rows.append(f'<tr><td class="num"><a href="#{rid}">{num}</a></td><td>{self.inline(src, title)}</td>'
                        f'<td>{self.inline(src, status)}</td><td class="num">{self.inline(src, date)}</td></tr>')
            self.toc.append((3, rid, f"{num} {title}"))
            sections.append(f'<section class="rec" id="{rid}"><h2>{html.escape(rid)}: {self.inline(src, title)}'
                            f'<a class="hl" href="#{rid}" aria-label="Link to this record">#</a></h2>\n'
                            f'<p class="from">From <code>{html.escape(os.path.basename(rel))}</code></p>\n'
                            + self.blocks(src, body) + "</section>")
        self.used.add("index")
        self.toc.insert(0, (2, "index", "Index"))
        index = ('<h2 id="index">Index<a class="hl" href="#index" aria-label="Link to this section">#</a></h2>'
                 f'<p>{len(rows)} records. Each number links to its record below.</p>'
                 '<div class="tblwrap"><table class="index"><thead><tr><th class="num">Record</th><th>Decision</th>'
                 '<th>Status</th><th class="num">Date</th></tr></thead><tbody>' + "".join(rows) + "</tbody></table></div>")
        return "\n".join(parts + [index] + sections)

    def render(self):
        if self.decisions:
            heading_source = self.spec["intro"]
            body = self.render_decisions()
            sources = (f"<code>{html.escape(os.path.basename(self.spec['intro']))}</code> and the "
                       f"{len(self.spec['sources'])} records <code>DEC-*.md</code> in this folder")
        else:
            heading_source = self.spec["sources"][0]
            src = os.path.normpath(os.path.join(ROOT, heading_source))
            body = self.blocks(src, self.untitled(src, self.read(heading_source)))
            sources = f"<code>{html.escape(os.path.basename(heading_source))}</code>"
        toc = "\n".join(f'<li class="l{lvl}"><a href="#{aid}">{self.inline_plain(text)}</a></li>'
                        for lvl, aid, text in self.toc)
        with open(TEMPLATE, encoding="utf-8") as f:
            page = f.read()
        if not self.decisions_page:  # no decisions page in this run: no link to it in the navigation
            page = page.replace('    <a href="{{DECISIONS}}">Decisions</a>\n', "")
        guide = self.spec.get("guide", GUIDE)
        guide_target = self.generated.get(os.path.normpath(os.path.join(ROOT, guide)), guide)
        values = {
            "{{GENERATOR}}": GENERATOR,
            "{{TITLE}}": self.inline_plain(self.spec["title"]),
            "{{H1}}": self.inline(os.path.join(ROOT, heading_source), self.spec["title"]),
            "{{SCOPE}}": html.escape(self.spec["scope"]),
            "{{LEAD}}": html.escape(self.spec["lead"]),
            "{{SOURCES}}": sources,
            "{{GUIDE}}": html.escape(self.to(guide_target) or "#top"),
            "{{DECISIONS}}": html.escape(self.to(DECISIONS_PAGE) or "#top"),
            "{{TOC}}": toc,
            "{{BODY}}": body,
        }
        for k, v in values.items():
            page = page.replace(k, v)
        return page

    @staticmethod
    def inline_plain(text):
        text = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        text = text.replace("`", "").replace("**", "")
        return html.escape(text, quote=False)


def generated_map(specs):
    """Each Markdown source that has its own page -> that page's path."""
    return {os.path.normpath(os.path.join(ROOT, s["sources"][0])): s["out"] for s in specs if not s.get("decisions")}


def pages():
    """Every page to build: all_pages() and the update guide, minus those with a source that is not in the tree."""
    specs = all_pages()
    historical = os.path.isfile(os.path.join(ROOT, GUIDE))
    for source, (lead, historical_lead) in {
        "HOW-TO-UPDATE.md": (
            "How to change a definition, concept, process or module.",
            "How to change what you received: a definition, a concept, a process or a module.",
        ),
        "HANDOUT.md": (
            "How to use and operate the release.",
            "The handout: from the release zip to loaded stores, and every kind of change, step by step.",
        ),
    }.items():
        if os.path.isfile(os.path.join(ROOT, source)):
            spec = single(source, historical_lead if historical else lead, "This release")
            if not historical:
                spec.update(guide=REFERENCE_GUIDE, legacy_decision_nav=False)
            specs.append(spec)
    return [s for s in specs if all(os.path.exists(os.path.join(ROOT, rel)) for rel in s["sources"] + ([s["intro"]] if "intro" in s else []))]


def build_all():
    """Every page's path -> its HTML. Refuses (ValueError) when a source holds Markdown the renderer does not cover."""
    specs = pages()
    problems = []
    for spec in specs:
        for rel in spec["sources"] + ([spec["intro"]] if "intro" in spec else []):
            problems += unsupported(rel, Page.read(rel))
    if problems:
        raise ValueError("Markdown the renderer does not cover:\n  " + "\n  ".join(problems))
    gen = generated_map(specs)
    decisions_page = any(s.get("decisions") for s in specs)  # when absent, nothing links to it
    return {s["out"]: Page(s, gen, decisions_page).render() for s in specs}


def marked_pages(root=ROOT):
    """Every tracked .html file that carries the generator's mark, as a path from the repository root."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
    if os.path.exists(os.path.join(root, ".git")):
        names = subprocess.check_output(["git", "-C", root, "ls-files", "-z", "*.html"], env=env).decode().split("\0")
    else:  # a tree without Git: every .html file in it
        names = [relpath(os.path.join(r, f), root) for r, ds, fs in os.walk(root) for f in fs
                 if f.endswith(".html") and "__pycache__" not in r]
    marked = []
    for name in filter(None, names):
        try:
            with open(os.path.join(root, name), encoding="utf-8") as f:
                head = f.read(4096)
        except (OSError, UnicodeDecodeError):
            continue
        if MARK in head:
            marked.append(name)
    return sorted(marked)


def orphans(built, marked):
    """Marked pages the builder no longer makes: no source keeps them fresh, so they must be removed by hand."""
    return sorted(set(marked) - set(built))


def main(argv, out_root=ROOT):
    """Write every page under out_root, or with --check compare them; --check also fails on an orphan page."""
    check = "--check" in argv
    stale = []
    built = build_all()
    for out, page in built.items():
        path = os.path.join(out_root, out)
        if check:
            try:
                with open(path, encoding="utf-8") as f:
                    current = f.read()
            except FileNotFoundError:
                current = None
            if current != page:
                stale.append(out)
        else:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(page)
            print(f"wrote {out}")
    lost = orphans(built, marked_pages(out_root)) if check else []
    for s in stale:
        print(f"FAIL {s} differs from a fresh build of its Markdown: run python3 scripts/build_docs_html.py")
    for s in lost:
        print(f"FAIL {s} carries the generator's mark but no source builds it: remove it, or add its source")
    if stale or lost:
        return 1
    if check:
        print("ok  every generated page matches its Markdown")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
