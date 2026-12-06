"""Apply organization settings to the choices from the selected packages."""

import json

from ds_business_process.intake.catalogue import ADDED, ADDED_MARK, SETTINGS_LISTS, CatalogueError

FILE = "pick-lists.json"
DEPRECATED_MARK = " (deprecated)"


def _named(items, name):
    """The entries the settings mean by a name: an id, the last part of an id, or a label. When no entry has the
    name, it is read as the ontology's own label of a deprecated term, which this build shows with a mark."""
    hits = [i for i in items if name in (i["id"], i["label"], i["id"].rstrip("/").rsplit("/", 1)[-1])]
    return hits or [i for i in items if i.get("preferred_name") == name or i["label"] == name + DEPRECATED_MARK]


def apply_settings(built, pick_lists):
    """Marks the built lists with the settings of [pick_list.<name>], in place, and returns `built`.

    `hide`, `keep_only` and `labels` name an entry by its label as the ontology gives it, by its id, or by the last
    part of its id. `hide_tiers` names the evidence tiers of the sources to hide. `labels` gives an entry the label
    the forms and the check show in place of the ontology's. The entry keeps its id, and its earlier label stays
    known under "was", so a workbook filled before the change still reads. Raises CatalogueError when a name matches no entry of its list, so a
    misspelt name cannot hide nothing unnoticed. An added entry that matches an entry of the ontology, by the
    entry's label of today, its ontology label or the last part of its id, becomes an alias of that entry and is
    not offered a second time. The entry stays hidden when `keep_only` or `hide_tiers` leaves it out. Raises too
    when an added entry matches several entries, or an entry that `hide` names. rules.py states how a stored
    value then finds its entry."""
    problems = []
    for name in SETTINGS_LISTS:
        change = pick_lists.get(name) or {}
        items = built["lists"][name]
        where = f"settings.toml, [pick_list.{name}]"

        def matched(key):
            wanted = list(change.get(key, []))
            found = {w: _named(items, w) for w in wanted}
            for w in wanted:
                if not found[w]:
                    problems.append(f"{where}: `{key}` names {w!r}, which is no entry of the list. Write the label as the list shows it, or the id.")
            return {i["id"] for hits in found.values() for i in hits}

        ontology_label = {i["id"]: i["label"] for i in items}
        hidden = matched("hide")
        named_hidden = set(hidden)       # the entries `hide` names itself
        if change.get("keep_only"):
            kept = matched("keep_only")
            hidden |= {i["id"] for i in items if i["id"] not in kept}
        tiers = set(change.get("hide_tiers", []))
        for tier in sorted(tiers - {i.get("tier") for i in items}):
            problems.append(f"{where}: `hide_tiers` names {tier!r}, which is no tier of a source in the list")
        hidden |= {i["id"] for i in items if i.get("tier") in tiers}
        for item in items:
            if item["id"] in hidden:
                item["hidden"] = True
        renamed = {}
        for wanted, label in (change.get("labels") or {}).items():
            hits = _named(items, wanted)
            if not hits:
                problems.append(f"{where}: `labels` names {wanted!r}, which is no entry of the list. Write the label as the ontology gives it, or the id.")
            for item in hits:
                renamed[item["id"]] = label.strip()
        for item in items:
            if item["id"] in renamed and renamed[item["id"]] != item["label"]:
                item["was"], item["label"] = sorted(set(item.get("was", [])) | {item["label"]}), renamed[item["id"]]
        shown = [i["label"].casefold() for i in items]
        for label in sorted({l for l in shown if shown.count(l) > 1}):
            problems.append(f"{where}: `labels` gives two entries the label {label!r}. Each entry needs a label of its own.")
        taken = set()
        for entry in change.get("add", []):
            key = entry["label"].strip().casefold()
            if key in taken:
                problems.append(f"{where}: two added entries have the label {entry['label']!r}")
                continue
            taken.add(key)
            # The ontology may have gained this entry since it was added: under the same label, under a label the
            # settings have since changed, or under the same short id.
            same = [i for i in items if not i.get("added") and (
                key in {n.strip().casefold() for n in [i["label"], ontology_label[i["id"]]]}
                or i["id"].rstrip("/").rsplit("/", 1)[-1] == entry["id"])]
            if len(same) > 1:
                problems.append(f"{where}: the added entry {entry['label']!r} matches {len(same)} entries of the list: "
                                + ", ".join(repr(i["label"]) for i in same) + ". Give it a label or an id that only one of them has, or remove it.")
            elif same and same[0]["id"] in named_hidden:
                problems.append(f"{where}: `hide` hides {same[0]['label']!r} and `add` adds it. Remove one of the two.")
            elif same:
                # Answers saved under the added id, or under its label, are read as the ontology's entry. The entry
                # keeps what the settings say of it otherwise: it stays hidden when keep_only does not name it.
                item = same[0]
                item["aliases"] = sorted(set(item.get("aliases", [])) | {ADDED + entry["id"]})
                if entry["label"].strip() != item["label"]:
                    item["was"] = sorted(set(item.get("was", [])) | {entry["label"].strip()})
            else:
                items.append({"id": ADDED + entry["id"], "label": entry["label"].strip() + ADDED_MARK, "added": True})
        built["lists"][name] = sorted(items, key=lambda item: (item["label"].casefold(), item["id"]))
    if problems:
        raise CatalogueError("\n".join(problems))
    return built


def dumps(data):
    """The file's text: sorted keys and one item per line, so two builds of the same packages are the same bytes."""
    return json.dumps(data, ensure_ascii=False, indent=1, sort_keys=True) + "\n"
