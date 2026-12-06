"""Copy the KPI research's tables into this batch, and write the batch's evidence rows and source records from them.

    python refresh_inputs.py <research folder>
    python refresh_inputs.py --keep-inputs
    python build_candidate.py && python refresh_inputs.py --prune && python build_candidate.py

The research folder is the project's `wave1/kpi/`, outside the repository. The script copies `measures.csv`,
`measure-process-links.csv`, `legacy-map.csv` and `ready-keys.txt` into `inputs/`; gives each ready measure that has
none the next neutral ID in `inputs/measure-ids.csv`, so an ID once given never moves; writes `quotes.csv`, the evidence
rows the ready measures and the code lists cite, from the research's `evidence.csv`, this batch's own rows below and
`opened-rows.csv`, `population-method.csv` and `rechecked-rows.csv`. Later rechecks replace matching evidence IDs.
The refresh keeps the approved URL and clears passages with a failed or link-only verdict. The script
writes `sources.csv`, one record for each source a usable row is from that the core and the party module do not already
describe. With `--prune`, after a build, it keeps only the source records the module cites. build_candidate.py reads only `inputs/`, `quotes.csv` and `sources.csv`, so its test needs no research folder.

With --keep-inputs the script rebuilds only sources.csv from the saved quotes and publication versions.

Decision pack 5's SRC-1 rows are left out, and the iso.org rows keep a link and title only (HC-6).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import shutil
import sys
from pathlib import Path

import rdflib
from rdflib.namespace import DCTERMS

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("b35_refresh_builder", HERE / "build_candidate.py")
builder = importlib.util.module_from_spec(spec)
spec.loader.exec_module(builder)

from dsbp_checks import _is_date
DSBP_ROOT = HERE.parents[1]
COPIED = ("measures.csv", "measure-process-links.csv", "legacy-map.csv", "ready-keys.txt")
QUOTE_COLUMNS = ["id", "url", "title", "publisher", "version", "access_date", "verdict", "tier", "passage",
                 "read_method"]
SOURCE_COLUMNS = ["key", "url", "title", "publisher", "version", "issued", "access_date", "tier", "kind"]
SRC1_EXCLUDED = {"WJ7", "WJ8", "WJ9", "WJ10", "WJ11", "WJ12", "WG24", "WG25", "WG26", "WG30", "B34", "B35"}
ID_ALIAS = {"EN-MPC-CBA": "EN-RF1-CBA"}  # as build_candidate.py: a research ID with a company's ticker
HC6_LINK_ONLY = {"B33", "WE29", "WE30", "WE32", "WG33"}
# A row the research left without a publisher, named as the core names the same host's records.
PUBLISHER_BY_HOST = {"www.ecfr.gov": "Office of the Federal Register (eCFR)"}
DOCUMENT_TITLES = {
    "https://www.iosco.org/library/pubdocs/pdf/IOSCOPD391.pdf": "Principles for Oil Price Reporting Agencies - Final Report",
}
# One source at two addresses: each row uses the address the module cites.
SAME_SOURCE = {
    "https://cftc.gov/MarketReports/CommitmentsofTraders/ExplanatoryNotes":
        "https://www.cftc.gov/MarketReports/CommitmentsofTraders/ExplanatoryNotes/index.htm",
    "http://cftc.gov/MarketReports/CommitmentsofTraders/DisaggregatedExplanatoryNotes":
        "https://www.cftc.gov/MarketReports/CommitmentsofTraders/DisaggregatedExplanatoryNotes/index.htm",
    "https://law.cornell.edu/cfr/text/17/229.305": "https://www.law.cornell.edu/cfr/text/17/229.305",
    "https://iosco.org/library/pubdocs/pdf/ioscopd391.pdf": "https://www.iosco.org/library/pubdocs/pdf/IOSCOPD391.pdf",
    "https://www.energystar.gov/industrial_plants/measure-track-and-benchmark/energy-star-energy-10":
        "https://www.energystar.gov/buildings/facility-owners-and-managers/industrial-plants/measure-track-and-benchmark/"
        "energy-star-energy-10",
}
# One tier vocabulary in quotes.csv (review round 2): the research's words, with its category table's numeric tiers
# mapped onto them. Its tier 2 rows are an industry body, a standards owner's page or a reproduction, not companies.
QUOTE_TIER = {"1": "tier1", "2": "industry body"}
TIER = {"tier1": "1", "company": "2", "industry body": "3", "practitioner": "4", "vendor": "4"}
KIND = {"1": "standard, regulator or government statistics", "2": "company filing or publication",
        "3": "industry body, standards owner's page or reproduction",
        "4": "practitioner or vendor source (supporting only)"}
SASB_RM = "https://d3flraxduht3gu.cloudfront.net/latest_standards/oil-and-gas-refining-and-marketing-standard_en-gb.pdf"
SASB_MD = "https://d3flraxduht3gu.cloudfront.net/latest_standards/oil-and-gas-midstream-standard_en-gb.pdf"
SASB_PUB = "IFRS Foundation (SASB Standards, under the ISSB)"
RM_TITLE = "Oil & Gas – Refining & Marketing, Sustainability Accounting Standard"
MD_TITLE = "Oil & Gas – Midstream, Sustainability Accounting Standard"
# The rows this batch opened on 2026-12-02 (TinyFish fetch_content), each passage word for word from the page.
OWN = [
    ("kimball", "https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/kimball-techniques/"
     "dimensional-modeling-techniques/additive-semi-additive-non-additive-fact/",
     "Additive, Semi-Additive, and Non-Additive Facts", "Kimball Group", "web page, no date shown", "practitioner",
     "Semi-additive measures can be summed across some dimensions, but not all; balance amounts are common "
     "semi-additive facts because they are additive across all dimensions except time. Finally, some measures are "
     "completely non-additive, such as ratios."),
    ("apqc-pcf8", "https://www.apqc.org/resource-library/resource-collection/pcf-version-80-process-definitions-and-"
     "key-measures-collection", "PCF Version 8.0 Process Definitions and Key Measures Collection", "APQC",
     "last updated 2026-03-24", "industry body", "The documents also provide key performance indicators (KPIs) that APQC "
     "recommends for measuring and tracking the performance of each process group."),
    ("B35-S1", SASB_RM, RM_TITLE, SASB_PUB, "Version 2023-12", "tier1", "2.1 Market share shall be calculated as "
     "revenue from these products divided by the size of the total addressable market."),
    ("B35-S3", SASB_RM, RM_TITLE, SASB_PUB, "Version 2023-12", "tier1", "3.2 The percentage shall be calculated as "
     "the total amount of gross global Scope 1 GHG emissions (CO 2-e) covered under emissions-limiting regulations "
     "divided by"),
    ("B35-S4", SASB_RM, RM_TITLE, SASB_PUB, "Version 2023-12", "tier1", "The entity shall disclose the total amount "
     "of monetary losses incurred during the reporting period resulting from legal proceedings associated with price "
     "gouging, price fixing or price manipulation."),
    ("B35-S6", SASB_MD, MD_TITLE, SASB_PUB, "Version 2023-12", "tier1", "2.1 A NAR is defined as the unintentional "
     "release of a hazardous material while in transit, including loading and unloading while in railroad "
     "possession, that is not caused by a derailment, collision or other rai"),
    ("B35-S7", SASB_MD, MD_TITLE, SASB_PUB, "Version 2023-12", "tier1", "legal proceedings associated with pipeline "
     "and storage regulations related to competitive behaviour, which include those related to rates, pipeline "
     "access, price gouging or price fixing."),
]


def read(path: Path) -> list[dict]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def write(path: Path, columns: list[str], rows: list[dict]) -> None:
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=columns, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def evidence_ids(text: str) -> list[str]:
    return [ID_ALIAS.get(x.strip(), x.strip()) for x in re.split(r"[;,]", text) if x.strip()]


def id_order(i: str) -> tuple:
    m = re.fullmatch(r"([A-Za-z-]+?)(\d+)", i)
    return (m.group(1), int(m.group(2))) if m else (i, 0)


def publisher(p: str) -> str:
    return re.sub(r"\s*\((?:via [^)]*|SEC EDGAR|SEC filing copy|SEC filing|10-K via [^)]*)\)", "", p).strip()


def apply_rechecks(quotes: list[dict], rechecked: list[dict]) -> list[dict]:
    by_id = {quote["id"]: quote for quote in quotes}
    if len(by_id) != len(quotes):
        raise ValueError("two quotes share an evidence ID")
    seen = set()
    for row in rechecked:
        quote_id = row["id"]
        old = by_id.get(quote_id)
        url = SAME_SOURCE.get(row["url"], row["url"])
        if (quote_id in seen or quote_id in HC6_LINK_ONLY or old is None or old["url"] != url
                or not builder.checked_passage(row) or not _is_date(old["access_date"])
                or row["access_date"] < old["access_date"]):
            raise ValueError(f"{quote_id}: recheck needs the same evidence ID and URL, a checked passage and a current date")
        by_id[quote_id] = {**row, "url": url}
        seen.add(quote_id)
    return list(by_id.values())


def write_sources(quotes: list[dict]) -> int:
    core = rdflib.Graph().parse(DSBP_ROOT / "ontology" / "core" / "core.ttl")
    sources = source_records(quotes, builder.described(core))
    write(HERE / "sources.csv", SOURCE_COLUMNS, sources)
    return len(sources)


def main(research: Path, copy: bool = True) -> None:
    if not copy:
        quotes = read(HERE / "quotes.csv")
        written = write_sources(quotes)
        print(f"{written} source records from {len(quotes)} saved evidence rows")
        return

    for name in COPIED:
        shutil.copyfile(research / name, HERE / "inputs" / name)
    measures = read(HERE / "inputs" / "measures.csv")
    ready = [r for r in measures if r["status"] == "ready"]

    ids = read(HERE / "inputs" / "measure-ids.csv")
    have = {r["key"] for r in ids}
    for r in ready:
        if r["key"] not in have:
            ids.append({"key": r["key"], "notation": f"DSBP-M-{len(ids) + 1:06d}"})
    write(HERE / "inputs" / "measure-ids.csv", ["key", "notation"], ids)

    evidence = {ID_ALIAS.get(r["id"], r["id"]): r for r in read(research / "evidence.csv")}
    want = {i for r in ready for i in evidence_ids(r["evidence"])} | {i for i in evidence if i.startswith("WG")}
    quotes = []
    for i in sorted(want & set(evidence) - SRC1_EXCLUDED, key=id_order):
        e = evidence[i]
        checked = e["verify_verdict"] in ("verified", "corrected")
        row = {"id": i, "url": e["final_url"] or e["source_url"], "title": e["title"], "publisher": e["publisher"],
               "version": e["date_or_version"], "access_date": e["access_date"], "verdict": e["verify_verdict"],
               "tier": QUOTE_TIER.get(e["tier"], e["tier"]), "passage": e["verified_passage"] if checked and e["verified_passage"]
               else e["passage"], "read_method": e["read_method"] or e["read_mode"]}
        if i in HC6_LINK_ONLY:
            row.update(passage="", verdict="link only (HC-6)")
        quotes.append(row)
    quotes += [dict(zip(QUOTE_COLUMNS, (i, u, t, p, v, "2026-12-02", "verified", tier, text,
                                        "TinyFish fetch_content, 2026-12-02")))
               for i, u, t, p, v, tier, text in OWN]
    # The rows this batch opened in review round 1 (TinyFish fetch_content, 2026-12-02), each passage checked by
    # script to be an exact substring of the page text the fetch returned.
    quotes += [dict(r, access_date="2026-12-02", verdict="verified") for r in read(HERE / "opened-rows.csv")]
    quotes += read(HERE / "population-method.csv")
    for q in quotes:
        q["url"] = SAME_SOURCE.get(q["url"], q["url"])
        if q["verdict"] == "failed":
            q["passage"] = ""  # a row that failed its check is never cited, so its text is not kept
    quotes = apply_rechecks(quotes, read(HERE / "rechecked-rows.csv"))
    write(HERE / "quotes.csv", QUOTE_COLUMNS, quotes)

    written = write_sources(quotes)
    print(f"{len(ready)} ready measures, {len(ids)} IDs, {len(quotes)} evidence rows, {written} source records")


# A display note may have parentheses. A publisher's citation can contain both
# punctuation and dates, so remove recognized notes without scanning past their field.
DISPLAY_PREFIX = re.compile(
    r"^(?:(?:eCFR|title\s+\d+|text)\b[\s,]*)*"
    r"(?:current|(?:as\s+)?displayed|(?:up to date\s+)?as of)\b",
    re.IGNORECASE,
)
DISPLAY_LABEL = re.compile(r"eCFR(?:\s+title\s+\d+)?(?:\s+text)?", re.IGNORECASE)
DISPLAY_FOLLOWUP = re.compile(r"text|title\s+\d+", re.IGNORECASE)
MONTH_DAY = re.compile(r"\b[a-z]{3,9}\.?\s+\d{1,2}$", re.IGNORECASE)
INNER_PARENTHESIS = re.compile(r"\(\s*([^()]*)\)")
DISPLAY_DATE = (
    r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}|"
    r"[a-z]{3,9}\.?(?:\s+\d{1,2},?)?\s+\d{4}|\d{1,2}\s+[a-z]{3,9}\.?\s+\d{4})"
)
DISPLAY_TAIL = re.compile(
    rf"(?:(?:(?:as\s+)?displayed|text|up to date)\s*)*(?:as of\s+)?(?:{DISPLAY_DATE})?",
    re.IGNORECASE,
)


def is_display_field(value: str) -> bool:
    value = value.strip().rstrip(".").rstrip()
    if DISPLAY_LABEL.fullmatch(value):
        return True
    prefix = DISPLAY_PREFIX.match(value)
    return bool(prefix and DISPLAY_TAIL.fullmatch(value[prefix.end():].strip()))



def without_display_notes(note: str) -> str:
    """Remove display fields while retaining adjacent publication fields in order."""
    while True:
        cleaned = INNER_PARENTHESIS.sub(
            lambda part: "" if is_display_field(part[1].strip()) else part[0],
            note,
        )
        if cleaned == note:
            break
        note = cleaned

    fields = []
    depth = 0
    start = 0
    separator = ""
    for index, character in enumerate(note):
        if character == "(":
            depth += 1
        elif character == ")":
            depth = max(0, depth - 1)
        elif character in ",;" and depth == 0:
            field = note[start:index]
            if character == "," and MONTH_DAY.search(field.strip()) and re.match(r"\s*\d{4}\b", note[index + 1:]):
                continue
            fields.append((separator, field))
            separator, start = character, index + 1
    fields.append((separator, note[start:]))

    kept = []
    after_display = False
    for separator, field in fields:
        value = field.strip()
        display = is_display_field(value) or (after_display and DISPLAY_FOLLOWUP.fullmatch(value))
        after_display = bool(display)
        if not display:
            kept.append((separator, field.rstrip()))
    if not kept:
        return ""
    return (kept[0][1] + "".join(delimiter + field for delimiter, field in kept[1:])).strip(" ,;")


def publication_version(note: str) -> str:
    """Keep the publisher's version note apart from the evidence row's read date."""
    note = re.sub(
        r"(?:[,;]\s*|\s+|^)\(?(?:as )?(?:read|accessed|retrieved|consulted|viewed)(?: on)?"
        r"\s+\d{4}-\d{2}-\d{2}\)?\.?$",
        "", note.strip(), flags=re.IGNORECASE,
    ).rstrip(" ,;")
    if re.search(builder.ECFR_FETCH_NOTE, note, re.IGNORECASE):
        note = without_display_notes(note)
    note = re.sub(r"(?:[,;]\s*|\s+|^)\(?(?:as read )?on (?:the )?access date\)?\.?$",
                  "", note, flags=re.IGNORECASE).rstrip(" ,;")
    if re.fullmatch(r"accessed live page\s*,\s*undated\.?", note, flags=re.IGNORECASE):
        return "live page, undated"
    if (note.lower() in {"web page", "current web page", "blog", "glossary"}
            or builder.VERSION_WORKING_NOTE.search(note)):
        return ""
    return note


def source_records(quotes: list[dict], existing_sources: set) -> list[dict]:
    by_url: dict[str, list[dict]] = {}
    for q in quotes:
        if q["verdict"] in ("verified", "corrected") and not builder.checked_passage(q):
            raise ValueError(f"{q['id']}: verified evidence needs an opened passage and an access date")
        usable = builder.checked_passage(q) or builder.opened_earlier(q) or q["verdict"] == "snippet"
        if usable and not _is_date(q["access_date"]):
            raise ValueError(f"{q['id']}: the source record needs a valid access date")
        if usable and q["url"] not in existing_sources:
            by_url.setdefault(q["url"], []).append(q)
    publisher_versions = {}
    for row in read(HERE / "publication-versions.csv"):
        url = row["url"]
        version = row["version"]
        if (url in publisher_versions or not version.strip() or builder.VERSION_WORKING_NOTE.search(version)
                or not row["publisher_evidence"].startswith(("https://", "http://"))
                or not _is_date(row["metadata_read_date"])):
            raise ValueError(f"{url}: invalid or duplicate publisher version record")
        publisher_versions[url] = version
    sources = []
    for url, rows in by_url.items():
        opened = [q for q in rows if builder.checked_passage(q) or builder.opened_earlier(q)]
        candidates = opened or rows
        best = max(candidates, key=lambda q: (
            q["access_date"], not builder.VERSION_WORKING_NOTE.search(q["version"]), len(q["title"]),
        ))
        dated_versions = [(publication_version(q["version"]), q) for q in candidates]
        derived, _ = max(dated_versions, key=lambda pair: (
            bool(pair[0]), pair[1]["access_date"], not builder.VERSION_WORKING_NOTE.search(pair[1]["version"]),
            len(pair[1]["title"]),
        ))
        version = publisher_versions.get(url) or derived or "Version not recorded"
        if builder.VERSION_WORKING_NOTE.search(version):
            raise ValueError(f"{url}: publisher version contains an access or working note")
        tier = min(TIER[q["tier"]] for q in rows)
        first = min((q["id"] for q in rows), key=id_order)
        sources.append({"key": "kpi-" + re.sub(r"[^a-z0-9]+", "-", first.lower()).strip("-"), "url": url,
                        "title": DOCUMENT_TITLES.get(url, best["title"]),
                        "publisher": publisher(best["publisher"]) or PUBLISHER_BY_HOST.get(
                            url.split("/")[2], ""), "version": version, "issued": "", "access_date": best["access_date"],
                        "tier": tier, "kind": KIND[tier]})
    sources.sort(key=lambda s: s["key"])
    if len({s["key"] for s in sources}) != len(sources):
        raise ValueError("two sources share a key")
    return sources


def prune() -> None:
    module = rdflib.Graph().parse(DSBP_ROOT / "ontology" / "kpi" / "kpi.ttl")
    cited = {str(o) for o in module.objects(None, DCTERMS.source)}
    sources = [s for s in read(HERE / "sources.csv") if s["url"] in cited]
    write(HERE / "sources.csv", SOURCE_COLUMNS, sources)
    print(f"{len(sources)} source records the module cites")


if __name__ == "__main__":
    if sys.argv[1] == "--prune":
        prune()
    else:
        main(Path(sys.argv[-1]), copy="--keep-inputs" not in sys.argv)
