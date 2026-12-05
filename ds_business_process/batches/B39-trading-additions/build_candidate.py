"""Batch B39: the trading additions and trims (C4), replayed on top of batch B56 (DSBP-DEC-0114).

The owner approved the balance sweep's ready processes on the decision card of 2026-12-02 02:19 UTC ("Add the 29
ready ones now") and its merges and lifts on the card of 02:20 UTC ("Merges and lifts; moves one by one"). This batch
is C4, the trading part, with the stand-in's rulings of decision pack 7 applied (DSBP-DEC-0104). It is kept as
declarative lists the script applies, so the integrator can re-chain it on another batch by changing one line:

* `merges.csv`: each removed process and the process that absorbs it (trims T1, T2, T4, T5, T7, T8, T9 and T11). A
  merge joins the same work split by a dimension (mode, commodity, period, direction or facet), decision pack 7's Q-B2
  rule, so the dimension's values are written into the survivor.
* `survivors.csv`: each survivor's new label, definition, scope note, primary purpose and primary output, which carry
  every removed process's downstream-specific content (the owner's fidelity rule of 02:21 UTC).
* `fidelity.csv`: each removed process's distinctive items (mode, commodity, rule, term, actor, trigger, output) and the
  exact words that must stand in a named field of its survivor. The script refuses a merge whose words are missing.
* `additions.csv`: the two new processes, G1 (Source and Contract Crude and Feedstock) and G2 (Manage Commodity Hedging
  Program), with the reserved neutral IDs DSBP-P-000760 and DSBP-P-000761, their sources (records the core already
  holds) and the 10-K passages quoted as examples, each read on sec.gov.
* `relabels.csv`: two labels changed (T10 under X-2, and the ledger process under T28 and H-5).
* `related.csv`: skos:related links between the trading and the customer credit and receipts processes (T28, decision
  pack 7's two linked credit trees) and between counterparty and customer records (T9).
* `source-records.csv` and `quotes.csv`: the Committee of Chief Risk Officers' governance and controls white paper (2002), new
  to the core, cited on the two survivors whose definitions had no complete public source (the risk close and the
  compliance monitoring), with the passages read on sec.gov.
* `text-edits.csv`: exact sentence edits to other processes, each refused when its old text is not in the field once.

The script expands inherited compact references against the predecessor IDs. It redirects active references to the
surviving processes and writes them with stable process IDs. It checks the required source phrases again after
normalization. Editorial notes and change notes retain their historical citations.

A removed process leaves the core. Its labels become the survivor's alternative labels, its sources, key inputs,
cadences and examples join the survivor's, its editorial notes are kept on the survivor with a prefix naming it, and a
triple elsewhere that points at it points at the survivor. Its migration-map row turns excluded, with no new IRI and a
note naming the survivor; the survivor's row turns modified, and a relabeled process's row relabeled.

The script refuses an unknown or removed survivor, a removed process with children, a process removed twice, a new ID
outside the reserved range or already held, a new label another process holds, a source the core does not hold with an
access date, and a text edit whose old text is not in its field exactly once. Its test fails when a written file
differs by one byte from a fresh run (DSBP-DEC-0050).
"""
from __future__ import annotations

import csv
import importlib.util
import re
import sys
from pathlib import Path

import rdflib
from rdflib import Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "validation"))
import dsbp_checks as d  # noqa: E402

DECISION = "DSBP-DEC-0114"
BATCH = "B39"
RESERVED = range(760, 770)  # the integrator's range for C4 (2026-12-02 02:27 UTC)
CHANGE_NOTE = f"Revised by batch {BATCH} under {DECISION}."
ADDED_NOTE = f"Added by batch {BATCH} under {DECISION}."
CODE = re.compile(r"CM-\d+(?:-\d+)*")
# The fields that carry the work, which a merge re-points. Editorial and change notes are history and stay as written.
TEXT_FIELDS = (SKOS.definition, SKOS.scopeNote, d.DSBP.keyInputFlow, d.DSBP.primaryOutputFlow, d.DSBP.primaryPurpose)
FIELDS = {"definition": SKOS.definition, "scopeNote": SKOS.scopeNote, "altLabel": SKOS.altLabel,
          "prefLabel": SKOS.prefLabel, "primaryPurpose": d.DSBP.primaryPurpose,
          "primaryOutputFlow": d.DSBP.primaryOutputFlow, "keyInputFlow": d.DSBP.keyInputFlow}
# What a removed process hands to its survivor as it is (besides its labels and editorial notes).
CARRIED = (DCTERMS.source, d.DSBP.keyInputFlow, d.DSBP.cadence, SKOS.example)
# Its history, kept on the survivor with a prefix that names it.
HISTORY = (SKOS.editorialNote, DCTERMS.provenance)


def _load(name: str, folder: str):
    """A batch's script, loaded by path, since every batch names its script build_candidate.py."""
    spec = importlib.util.spec_from_file_location(name, HERE.parent / folder / "build_candidate.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PREVIOUS = _load("b56_build_candidate", "B56-core-review-corrections")
DOMAIN_EVIDENCE = _load("b64_core_domain_evidence", "B64-core-domain-evidence")
BASELINE_SUPPORT = _load("b28_build_candidate", "B28-code-list-notations")
MAP_COLUMNS = BASELINE_SUPPORT.MAP_COLUMNS
B5 = BASELINE_SUPPORT.B27.B24.B5


def before():
    graph, approved, processes, facts, removals, terms, sources = PREVIOUS.build()
    return graph, processes, approved, terms, sources, facts, removals, []


def _rows(name: str) -> list[dict]:
    with (HERE / name).open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def node(ident: str) -> URIRef:
    return URIRef(f"{d.NEW_PROC}DSBP-P-{ident}")


def _one(g: rdflib.Graph, s, p) -> Literal:
    vals = list(g.objects(s, p))
    if len(vals) != 1:
        raise ValueError(f"{d.local_id(str(s))}: {len(vals)} values of {p}; expected one")
    return vals[0]


def _set(g: rdflib.Graph, s, p, text: str) -> None:
    g.remove((s, p, None))
    g.add((s, p, Literal(text, lang="en")))


def codes(rows: list[dict]) -> dict[str, str]:
    """Neutral ID (`000310`) -> its 1.2 code (`CM-1-2-4-1-12`), from the migration map."""
    out = {}
    for r in rows:
        if r.get("new_iri"):
            out[d.local_id(r["new_iri"])[len("DSBP-P-"):]] = d.local_id(r["baseline_iri"])
    return out


def read_merges() -> list[dict]:
    merges = _rows("merges.csv")
    removed = [m["removed"] for m in merges]
    if len(removed) != len(set(removed)):
        raise ValueError("a process is removed twice")
    if set(removed) & {m["survivor"] for m in merges}:
        raise ValueError("a removed process is also a survivor")
    return merges


def check_fidelity(g: rdflib.Graph, merges: list[dict], fidelity: list[dict], reference_targets=None) -> None:
    """Refuses a merge whose removed process has no fidelity rows, or whose listed words are not in the survivor's
    named field (the owner's rule: the merge does not happen)."""
    survivor = {m["removed"]: m["survivor"] for m in merges}
    listed = {f["removed"] for f in fidelity}
    missing = sorted(set(survivor) - listed)
    if missing:
        raise ValueError(f"{', '.join(missing)}: a removed process with no fidelity rows")
    for f in fidelity:
        if f["removed"] not in survivor:
            raise ValueError(f"{f['removed']}: a fidelity row for a process this batch does not remove")
        s = node(survivor[f["removed"]])
        text = " ".join(str(o) for o in g.objects(s, FIELDS[f["survivor_field"]]))
        words = f["words"]
        if reference_targets is not None:
            words = PREVIOUS.translate_references(words, reference_targets)
        if words.casefold() not in text.casefold():
            raise ValueError(f"{f['removed']}: {f['words']!r} is not in {d.local_id(str(s))}'s {f['survivor_field']}")


def merge(g: rdflib.Graph, merges: list[dict], survivors: list[dict], label_of: dict[str, str]) -> None:
    procs = d.processes(g)
    by_id = {s["id"]: s for s in survivors}
    if set(by_id) != {m["survivor"] for m in merges}:
        raise ValueError("survivors.csv does not list exactly the merges' survivors")
    for m in merges:
        old, new = node(m["removed"]), node(m["survivor"])
        if old not in procs or new not in procs:
            raise ValueError(f"{m['removed']} -> {m['survivor']}: not both processes of the core")
        kids = list(g.subjects(SKOS.broader, old))
        if kids:
            raise ValueError(f"{m['removed']}: has {len(kids)} children; a merge removes leaf processes only")
        for lab in [*g.objects(old, SKOS.prefLabel), *g.objects(old, SKOS.altLabel)]:
            g.add((new, SKOS.altLabel, lab))
        for p in CARRIED:
            for o in g.objects(old, p):
                g.add((new, p, o))
        for p in HISTORY:
            for note in g.objects(old, p):
                g.add((new, p, Literal(
                    f"Merged from DSBP-P-{m['removed']} ({label_of[m['removed']]}), batch {BATCH}: {note}", lang="en")))
        for s, p in list(g.subject_predicates(old)):
            g.remove((s, p, old))
            if s not in (old, new):
                g.add((s, p, new))
        g.remove((old, None, None))
    for s in survivors:
        n = node(s["id"])
        before = str(_one(g, n, SKOS.prefLabel))
        if s["label"] != before:
            g.add((n, d.DSBP.priorPreferredLabel, Literal(before, lang="en")))
            g.remove((n, SKOS.altLabel, Literal(s["label"], lang="en")))
            _set(g, n, SKOS.prefLabel, s["label"])
        _set(g, n, SKOS.definition, s["definition"])
        _set(g, n, SKOS.scopeNote, s["scope_note"])
        _set(g, n, d.DSBP.primaryPurpose, s["primary_purpose"])
        _set(g, n, d.DSBP.primaryOutputFlow, s["primary_output"])


def relabel(g: rdflib.Graph, relabels: list[dict]) -> None:
    for r in relabels:
        n = node(r["id"])
        before = str(_one(g, n, SKOS.prefLabel))
        g.add((n, d.DSBP.priorPreferredLabel, Literal(before, lang="en")))
        _set(g, n, SKOS.prefLabel, r["label"])


def add(g: rdflib.Graph, additions: list[dict]) -> None:
    procs = d.processes(g)
    labels = {str(g.value(s, SKOS.prefLabel)).casefold() for s in procs}
    for a in additions:
        n, parent = node(a["id"]), node(a["parent"])
        if int(a["id"]) not in RESERVED:
            raise ValueError(f"{a['id']}: outside this batch's reserved range")
        if (n, None, None) in g:
            raise ValueError(f"{a['id']}: already in the core")
        if parent not in procs:
            raise ValueError(f"{a['key']}: its parent {a['parent']} is not a process of the core")
        if a["label"].casefold() in labels:
            raise ValueError(f"{a['key']}: the label {a['label']!r} is already a process's label")
        labels.add(a["label"].casefold())
        for src in a["sources"].split("|"):
            if g.value(URIRef(src), d.DSBP.accessDate) is None:
                raise ValueError(f"{a['key']}: {src} is not a source record of the core with an access date")
            g.add((n, DCTERMS.source, URIRef(src)))
        g.add((n, RDF.type, SKOS.Concept))
        g.add((n, SKOS.prefLabel, Literal(a["label"], lang="en")))
        g.add((n, SKOS.definition, Literal(a["definition"], lang="en")))
        g.add((n, SKOS.scopeNote, Literal(a["scope_note"], lang="en")))
        g.add((n, SKOS.notation, Literal(f"DSBP-P-{a['id']}")))
        g.add((n, d.DSBP.taxonomyLevel, Literal(d.level(g, parent) + 1)))
        g.add((n, SKOS.broader, parent))
        g.add((n, SKOS.inScheme, g.value(parent, SKOS.inScheme)))
        g.add((n, SKOS.changeNote, Literal(ADDED_NOTE, lang="en")))
        g.add((n, d.DSBP.primaryPurpose, Literal(a["primary_purpose"], lang="en")))
        g.add((n, d.DSBP.primaryOutputFlow, Literal(a["primary_output"], lang="en")))
        for x in a["key_inputs"].split("|"):
            g.add((n, d.DSBP.keyInputFlow, Literal(x, lang="en")))
        for ex in a["examples"].split(" || "):
            g.add((n, SKOS.example, Literal(ex, lang="en")))
        g.add((n, d.DSBP.businessDomain, d.DSBP[f"business-domain/{a['business_domain']}"]))
        g.add((n, d.DSBP.conceptKind, d.DSBP["concept-kind/process"]))
        g.add((n, d.DSBP.responsibleDomain, g.value(parent, d.DSBP.responsibleDomain)))


def cite(g: rdflib.Graph, quotes: list[dict]) -> set[str]:
    """Cites each source of `source-records.csv` on the processes whose passages `quotes.csv` holds, with the record batch B5's
    script writes. Refuses a source the core already holds, a quote of an unknown source, and a source no quote uses."""
    sources = B5.read_sources(HERE / "source-records.csv")
    used = {q["source"] for q in quotes}
    if used ^ set(sources):
        raise ValueError(f"{', '.join(sorted(used ^ set(sources)))}: a source with no quote or a quote with no source")
    out = set()
    for key, src in sources.items():
        if (URIRef(src["url"]), None, None) in g:
            raise ValueError(f"{key}: {src['url']} is already in the core; cite it as it is")
    for q in quotes:
        if not q["quote"].strip():
            raise ValueError(f"{q['process']}: a quote row with no passage")
        out.add(B5.cite(g, node(q["process"]), sources[q["source"]]))
    return out


def relate(g: rdflib.Graph, related: list[dict]) -> None:
    procs = d.processes(g)
    for r in related:
        a, b = node(r["a"]), node(r["b"])
        if a not in procs or b not in procs:
            raise ValueError(f"{r['a']} - {r['b']}: not both processes of the core")
        g.add((a, SKOS.related, b))
        g.add((b, SKOS.related, a))


def edit(g: rdflib.Graph, edits: list[dict]) -> None:
    for e in edits:
        n, p = node(e["id"]), FIELDS[e["field"]]
        hits = [o for o in g.objects(n, p) if str(o).count(e["old"]) == 1]
        if len(hits) != 1 or sum(str(o).count(e["old"]) for o in g.objects(n, p)) != 1:
            raise ValueError(f"{e['id']} {e['field']}: the old text is not in the field exactly once")
        g.remove((n, p, hits[0]))
        g.add((n, p, Literal(str(hits[0]).replace(e["old"], e["new"]), lang=hits[0].language)))


def collapse(text: str, phrase: str) -> str:
    """A survivor named twice or more in one list, as "X, X and X", becomes one X."""
    q = re.escape(phrase)
    return re.sub(rf"{q}(?:(?:, | and |, and | or |, or |; |/){q})+", phrase, text)


def dotted(code: str) -> str:
    """`CM-1-2-4-1-12` as 1.2's documents write it, `CM 1.2.4.1.12`."""
    return "CM " + code[len("CM-"):].replace("-", ".")


SHORTHAND = re.compile(r"(CM-\d+(?:-\d+)*)((?:/-\d+)+)")


def shorthand(text: str, to: dict[str, str]) -> str:
    """A run such as `CM-1-2-4-1-12/-13/-4` names `CM-1-2-4-1-12`, `-13` and `-4` of the same parent. Each removed code
    is re-pointed, repeats are dropped, and the run is written again in the same short form."""
    def fix(m: re.Match) -> str:
        parent = m.group(1).rsplit("-", 1)[0]
        full = [m.group(1)] + [f"{parent}{x}" for x in m.group(2).split("/")[1:]]
        out = []
        for c in (to.get(c, c) for c in full):
            if c not in out:
                out.append(c)
        if out == full:
            return m.group(0)
        if all(c.rsplit("-", 1)[0] == parent for c in out):
            return out[0] + "".join("/-" + c.rsplit("-", 1)[1] for c in out[1:])
        return ", ".join(out)
    return SHORTHAND.sub(fix, text)


def repoint(g: rdflib.Graph, merges: list[dict], renamed: dict[str, tuple[str, str]], code_of: dict[str, str],
            label_of: dict[str, str], skip: dict[URIRef, tuple]) -> list[str]:
    """Re-point process references in active prose, including neutral IDs introduced by B56.
    The skip map identifies fields with complete replacement text from this batch."""
    final = {i: after for i, (_, after) in renamed.items()}
    to = {code_of[m["removed"]]: code_of[m["survivor"]] for m in merges}
    pairs = [(label_of[m["removed"]], code_of[m["removed"]], final.get(m["survivor"], label_of[m["survivor"]]),
              code_of[m["survivor"]]) for m in merges]
    pairs += [(before, code_of[i], after, code_of[i]) for i, (before, after) in renamed.items()]
    swaps = []  # (old phrase, new phrase), the longest first
    for old_label, old_code, new_label, new_code in pairs:
        swaps += [(f"{old_label} ({old_code}", f"{new_label} ({new_code}"),
                  (f"{old_label} ({dotted(old_code)}", f"{new_label} ({dotted(new_code)}"),
                  (f"{old_label}, {old_code}", f"{new_label}, {new_code}"),
                  (f"{dotted(old_code)} {old_label}", f"{dotted(new_code)} {new_label}"),
                  (f"({old_label})", f"({new_label})")]
    neutral = {m["removed"]: m["survivor"] for m in merges}
    for old_id in sorted(renamed.keys() | neutral.keys()):
        new_id = neutral.get(old_id, old_id)
        old_ref, new_ref = f"DSBP-P-{old_id}", f"DSBP-P-{new_id}"
        old_label, new_label = label_of[old_id], final.get(new_id, label_of[new_id])
        swaps.extend(((f"{old_label} ({old_ref}", f"{new_label} ({new_ref}"),
                      (f"{old_label}, {old_ref}", f"{new_label}, {new_ref}"),
                      (f"{old_ref} {old_label}", f"{new_ref} {new_label}")))
    swaps.sort(key=lambda x: -len(x[0]))
    bare = [(re.compile(rf"(?<![-\d]){re.escape(a)}(?![-\d])"), b) for a, b in to.items()]
    bare += [(re.compile(rf"{re.escape(dotted(a))}(?!\d|\.\d)"), dotted(b)) for a, b in to.items()]
    bare += [(re.compile(rf"(?<![\w-])DSBP-P-{a}(?![\w-])"), f"DSBP-P-{b}") for a, b in neutral.items()]
    kept = {m["survivor"] for m in merges}
    phrases = {code_of[i] for i in kept} | {dotted(code_of[i]) for i in kept} | {f"DSBP-P-{i}" for i in kept}
    phrases |= {f"{final.get(i, label_of[i])} ({code_of[i]})" for i in kept}
    phrases |= {f"{dotted(code_of[i])} {final.get(i, label_of[i])}" for i in kept}
    phrases |= {f"{final.get(i, label_of[i])} (DSBP-P-{i})" for i in kept}
    phrases |= {f"DSBP-P-{i} {final.get(i, label_of[i])}" for i in kept}
    phrases = sorted(phrases, key=lambda phrase: (-len(phrase), phrase))
    changed = []
    for s in sorted(d.processes(g), key=str):
        for p in (f for f in TEXT_FIELDS if f not in skip.get(s, ())):
            for o in list(g.objects(s, p)):
                text = shorthand(str(o), to)
                for a, b in swaps:
                    text = text.replace(a, b)
                for rx, code in bare:
                    text = rx.sub(code, text)
                if p == d.DSBP.keyInputFlow and s in skip:  # a survivor's own code: the hand-off is now inside it
                    own = re.escape(code_of[d.local_id(str(s))[len("DSBP-P-"):]])
                    text = re.sub(rf" \({own}\)|{own}, |, {own}(?![-\d])", "", text)
                if text == str(o):
                    continue
                for ph in phrases:
                    text = collapse(text, ph)
                g.remove((s, p, o))
                g.add((s, p, Literal(text, lang=o.language, datatype=o.datatype)))
                ident = d.local_id(str(s))[len("DSBP-P-"):]
                if ident not in changed:
                    changed.append(ident)
    return changed


def tidy(g: rdflib.Graph, rows: list[dict], survivors: set[str]) -> None:
    """Drops a survivor's key input that, after the merge, is its own output or repeats another of its inputs. Refuses
    a row for a process that is not a survivor and a value the survivor does not hold."""
    for r in rows:
        if r["id"] not in survivors:
            raise ValueError(f"{r['id']}: input-tidy.csv names a process that is not a survivor")
        lit = Literal(r["input"], lang="en")
        if (node(r["id"]), d.DSBP.keyInputFlow, lit) not in g:
            raise ValueError(f"{r['id']}: no key input {r['input']!r} to drop")
        g.remove((node(r["id"]), d.DSBP.keyInputFlow, lit))


def update_map(rows: list[dict], merges: list[dict], survivors: list[dict], relabels: list[dict],
               label_of: dict[str, str]) -> list[dict]:
    rows = [dict(r) for r in rows]
    by_new = {d.local_id(r["new_iri"])[len("DSBP-P-"):]: r for r in rows if r.get("new_iri")}
    new_label = {s["id"]: s["label"] for s in survivors}
    for m in merges:
        r = by_new[m["removed"]]
        r["note"] = (f"{r['note']}; merged into DSBP-P-{m['survivor']} ({new_label[m['survivor']]}) by batch {BATCH} "
                     f"under {DECISION}, trim {m['trim']}")
        r["new_iri"], r["status"] = "", "excluded"
    for s in survivors:
        r = by_new[s["id"]]
        absorbed = ", ".join(f"DSBP-P-{m['removed']}" for m in merges if m["survivor"] == s["id"])
        r["note"] = f"{r['note']}; absorbs {absorbed} by batch {BATCH} under {DECISION}, trim {s['trim']}"
        r["status"] = "modified"
    for x in relabels:
        r = by_new[x["id"]]
        r["note"] = f"{r['note']}; relabeled from {label_of[x['id']]} by batch {BATCH} under {DECISION}"
        if r["status"] == "retained":
            r["status"] = "relabeled"
    return rows


NEUTRAL_SHORT_RUN = re.compile(r"\b(DSBP-P-\d{6})((?:/\d+)+)\b")
NEUTRAL_SHORT_RANGE = re.compile(r"\b(DSBP-P-\d{6})(?: through |\.\.)-(\d+)\b")
LEGACY_SHORT_RUN = re.compile(r"\b(CM-\d+(?:-\d+)*)((?:/\d+)+)\b")
LEGACY_SHORT_RANGE = re.compile(r"\b(CM-\d+(?:-\d+)*)(?: through |\.\.)-(\d+)\b")


def expand_compact_references(graph, code_of):
    """Expand references against their original stems before merges redirect individual IDs."""
    codes_by_id = {f"DSBP-P-{ident}": code for ident, code in code_of.items()}
    ids_by_code = {code: ident for ident, code in codes_by_id.items()}

    def resolve_run(code, suffixes):
        stem = code.rsplit("-", 1)[0]
        return ", ".join([ids_by_code[code], *(ids_by_code[f"{stem}-{suffix}"] for suffix in suffixes.split("/")[1:])])

    def resolve_range(code, last):
        stem, first = code.rsplit("-", 1)
        if int(last) < int(first):
            raise ValueError(f"Invalid predecessor reference range: {code} through -{last}")
        return ", ".join(ids_by_code[f"{stem}-{number}"] for number in range(int(first), int(last) + 1))

    changed = set()
    for predicate in TEXT_FIELDS:
        for subject, literal in list(graph.subject_objects(predicate)):
            updated = NEUTRAL_SHORT_RUN.sub(lambda m: resolve_run(codes_by_id[m[1]], m[2]), str(literal))
            updated = LEGACY_SHORT_RUN.sub(lambda m: resolve_run(m[1], m[2]), updated)
            updated = NEUTRAL_SHORT_RANGE.sub(lambda m: resolve_range(codes_by_id[m[1]], m[2]), updated)
            updated = LEGACY_SHORT_RANGE.sub(lambda m: resolve_range(m[1], m[2]), updated)
            if updated != str(literal):
                graph.remove((subject, predicate, literal))
                graph.add((subject, predicate, Literal(updated, lang=literal.language, datatype=literal.datatype)))
                changed.add(d.local_id(str(subject)))
    return changed



def apply(g: rdflib.Graph, rows: list[dict]) -> tuple[list[dict], set[str], list[str]]:
    """Applies the batch to g in place. Returns the new migration map, what check V3 must approve, and the neutral IDs
    of the processes whose active references changed."""
    merges, survivors = read_merges(), _rows("survivors.csv")
    relabels, additions = _rows("relabels.csv"), _rows("additions.csv")
    related, edits, fidelity = _rows("related.csv"), _rows("text-edits.csv"), _rows("fidelity.csv")
    code_of = codes(rows)
    label_of = {d.local_id(str(s))[len("DSBP-P-"):]: str(g.value(s, SKOS.prefLabel)) for s in d.processes(g)}
    renamed = {s["id"]: (label_of[s["id"]], s["label"]) for s in survivors if s["label"] != label_of[s["id"]]}
    renamed |= {r["id"]: (label_of[r["id"]], r["label"]) for r in relabels}
    edit(g, edits)
    merge(g, merges, survivors, label_of)
    check_fidelity(g, merges, fidelity)
    relabel(g, relabels)
    add(g, additions)
    relate(g, related)
    cited = cite(g, _rows("quotes.csv"))
    written = (SKOS.definition, SKOS.scopeNote, d.DSBP.primaryPurpose, d.DSBP.primaryOutputFlow)
    skip = {node(s["id"]): written for s in survivors} | {node(a["id"]): TEXT_FIELDS for a in additions}
    expanded = expand_compact_references(g, code_of)
    changed = repoint(g, merges, renamed, code_of, label_of, skip)
    tidy(g, _rows("input-tidy.csv"), {m["survivor"] for m in merges})
    successor = {str(node(m["removed"])): str(node(m["survivor"])) for m in merges}
    text_rows = [{**row, "new_iri": successor.get(row["new_iri"], row["new_iri"])} for row in rows]
    targets = PREVIOUS.current_reference_targets(text_rows)
    normalized = PREVIOUS.update_current_references(g, text_rows, predicates=TEXT_FIELDS)
    normalized |= expanded
    check_fidelity(g, merges, fidelity, targets)
    active_ids = {d.local_id(str(subject)) for subject in d.processes(g)}
    preexisting_ids = active_ids - {f"DSBP-P-{addition['id']}" for addition in additions}
    changed = sorted(set(changed) | {ident.removeprefix("DSBP-P-") for ident in normalized & preexisting_ids})
    for ident in sorted({s["id"] for s in survivors} | {r["id"] for r in relabels} | {e["id"] for e in edits}
                        | set(changed) | {x for r in related for x in (r["a"], r["b"])}):
        n = node(ident)
        if (n, SKOS.changeNote, Literal(CHANGE_NOTE, lang="en")) not in g:
            g.add((n, SKOS.changeNote, Literal(CHANGE_NOTE, lang="en")))
    approved = {f"DSBP-P-{i}" for i in ({s["id"] for s in survivors} | {r["id"] for r in relabels}
                                        | {e["id"] for e in edits} | set(changed) | {a["id"] for a in additions}
                                        | {x for r in related for x in (r["a"], r["b"])})}
    approved |= {code_of[m["removed"]] for m in merges} | cited
    return update_map(rows, merges, survivors, relabels, label_of), approved, changed


def build() -> tuple:
    """B56's core with this batch applied, with its term, source and fact maps and removals list; the migration map and
    approved list with this batch's rows; and the IDs whose active references changed."""
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = before()
    rows, added, changed = apply(g, rows)
    DOMAIN_EVIDENCE.enrich(g)
    return g, rows, approved | added, term_rows, source_rows, fact_rows, removals, changed


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--out", type=Path, required=True, help="where to write the working core (Turtle)")
    ap.add_argument("--map-out", type=Path, required=True, help="where to write the migration map (CSV)")
    ap.add_argument("--approved-out", type=Path, required=True, help="where to write the approved list for check V3")
    ap.add_argument("--term-map-out", type=Path, required=True, help="where to write the module terms' map (CSV)")
    ap.add_argument("--source-map-out", type=Path, required=True, help="where to write the source records' map (CSV)")
    ap.add_argument("--fact-map-out", type=Path, required=True, help="where to write the facts' map (CSV)")
    ap.add_argument("--removals-out", type=Path, required=True, help="where to write the removals for check V7")
    a = ap.parse_args()
    g, rows, approved, term_rows, source_rows, fact_rows, removals, _ = build()
    g.serialize(a.out, format="turtle")
    for path, data in ((a.map_out, rows), (a.term_map_out, term_rows), (a.source_map_out, source_rows),
                       (a.fact_map_out, fact_rows)):
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.DictWriter(fh, fieldnames=MAP_COLUMNS, lineterminator="\n")
            w.writeheader()
            w.writerows(data)
    a.approved_out.write_text("".join(f"{x}\n" for x in sorted(approved)), encoding="utf-8", newline="\n")
    a.removals_out.write_text(
        f"# Direct triples absent from the candidate, including the held card relationship ({PREVIOUS.DECISION}).\n"
        + "".join(f"{entry}\n" for entry in removals), encoding="utf-8", newline="\n")
