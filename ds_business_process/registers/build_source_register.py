"""Write the combined source register: the sources DS_Business_Process lists and cites, in one place.

    python build_source_register.py

It reads the lists that hold the sources, and the working core for what cites them:

* `../batches/*/sources.csv`: the public sources each batch added (B5, B7, B24, B25 and B26 so far; a new batch's list is read too);
* `../batches/B6-sources/register.csv`: 1.2's cited sources, each checked at its web address, with its disposition;
* `../migration/core-source-map.csv`: earlier Core source addresses and their recorded successors;
* `../foundations/survey-register.md`: its survey table (one row per standard, framework or ontology surveyed) and
  its standards-by-module table (one row per module, naming the standards for it, with those read for decisions); a
  surveyed standard that a batch's list also holds, under a key named in `HANDOVER`, keeps its survey row, with its
  address on the batch's row;
* `../ontology/core/core.ttl` and each module after it (`../ontology/<module>/<module>.ttl`, since batch B29): every
  `dcterms:source`, and the source author's answers 1.2 cites, which no list holds.

It writes `sources.csv` (one row per source, or per module for the standards-by-module table), `source-log.csv`
(the cited records), `sources.md` (the counts and flagged sources), and the Core process trace to citations
and comparisons.
The lists stay the place a source is added; this register is only written from them,
and its test fails when it is stale or when the core cites a source that no list holds.

It leaves out APQC's process elements, which the core links by `dcterms:references` as a crosswalk
(DSBP-DEC-0005): the survey register counts them, and the register lists APQC's framework once.
"""
from __future__ import annotations

import csv
import io
import re
import sys
from collections import Counter
from pathlib import Path

import rdflib
from rdflib.namespace import DCTERMS, OWL, RDF, SKOS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BATCHES = ROOT / "batches"
B6 = BATCHES / "B6-sources" / "register.csv"
SURVEY = ROOT / "foundations" / "survey-register.md"
# A batch may take ownership of the same address only when the survey and batch cite the same item.
HANDOVER = {"iso-14224-2016", "foaf-vocabulary-099", "apqc-financial-management-definitions", "isa-95-overview"}
FEEDSTOCK_ORIGINAL = "batches/B91-feedstock-arrival-sources/sources.csv"
FEEDSTOCK_CORRECTION = "batches/B93-feedstock-evidence-scope/sources.csv"
# B93 corrects the metadata for these publications. B91 remains the historical batch input.
FEEDSTOCK_CORRECTED_KEYS = {
    "valero-2022-feedstock-supply": "valero-2022-feedstock-supply",
    "par-pacific-2021-refining": "par-pacific-2021-refining",
    "vertex-equilon-2022-crude-supply": "vertex-shell-2022-crude-feedstock-supply",
}
SOURCE_CORRECTIONS = (
    (
        "batches/B32-party-module/sources.csv",
        "batches/B247-publisher-version-evidence/sources.csv",
        {key: key for key in (
            "ecfr-26-48-4081-1",
            "ecfr-40-63-11100",
            "ecfr-40-63-11132",
        )},
    ),
    (
        "batches/B33-market-data-module/sources.csv",
        "batches/B247-publisher-version-evidence/sources.csv",
        {key: key for key in (
            "ecfr-renewable-definitions",
            "ecfr-rin-generation",
        )},
    ),
    (
        "batches/B35-kpi-module/sources.csv",
        "batches/B247-publisher-version-evidence/sources.csv",
        {key: key for key in (
            "kpi-wc17",
            "kpi-wc18",
            "kpi-wc20",
            "kpi-wc31",
            "kpi-wc33",
            "kpi-wc34",
            "kpi-wc8",
            "kpi-we1",
            "kpi-we10",
            "kpi-we13",
            "kpi-we18",
            "kpi-we19",
            "kpi-we2",
            "kpi-we23",
            "kpi-we24",
            "kpi-we4",
            "kpi-we7",
            "kpi-wf39",
            "kpi-wh7",
            "kpi-wi27",
        )},
    ),
    (FEEDSTOCK_ORIGINAL, FEEDSTOCK_CORRECTION, FEEDSTOCK_CORRECTED_KEYS),
    (
        "batches/B182-safety-reporting-boundaries/sources.csv",
        "batches/B184-core-relationship-bibliography/sources.csv",
        {"osha-1904-31-2025": "osha-1904-31-2025-publisher-corrected"},
    ),
)
CORE = ROOT / "ontology" / "core" / "core.ttl"
OUT_CSV = HERE / "sources.csv"
OUT_LOG = HERE / "source-log.csv"
OUT_MD = HERE / "sources.md"
OUT_TRACE = HERE / "core-source-trace.csv"

COLUMNS = ["key", "address", "also_cited_as", "title", "publisher", "version", "issued", "access_date", "tier",
           "kind", "listed_in", "status", "flag", "cited_by", "note"]

SOURCE_MAP = ROOT / "migration" / "core-source-map.csv"
APQC_SOURCE = "src-apqc-pcf-001"
ANSWER = re.compile(r"urn:epm:comment:(\d+)$")
URL = re.compile(r"(?<!`)https?://[^\s`),;]+")

# Why a source should be confirmed or replaced, by status. Check V6 (../validation/dsbp_checks.py) asks each new or
# changed definition for one complete public source; 1.2's unchanged definitions keep the sources 1.2 gave them.
REFUSED = "check V6 does not count it as the public source a new or changed definition needs"
FLAGS = {
    "partial": f"Its page is a hub, catalogue or landing page, not the work itself, so the core gives it no access "
               f"date; {REFUSED}",
    "unverified": f"Its page refused an automated read, so the core gives it no access date; {REFUSED}",
    "not-found": f"No public copy found yet; the core still cites it by a minted IRI, 1.2's moved to the new "
                 f"namespace; {REFUSED}",
    "verified-paywalled": "Its text is sold or for members, so only the publisher's page for it was read; check V6 "
                          "counts it, but the claims it is cited for were not read in it",
    "crosswalk only": f"A crosswalk only (DSBP-DEC-0005); the core cites it by a minted IRI, 1.2's moved to the new "
                      f"namespace, with no address "
                      f"or access date; {REFUSED}",
    "author's answer": "An answer of 1.2's source author, not a public source; check V6 refuses a new or changed "
                       "definition that still cites it, even beside a public source",
}
NO_ACCESS_DATE = {"partial", "unverified", "not-found"}


def _batch_rows() -> list[dict]:
    rows = []
    for path in sorted(BATCHES.glob("*/sources.csv")):
        with path.open(newline="", encoding="utf-8") as fh:
            rows += [{"key": r["key"], "address": r["url"], "title": r["title"], "publisher": r["publisher"],
                      "version": r["version"], "issued": r["issued"], "access_date": r["access_date"],
                      "tier": r["tier"], "kind": r["kind"], "listed_in": f"batches/{path.parent.name}/sources.csv",
                      "status": "read"}
                     for r in csv.DictReader(fh)]
    by_location = {(row["listed_in"], row["key"]): row for row in rows}
    if len(by_location) != len(rows):
        raise ValueError("A batch source file contains a repeated key.")
    for original_path, correction_path, corrected_keys in SOURCE_CORRECTIONS:
        for old_key, new_key in corrected_keys.items():
            original = by_location.get((original_path, old_key))
            correction = by_location.get((correction_path, new_key))
            if original is None or correction is None or original["address"] != correction["address"]:
                raise ValueError(f"Source correction {new_key} must match the original source address in {original_path}.")
            correction["note"] = f"Corrects {old_key} in {original_path}."
            rows.remove(original)
    return rows


def _historical_addresses() -> dict[str, tuple[str, str]]:
    addresses = {}
    with SOURCE_MAP.open(newline="", encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            old, current = row["baseline_iri"], row["new_iri"]
            key = old.rsplit("/", 1)[-1]
            if not key or key in addresses:
                raise ValueError(f"The Core source map must identify each source once: {key}")
            addresses[key] = (old, current)
    return addresses


def _b6_rows(addresses: dict[str, tuple[str, str]]) -> list[dict]:
    rows = []
    with B6.open(newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            old, current = addresses[r["id"]]
            row = {"key": r["id"], "address": r["url"], "also_cited_as": old, "title": r["title"],
                   "publisher": r["publisher"], "version": r["version"], "issued": r["issued"],
                   "access_date": r["access_date"], "kind": "1.2 source",
                   "listed_in": "batches/B6-sources/register.csv", "status": r["disposition"], "note": r["note"]}
            if r["disposition"] == "not-found":
                # B6 left the minted record; batch B21 moved it to the new namespace, and the core cites it there.
                if not current:
                    raise ValueError(f"The Core source map needs the moved address for {r['id']}.")
                row["also_cited_as"] += " " + current
            if r["disposition"] in NO_ACCESS_DATE and r["access_date"]:
                # B6's date is the day the page was read; the core gives these sources no access date.
                row["access_date"] = ""
                row["note"] = f"{r['note']}. Page read {r['access_date']}."
            rows.append(row)
    return rows


def _table(text: str, heading: str, header: str, width: int) -> list[list[str]]:
    section = text.split(f"## {heading}", 1)[1].split("\n## ", 1)[0]
    rows = []
    for line in section.splitlines():
        if not line.lstrip().startswith("|") and " | " not in line:
            continue
        if line.startswith(header) or line.startswith("|---"):
            continue
        cells = [c.strip() for c in line.strip().strip("|").split(" | ")]
        if not line.startswith("| ") or len(cells) != width:
            raise ValueError(f"{heading}: a row the register cannot read: {line[:80]}")
        rows.append(cells)
    return rows


def _slug(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.split(" (")[0].lower()).strip("-")
    return slug if len(slug) <= 40 else slug[:40].rsplit("-", 1)[0]


def _survey_rows(addresses: dict[str, tuple[str, str]]) -> list[dict]:
    text = SURVEY.read_text(encoding="utf-8")
    listed_in = "foundations/survey-register.md"
    rows = []
    for name, _covers, _licence, version, treatment, _step in _table(
            text, "Survey of public ontologies and code lists", "| Source |", 6):
        title = re.split(r",\s+`?https?://", name, maxsplit=1)[0]
        title = re.sub(r"\s*\(`[^)]*\)", "", title).strip()
        urls = URL.findall(name)
        note = f"Treatment: {treatment.rstrip('.')}."
        if urls[1:]:
            note += f" Also at: {', '.join(urls[1:])}."
        row = {"key": "survey-" + _slug(title), "address": urls[0] if urls else "", "title": title,
               "version": version, "kind": "standard or framework surveyed", "listed_in": listed_in,
               "status": "surveyed", "note": note}
        if title.startswith("APQC PCF"):
            # 1.2 cites APQC's framework, with no version, by an IRI it minted; batch B6 left that node, since APQC is
            # a crosswalk only, and batch B21 moved it to the new namespace with its local path (DSBP-DEC-0092). The
            # register counts its citations on this row, the version the survey re-checked.
            old, current = addresses[APQC_SOURCE]
            if not current:
                raise ValueError("The Core source map needs the moved APQC source address.")
            row["also_cited_as"] = f"{old} {current}"
            row["status"] = "crosswalk only"
            row["note"] += (" The core cites 1.2's unversioned node for APQC's framework, which 1.2 minted as "
                            f"{old} and batch B21 moved to {current}; its citations are counted here.")
        rows.append(row)
    for module, standards, status in _table(text, "Standards by module", "| Module or area |", 3):
        rows.append({"key": "module-" + _slug(module), "title": f"Standards for {module}: {standards}",
                     "kind": "standards for a module", "listed_in": listed_in, "status": "listed by module",
                     "note": f"Status: {status}"})
    return rows


def working_release() -> rdflib.Graph:
    """The working core and every module after it: each `ontology/<module>/<module>.ttl`, never a shapes file."""
    g = rdflib.Graph()
    g.parse(CORE, format="turtle")
    for path in sorted(ROOT.glob("ontology/*/*.ttl")):
        if path != CORE and path.stem == path.parent.name:
            g.parse(path, format="turtle")
    return g


def build_rows(core: rdflib.Graph) -> list[dict]:
    batch_rows = _batch_rows()
    marine_sources = [row for row in batch_rows if row["key"] == "ecfr-33-154-100"]
    if len(marine_sources) == 2:
        paths = {row["listed_in"]: row for row in marine_sources}
        owner = "batches/B42-logistics-operations/sources.csv"
        predecessor = "batches/B46-transport-lanes/sources.csv"
        if (set(paths) != {owner, predecessor}
                or any(paths[owner][field] != paths[predecessor][field]
                       for field in marine_sources[0] if field != "listed_in")):
            raise ValueError("Core and Transport Mode disagree on the shared marine applicability source.")
        batch_rows.remove(paths[predecessor])
    addresses = _historical_addresses()
    rows = batch_rows + _b6_rows(addresses) + _survey_rows(addresses)
    # A standard the survey register lists and a batch later cites keeps its survey row, but its address moves to the
    # batch's row, which counts its citations. Only the batch keys in HANDOVER may take a survey row's address; any
    # other address on two rows is still refused below.
    held = {r["address"]: r["key"] for r in rows
            if r["listed_in"].startswith("batches/") and r.get("address") and r["key"] in HANDOVER}
    for r in rows:
        if r["listed_in"].startswith("foundations/") and r.get("address") in held:
            r["note"] += (f" Its address, {r['address']}, is on the row {held[r['address']]}, which counts its "
                          f"citations.")
            r["address"] = ""
    cited = Counter(str(o) for _, o in set(core.subject_objects(DCTERMS.source)))
    for address in sorted(a for a in cited if ANSWER.match(a)):
        title = core.value(rdflib.URIRef(address), DCTERMS.title)
        rows.append({"key": "answer-" + ANSWER.match(address).group(1), "address": address,
                     "title": str(title) if title else "", "publisher": "1.2's source author",
                     "kind": "source author's answer", "listed_in": "ontology/core/core.ttl",
                     "status": "author's answer"})
    out, by_address, keys = [], {}, set()
    for r in rows:
        r = {c: r.get(c, "") for c in COLUMNS}
        if r["key"] in keys:
            raise ValueError(f"the key {r['key']} is on two rows")
        keys.add(r["key"])
        addresses = [a for a in [r["address"], *r["also_cited_as"].split(" ")] if a]
        for a in addresses:
            if a in by_address:
                raise ValueError(f"{a} is on two rows: {by_address[a]} and {r['key']}")
            by_address[a] = r["key"]
        r["cited_by"] = str(sum(cited[a] for a in addresses))
        r["flag"] = FLAGS.get(r["status"], "")
        out.append(r)
    missing = sorted(set(cited) - set(by_address))
    if missing:
        raise ValueError(f"the core cites sources that no list holds: {', '.join(missing)}")
    return out


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_csv(rows: list[dict]) -> str:
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue()


def render(rows: list[dict]) -> tuple[str, str]:
    by_list = Counter(r["listed_in"] for r in rows)
    cited = [r for r in rows if r["cited_by"] != "0"]
    flagged = [r for r in rows if r["flag"]]
    answers = ("It refuses a new or changed definition that still cites one of the source author's answers at all. "
               if any(r["status"] == "author's answer" for r in rows) else
               "It refuses a new or changed definition that cites one of the source author's answers at all; since "
               "batch B22 (DSBP-DEC-0093) removed the scoped sequences, their only citers, the core cites none and "
               "the register lists none. ")
    md = ["# Source register", "",
          "The sources DS_Business_Process lists and cites, in one place. `build_source_register.py` writes this page "
          "and `sources.csv` from the lists below and the working release, the core and the modules after it; edit "
          "those lists, never this page. Its test fails when the register is stale, or when the working release "
          "cites a source that no list holds.", "",
          "The [source log](source-log.csv) lists the records with a source citation in the working release. "
          "Each record keeps its aliases, bibliographic fields, status and any verification flag.", "",
          "Use [Core source trace](core-source-trace.csv) to find the Core process IDs that cite or compare a "
          "source. The relation column separates source statements from comparisons. A source statement carries "
          "the register's status and any flag. An APQC element comparison can lack a source key because the "
          "survey register inventories those elements.", "",
          f"{len(rows)} rows. The working release cites {len(cited)} of them. A row's count of citations is the "
          "number of terms and records that link to it through `dcterms:source`. The ontology records comparisons, "
          "such as the ASCM shipping references, through `dcterms:references`. The standards-by-module rows follow "
          "the survey register. APQC's "
          "process elements, which the core links as a crosswalk by `dcterms:references`, are counted in the survey "
          "register, not here.", "",
          "| Listed in | Rows |", "|---|---|"]
    md += [f"| `{k}` | {n} |" for k, n in by_list.items()]
    md += ["", "## Sources to confirm or replace", "",
           f"{len(flagged)} sources. Check V6 asks each new or changed definition for one complete public source, and "
           "it does not count any of these but the paywalled ones; those it counts, though only the publisher's page "
           "for each was read. " + answers + "Each keeps its flag while its list records it so.", "",
           "| Key | Title | Status | Citations | Why it is flagged |", "|---|---|---|---|---|"]
    md += [f"| `{r['key']}` | {_cell(r['title'])} | {r['status']} | {r['cited_by']} | {r['flag']} |" for r in flagged]
    md += ["", "The full register, with each source's address, version, access date and note, is `sources.csv`.", ""]
    return render_csv(rows), "\n".join(md)


def render_core_trace(core: rdflib.Graph, rows: list[dict]) -> str:
    """Trace each Core process citation or comparison to its declared source address."""
    scheme, = core.subjects(RDF.type, OWL.Ontology)
    processes = set(core.subjects(SKOS.inScheme, scheme))
    by_address = {
        address: row
        for row in rows
        for address in (row["address"], *row["also_cited_as"].split())
        if address
    }
    citations = []
    for predicate, relation in ((DCTERMS.source, "source"), (DCTERMS.references, "comparison")):
        for process, target in core.subject_objects(predicate):
            if process not in processes:
                continue
            ident = core.value(process, SKOS.notation, any=False)
            if ident is None:
                raise ValueError(f"An attributed Core process needs a notation: {process}")
            record = by_address.get(str(target), {})
            if relation == "source" and not record:
                raise ValueError(f"A Core source is missing from the source register: {target}")
            citations.append((str(ident), relation, str(target), record.get("key", ""),
                              record.get("status", ""), record.get("flag", "")))
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(("process_id", "relation", "target", "source_key", "source_status", "source_flag"))
    writer.writerows(sorted(citations))
    return output.getvalue()


def main() -> int:
    rows = build_rows(working_release())
    csv_text, md_text = render(rows)
    core_trace = render_core_trace(rdflib.Graph().parse(CORE), rows)
    OUT_CSV.write_text(csv_text, encoding="utf-8", newline="")
    cited = [row for row in rows if int(row["cited_by"])]
    OUT_LOG.write_text(render_csv(cited), encoding="utf-8", newline="")
    OUT_MD.write_text(md_text, encoding="utf-8", newline="")
    OUT_TRACE.write_text(core_trace, encoding="utf-8", newline="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
