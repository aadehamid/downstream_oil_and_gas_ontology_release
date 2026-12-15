"""Run the Core release checks against a verified package snapshot."""

from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory

from rdflib import Graph, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS

if __package__:
    from . import core_iof, kpi_kpionto, kpi_qudt, migration_map, party_fibo
else:
    import core_iof
    import kpi_kpionto
    import kpi_qudt
    import migration_map
    import party_fibo

PROJECT = Path(__file__).resolve().parents[1]
ARCHIVE_MAP = PROJECT / "batches/B88-source-tier-replay/source-identity-dispositions.csv"


def archived_stubs(rows, fact_rows, baseline, authoring, *, allow_unreferenced_stubs=False):
    """Allow only approved removals of unused title-and-type bibliography stubs."""
    approved = set()
    excluded_sequences = {URIRef(row["baseline_iri"]) for row in fact_rows
                          if row["status"] == "excluded" and not row["new_iri"]
                          and "/sequence/" in row["baseline_iri"]}
    for row in rows:
        if row["status"] != "archived" or row["basis"] != "DSBP-DEC-0093" or row["new_iri"]:
            continue
        iri = URIRef(row["baseline_iri"])
        previous = set(baseline.predicate_objects(iri))
        types = {o for p, o in previous if p == RDF.type}
        citations = set(baseline.subject_predicates(iri))
        current = set(authoring.predicate_objects(iri))
        unexpected = bool(current) and (not allow_unreferenced_stubs or current != previous)
        if (types != {DCTERMS.BibliographicResource} or not all(p in {RDF.type, DCTERMS.title} for p, _ in previous)
                or not citations or any(p != DCTERMS.source or source not in excluded_sequences for source, p in citations)
                or unexpected or (None, None, iri) in authoring):
            raise ValueError("An archived Core source is no longer an unused bibliography stub.")
        approved.add(str(iri))
    return approved


def prune_archived_stubs(rows, fact_rows, baseline, candidate):
    """Remove only unchanged, unreferenced stubs whose archive has been approved."""
    approved = archived_stubs(rows, fact_rows, baseline, candidate, allow_unreferenced_stubs=True)
    for source in approved:
        candidate.remove((URIRef(source), None, None))


def import_package_tools():
    paths = [str(PROJECT / "batches" / name) for name in ("B66-release-file-map", "B72-release-package-inputs")]
    sys.path[:0] = paths
    try:
        import build_files_map
        import replay_questions
    finally:
        del sys.path[:len(paths)]
    return build_files_map, replay_questions


def clean_selection(audit, repo):
    head = audit.baseline_git(repo, "rev-parse", "--verify", "HEAD").decode().strip()
    status = audit.baseline_git(repo, "status", "--porcelain", "--untracked-files=all", "--",
                                "ds_business_process", "skills", "business_architecture")
    if status:
        raise ValueError("Use a clean source checkout for packaged Core checks.")
    return head


def fibo_mapping_findings(bundle, selection, verifier, publisher_file):
    """Check the packaged FIBO mapping after the index and files are verified."""
    party_row, = [item for item in selection["inputs"] if item["module"] == "party"]
    party_path = party_row["path"]
    mapping_path = PurePosixPath(party_path).with_name(verifier.MAPPING_FILE)
    if not (bundle / mapping_path).is_file():
        return ["V2: the packaged Party module must carry the approved FIBO mapping table."]
    if publisher_file is None:
        return ["V2: supply --fibo-caa-source to verify the packaged Party mapping."]
    party = Graph().parse(data=verifier.read_package_file(bundle, party_path), format="turtle")
    findings = party_fibo.verify(
        verifier.read_package_file(bundle, mapping_path), party, verifier.read_operator_file(publisher_file)
    )
    paths = {item["path"] for item in selection["inputs"]}
    for records in selection["packageRecords"].values():
        paths.update(records[kind]["path"] for kind in ("catalog", "shapes"))
    for path in sorted(paths):
        graph = party if path == party_path else Graph().parse(
            data=verifier.read_package_file(bundle, path), format="turtle"
        )
        if party_fibo.contains_fibo_terms(graph):
            findings.append(f"V2: FIBO ClientsAndAccounts terms must stay outside release RDF: {path}.")
    return findings



def kpi_catalogue_findings(kpi, namespace):
    """Require the same measure identifiers in the class and each catalogue traversal."""
    scheme = namespace.Measures
    declared = set(kpi.subjects(RDF.type, namespace.MeasureDefinition))
    listings = {
        "skos:inScheme": set(kpi.subjects(SKOS.inScheme, scheme)),
        "skos:topConceptOf": set(kpi.subjects(SKOS.topConceptOf, scheme)),
        "skos:hasTopConcept": set(kpi.objects(scheme, SKOS.hasTopConcept)),
    }
    findings = []
    for predicate, listed in listings.items():
        for measure in sorted(declared - listed):
            findings.append(f"V2: KPI measure {measure} is missing from Measures via {predicate}.")
        for resource in sorted(listed - declared):
            findings.append(f"V2: Measures via {predicate} includes undeclared KPI measure {resource}.")
    return findings


def run(checks, release, index, *, preview, kpionto_source=None, fibo_caa_source=None, qudt_source_dir=None):
    audit, replay = import_package_tools()
    repo = PROJECT.parent
    commit = clean_selection(audit, repo)
    verifier = audit.package_index_builder()
    bundle = verifier.operator_directory(release)
    index_bytes = verifier.read_operator_file(index)
    receipt = audit.bundle_receipt(bundle)
    with TemporaryDirectory(prefix="dsbp-packaged-core-") as temporary:
        scratch = Path(temporary).resolve()
        if any(scratch.is_relative_to(root) for root in (repo, bundle)):
            raise ValueError("The validation snapshot must be outside the checkout and bundle.")
        copy = scratch / "release"
        shutil.copytree(bundle, copy, symlinks=True)
        if audit.bundle_receipt(copy) != receipt:
            raise ValueError("The package changed while preparing the validation snapshot.")
        selected_index = scratch / "selected-index.json"
        selected_index.write_bytes(index_bytes)
        selection = verifier.verify_index_bytes(copy, index_bytes, allow_preview=preview)
        if selection["commit"] != commit or set(selection["modules"]) != verifier.MODULES:
            raise ValueError("Use a complete package selection for this source commit.")
        audit.verify_package_artifacts(copy, selection, verifier)
        row, = [item for item in selection["inputs"] if item["module"] == "core"]
        candidate = Graph().parse(data=verifier.read_package_file(copy, row["path"]), format="turtle")
        mapping_path = str(PurePosixPath(row["path"]).with_name(verifier.MAPPING_FILE))
        mapping = verifier.read_package_file(copy, mapping_path)
        kpi_row, = [item for item in selection["inputs"] if item["module"] == "kpi"]
        kpi_graph = Graph().parse(data=verifier.read_package_file(copy, kpi_row["path"]), format="turtle")
        kpi_findings = kpi_catalogue_findings(kpi_graph, checks.DSBP)
        kpi_mapping_path = PurePosixPath(kpi_row["path"]).with_name(verifier.MAPPING_FILE)
        if not (copy / kpi_mapping_path).is_file():
            kpi_findings.append("V2: the packaged KPI module must carry the approved KPIOnto mapping table.")
        elif kpionto_source is None:
            kpi_findings.append("V2: supply --kpionto-source to verify the packaged KPI mapping.")
        else:
            kpi_table = verifier.read_package_file(copy, kpi_mapping_path)
            publisher = verifier.read_operator_file(kpionto_source)
            kpi_findings.extend(kpi_kpionto.verify(kpi_table, kpi_graph, publisher))
        fibo_findings = fibo_mapping_findings(copy, selection, verifier, fibo_caa_source)
        if qudt_source_dir is None:
            qudt_findings = ["V2: supply --qudt-source-dir to verify the packaged KPI unit links."]
        else:
            publisher = verifier.operator_directory(qudt_source_dir)
            qudt_findings = kpi_qudt.verify(
                kpi_graph,
                verifier.read_operator_file(publisher / "VOCAB_QUDT-UNITS-ALL.ttl"),
                verifier.read_operator_file(publisher / "SCHEMA_QUDT.ttl"),
            )
        shapes = copy / selection["packageRecords"]["core"]["shapes"]["path"]
        baseline = checks.load(checks.BASELINE_CORE)
        authoring = checks.load(checks.WORKING_CORE)
        # The maps and the approved and removal lists are in the migration map, which only the owner's copy has
        # (migration_map.py). Without it, V2 checks the packaged mappings only, and V3, V6 and V7 are left out.
        has_map = migration_map.present()
        if has_map:
            migration = migration_map.FOLDER
            rows = checks.read_map(migration / "core-process-map.csv")
            terms = checks.read_map(migration / "core-term-map.csv")
            sources = checks.read_map(migration / "core-source-map.csv")
            facts = checks.read_map(migration / "core-fact-map.csv")
            integration_row, = [item for item in selection["inputs"] if item["module"] == "integration"]
            integration = Graph().parse(
                data=verifier.read_package_file(copy, integration_row["path"]), format="turtle")
            integration_baseline = checks.load(checks.RELEASES / "integration/2.5.0/integration.ttl")
            integration_terms = checks.read_map(migration / "integration-term-dispositions.csv")
            approved = checks.read_approved(migration / "core-approved.txt") | archived_stubs(
                checks.read_map(ARCHIVE_MAP), facts, baseline, authoring)
            removals = checks.read_removals(migration / "core-removals.txt")
        else:
            print(f"V2: the map's part is left out, and V3, V6 and V7 are skipped: {migration_map.REASON}")

        def v2_map():
            if not has_map:
                return []
            return (checks.nothing_lost(baseline, rows, candidate)
                    + checks.terms_moved(baseline, terms, candidate)
                    + checks.sources_moved(baseline, sources, candidate)
                    + checks.facts_dispositioned(baseline, facts, candidate, rows)
                    + checks.integration_terms_moved(integration_baseline, integration_terms, integration))

        def v9():
            try:
                replay.run(copy, selected_index, preview=preview)
            except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
                return [str(error)]
            return []

        result = checks._run({
            "V1": checks.baseline_untouched,
            "V2": lambda: v2_map() + core_iof.verify(mapping, candidate) + kpi_findings + fibo_findings
                + qudt_findings,
            "V3": lambda: checks.only_approved_changed(
                baseline, authoring, rows, approved, frozenset({SKOS.notation})),
            "V4": lambda: checks.structure(candidate, shapes),
            "V5": lambda: checks.company_neutral(candidate),
            "V6": lambda: checks.evidence(baseline, candidate, rows),
            "V7": lambda: checks.relationships_kept(baseline, candidate, rows, removals),
            "V8": lambda: checks.logic(candidate),
            "V9": v9,
        }, [] if has_map else ["V3", "V6", "V7"])
        if (clean_selection(audit, repo) != commit or audit.bundle_receipt(copy) != receipt
                or selected_index.read_bytes() != index_bytes or audit.bundle_receipt(bundle) != receipt
                or verifier.read_operator_file(index) != index_bytes):
            raise ValueError("The source checkout or selected package changed during validation.")
        return result
