"""Write the combined source register: every source DS_Business_Process lists or cites, in one place.

    python build_source_register.py

It reads the four lists that hold the sources, and the working core for what cites them:

* `../batches/B5-definitions/sources.csv`: the public sources batch B5 added;
* `../batches/B6-sources/register.csv`: 1.2's cited sources, each checked at its web address, with its disposition;
* `../batches/B7-sources/sources.csv`: the public sources batch B7 added;
* `../foundations/survey-register.md`: the standards, frameworks and ontologies surveyed (its survey table);
* `../ontology/core/core.ttl`: every `dcterms:source`, and the source author's answers 1.2 cites, which no list holds.

It writes `sources.csv` (one row per source) and `sources.md` (the counts and the flagged sources). The lists stay the
place a source is added; this register is only written from them, and its test fails when it is stale or when the
core cites a source that no list holds.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from collections import Counter
from pathlib import Path

import rdflib
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
B5 = ROOT / "batches" / "B5-definitions" / "sources.csv"
B6 = ROOT / "batches" / "B6-sources" / "register.csv"
B7 = ROOT / "batches" / "B7-sources" / "sources.csv"
SURVEY = ROOT / "foundations" / "survey-register.md"
CORE = ROOT / "ontology" / "core" / "core.ttl"
OUT_CSV = HERE / "sources.csv"
OUT_MD = HERE / "sources.md"

COLUMNS = ["key", "address", "also_cited_as", "title", "publisher", "version", "issued", "access_date", "tier",
           "kind", "listed_in", "status", "flag", "cited_by", "note"]

MINTED = "https://w3id.org/mpc/ontology/source/"
ANSWER = re.compile(r"urn:epm:comment:(\d+)$")

# Why a source is not fit to stand as evidence on its own, by status.
FLAGS = {
    "partial": "Its page is a hub, catalogue or landing page, not the work itself; check V6 refuses it as evidence",
    "unverified": "Its page refused an automated read; check V6 refuses it as evidence",
    "not-found": "No public copy found yet; check V6 refuses it as evidence",
    "verified-paywalled": "The text is sold or for members; only the publisher's page for it was read",
    "author's answer": "An answer of 1.2's source author, not a public source; to be re-sourced",
}


def _batch_rows(path: Path, batch: str) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return [{"key": r["key"], "address": r["url"], "title": r["title"], "publisher": r["publisher"],
                 "version": r["version"], "issued": r["issued"], "access_date": r["access_date"], "tier": r["tier"],
                 "kind": r["kind"], "listed_in": f"batches/{batch}/sources.csv", "status": "read"}
                for r in csv.DictReader(fh)]


def _b6_rows() -> list[dict]:
    with B6.open(newline="", encoding="utf-8") as fh:
        return [{"key": r["id"], "address": r["url"], "also_cited_as": MINTED + r["id"], "title": r["title"],
                 "publisher": r["publisher"], "version": r["version"], "issued": r["issued"],
                 "access_date": r["access_date"], "kind": "1.2 source", "listed_in": "batches/B6-sources/register.csv",
                 "status": r["disposition"], "note": r["note"]}
                for r in csv.DictReader(fh)]


def _survey_rows() -> list[dict]:
    text = SURVEY.read_text(encoding="utf-8")
    table = text.split("## Survey of public ontologies and code lists", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in table.splitlines():
        if not line.startswith("| ") or line.startswith("| Source |"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if len(cells) != 6:
            raise ValueError(f"survey row with {len(cells)} cells: {line[:80]}")
        name, covers, licence, version, treatment, step = cells
        title = re.split(r",\s+`?https?://", name, maxsplit=1)[0]
        title = re.sub(r"\s*\(`[^)]*\)", "", title).strip()
        url = re.search(r"(?<!`)https?://[^\s`),]+", name)
        slug = re.sub(r"[^a-z0-9]+", "-", title.split(" (")[0].lower()).strip("-")
        key = "survey-" + (slug if len(slug) <= 40 else slug[:40].rsplit("-", 1)[0])
        row = {"key": key, "address": url.group(0) if url else "", "title": title, "version": version,
               "kind": "standard or framework surveyed", "listed_in": "foundations/survey-register.md",
               "status": "surveyed", "note": f"Treatment: {treatment}"}
        if title.startswith("APQC PCF"):
            # 1.2 cites APQC by an IRI it minted; batch B6 left it, since APQC is a crosswalk only (DSBP-DEC-0005).
            row["also_cited_as"] = MINTED + "src-apqc-pcf-001"
        rows.append(row)
    return rows


def build_rows(core: rdflib.Graph) -> list[dict]:
    rows = _batch_rows(B5, "B5-definitions") + _b6_rows() + _batch_rows(B7, "B7-sources") + _survey_rows()
    cited = Counter(str(o) for _, o in set(core.subject_objects(DCTERMS.source)))
    for address in sorted(a for a in cited if ANSWER.match(a)):
        title = core.value(rdflib.URIRef(address), DCTERMS.title)
        rows.append({"key": "answer-" + ANSWER.match(address).group(1), "address": address,
                     "title": str(title) if title else "", "publisher": "1.2's source author",
                     "kind": "source author's answer", "listed_in": "ontology/core/core.ttl",
                     "status": "author's answer"})
    by_address: dict[str, dict] = {}
    for r in rows:
        r = {c: r.get(c, "") for c in COLUMNS} | r
        for a in [r.get("address", ""), *filter(None, r.get("also_cited_as", "").split(" "))]:
            if a and a in by_address:
                raise ValueError(f"{a} is on two rows: {by_address[a]['key']} and {r['key']}")
            if a:
                by_address[a] = r
    missing = sorted(set(cited) - set(by_address))
    if missing:
        raise ValueError(f"the core cites sources that no list holds: {', '.join(missing)}")
    out = []
    for r in rows:
        r = {c: r.get(c, "") for c in COLUMNS}
        r["cited_by"] = str(sum(cited[a] for a in [r["address"], *filter(None, r["also_cited_as"].split(" "))] if a))
        r["flag"] = FLAGS.get(r["status"], "")
        out.append(r)
    keys = Counter(r["key"] for r in out)
    if [k for k, n in keys.items() if n > 1]:
        raise ValueError(f"keys on two rows: {[k for k, n in keys.items() if n > 1]}")
    return out


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render(rows: list[dict]) -> tuple[str, str]:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)

    by_list = Counter(r["listed_in"] for r in rows)
    cited = [r for r in rows if r["cited_by"] != "0"]
    flagged = [r for r in rows if r["flag"]]
    md = ["# Source register", "",
          "Every source DS_Business_Process lists or cites, in one place. `build_source_register.py` writes this page and "
          "`sources.csv` from the lists below and the working core; edit those lists, never this page. Its test fails "
          "when the register is stale, or when the core cites a source that no list holds.", "",
          f"{len(rows)} sources; the working core cites {len(cited)} of them.", "",
          "| Listed in | Sources |", "|---|---|"]
    md += [f"| `{k}` | {n} |" for k, n in by_list.items()]
    md += ["", "## Sources not fit to stand as evidence on their own", "",
           f"{len(flagged)} sources. Each stays flagged until a later batch confirms it, replaces it or removes it.", "",
           "| Key | Title | Status | Concepts citing it | Why it is flagged |", "|---|---|---|---|---|"]
    md += [f"| `{r['key']}` | {_cell(r['title'])} | {r['status']} | {r['cited_by']} | {r['flag']} |" for r in flagged]
    md += ["", "The full register, with each source's address, version, access date and note, is `sources.csv`.", ""]
    return buf.getvalue(), "\n".join(md)


def main() -> int:
    core = rdflib.Graph()
    core.parse(CORE, format="turtle")
    csv_text, md_text = render(build_rows(core))
    OUT_CSV.write_text(csv_text, encoding="utf-8", newline="")
    OUT_MD.write_text(md_text, encoding="utf-8", newline="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
