"""Verify the Office Lane decision and exact structural replay."""

from pathlib import Path

from rdflib import Graph, Literal, Namespace, URIRef
from rdflib.namespace import DCTERMS, SKOS

from ds_business_process.validation.dsbp_checks import require_public_bibliography
from ds_business_process.validation.replay_structural_annotations import predecessor_outputs, replay


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[1]
DSBP = Namespace("https://w3id.org/ds-bp/ontology/")
FERC = URIRef("https://www.ferc.gov/sites/default/files/2020-05/tradecompliancewhitepaper_1.pdf")
TRAFIGURA = URIRef("https://www.trafigura.com/media/4a5oa3jn/trafigura-emtn-base-prospectus-2025-final.pdf")


def test_exact_office_lane_scope_and_unchanged_assignments():
    outputs, paths = predecessor_outputs("lane")
    before = replay("lane", outputs, paths, through="B193-lane-kpi-evidence")
    current = replay("lane", outputs, paths)
    for path, data in current.items():
        assert (PROJECT / path).read_bytes() == data, path

    module = paths["module"].relative_to(PROJECT)
    # Later batches change the module again (B269 under DSBP-DEC-0427), so the decision is read at this batch.
    reviewed = replay("lane", outputs, paths, through=HERE.name)
    old = Graph().parse(data=before[module], format="turtle")
    new = Graph().parse(data=reviewed[module], format="turtle")
    term = DSBP.OfficeLane
    scheme = DSBP.OfficeLanes
    header = DSBP["modules/lane"]
    approved_text = {
        (term, SKOS.definition): "A process category that groups trading work by function in the reference process map.",
        (scheme, SKOS.definition): "A code list for classifying trading processes as front office, middle office, back office or operations.",
        (scheme, SKOS.scopeNote): "The four labels describe this reference process map. Organizations can assign the same functions to different teams. The lane concepts can overlap.",
    }
    for (subject, predicate), text in approved_text.items():
        assert new.value(subject, predicate, any=False) == Literal(text, lang="en")
        old.remove((subject, predicate, None))
        new.remove((subject, predicate, None))

    old_description = str(old.value(header, DCTERMS.description, any=False))
    prefix = "A code list of four functional lanes and the Core processes assigned to them in the reference process map."
    assert new.value(header, DCTERMS.description, any=False) == Literal(
        prefix + old_description[old_description.index(". ") + 1:], lang="en",
    )
    old.remove((header, DCTERMS.description, None))
    new.remove((header, DCTERMS.description, None))

    for subject in (term, scheme):
        assert set(new.objects(subject, DCTERMS.source)) - set(old.objects(subject, DCTERMS.source)) == {FERC, TRAFIGURA}
        new.remove((subject, DCTERMS.source, FERC))
        new.remove((subject, DCTERMS.source, TRAFIGURA))
    require_public_bibliography(new, FERC)
    new.remove((FERC, None, None))
    assert len(set(new.subject_objects(DSBP.officeLane))) == 7
    assert len(set(new.objects(scheme, SKOS.hasTopConcept))) == 4
    assert len(set(new.subjects(SKOS.topConceptOf, scheme))) == 4
    assert set(old) == set(new)
