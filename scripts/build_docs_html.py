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
import unicodedata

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
        "KNOWN-OPEN-ITEMS.md": "Review the evidence and decisions still needed for a release.",
        "HOW-TO-UPDATE.md": "Route ontology changes and validate them against the selected packages.",
        "BUSINESS-GLOSSARY.md": "Find the current meaning of terms used in ontology guides and requests.",
        "DATA-DOMAIN-REGISTER.md": "Find the data responsibilities and boundaries for commercial records.",
        "MARKET-DATA-AND-COMMERCIAL-RISK.md": "Trace market inputs and commercial risk responsibilities to the current reference.",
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


def github_slug(text):
    """The anchor GitHub gives a heading: the heading's shown text, lower case one character at a time, keeping
    only letters, marks, numbers, connector punctuation (the underscore among them), the zero-width joiner and
    non-joiner, spaces and hyphens, with each space made a hyphen. So "From 1.2" is "from-12" here and
    "from-1-2" from slug(). Its tests hold github-slugger's fixtures, the suite built to match GitHub."""
    codes = []

    def keep(m):
        codes.append(m.group(1))                                 # a code span is literal text
        return f"\x00{len(codes) - 1}\x00"
    text = re.sub(r"`([^`]*)`", keep, text)
    text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)          # a link shows its text
    text = re.sub(r"<[^>]+>", "", text)
    text = re.sub(r"(?<!\w)(__?)(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", text)   # emphasis pairs; a lone _ stays
    text = html.unescape(text)
    text = re.sub(r"\x00(\d+)\x00", lambda m: codes[int(m.group(1))], text).strip()
    text = "".join(c.lower() for c in text)                      # one at a time: a final capital sigma is σ
    kept = (c for c in text if unicodedata.category(c)[0] in "LMN" or unicodedata.category(c) == "Pc"
            or c in "\u200c\u200d -")
    return "".join(kept).replace(" ", "-")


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
