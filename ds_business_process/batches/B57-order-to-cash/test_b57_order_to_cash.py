"""Definition checks for the Order to Cash public-evidence rewrite."""
import csv
import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest
from rdflib import Graph, Literal, URIRef
from rdflib.namespace import DCTERMS, RDF, SKOS, XSD

HERE = Path(__file__).resolve().parent
DSBP_ROOT = HERE.parents[1]
MODULE = DSBP_ROOT / "ontology" / "value-stream" / "value-stream.ttl"
NS = "https://w3id.org/ds-bp/ontology/"

# These expectations are taken from the domain decision, independently of the build inputs.
ORDER_AND_FULFILMENT = [
    (
        "capability/otc-order-management",
        "Ability to capture and validate customer orders, manage changes and commercial release, coordinate "
        "fulfilment, track order status and forecasts, and manage returns when the applicable terms allow them.",
    ),
    (
        "stage/otc-order-fulfilment",
        "Manage customer orders from capture and acceptance through commercial release and coordination of "
        "fulfilment, including order changes, order status and forecasts, and any returns the terms provide for. "
        "The sequence describes the stream's arrangement. The applicable agreement and the seller's controls "
        "determine what applies to each order.",
    ),
    (
        "value-stream-process/otc-capture-validate-order",
        "Record a buyer's order and check whether it can be accepted under the applicable terms and controls.",
    ),
    (
        "value-stream-process/otc-allocate-release-order",
        "Apply any allocation that the applicable agreement or allocation program places on the order, and "
        "commercially release the quantities the seller will fulfil.",
    ),
    (
        "value-stream-process/otc-change-cancel-order",
        "Act on a buyer's request to change or cancel an existing order under the applicable agreement.",
    ),
    (
        "value-stream-process/otc-manage-fulfillment",
        "Coordinate fulfilment of accepted orders, and use despatch and receipt information to reconcile ordered, "
        "despatched and received quantities and identify shortages and rejected quantities. "
        "Physical execution belongs to its accountable processes.",
    ),
    (
        "value-stream-process/otc-manage-returns",
        "Where the sale terms allow returns, review requests, determine whether a return is authorized and "
        "coordinate the authorized return.",
    ),
    (
        "value-stream-process/otc-track-forecast-order",
        "Track order status, and maintain forecast quantities and timing for expected orders separately from "
        "firm ordered quantities and dates.",
    ),
]


MASTER_DATA_MANAGEMENT = [
    (
        "stage/otc-master-data",
        "Maintain the customer, price and discount, product, and tax reference data used in Order to Cash, and "
        "maintain the definitions of the workflows that support its transactions.",
    ),
    (
        "capability/otc-master-data-management",
        "Ability to maintain the customer, product, price and discount, and tax reference data that "
        "transactions use, and to maintain workflow definitions.",
    ),
    (
        "value-stream-process/otc-maintain-customer-master",
        "Create and update customer reference records that identify the customer and describe the party information "
        "used in commercial transactions.",
    ),
    (
        "value-stream-process/otc-maintain-price-discount-master",
        "Maintain the reference prices and discounts offered for products and the standing conditions under which "
        "they apply.",
    ),
    (
        "value-stream-process/otc-maintain-product-master",
        "Create and maintain the reference data used to identify and describe the products offered to customers.",
    ),
    (
        "value-stream-process/otc-maintain-tax-master",
        "Maintain the tax types, categories, rates and exemptions held as reference data for Order to Cash transactions.",
    ),
    (
        "value-stream-process/otc-maintain-workflows",
        "Maintain the definitions of the workflows that support Order to Cash transactions, including their activities, "
        "sequence and branching points.",
    ),
]

BILLING_AND_RECEIPT = [
    (
        "stage/otc-billing",
        "Prepare and issue invoices to customers, issue invoices for billing cases that need separate "
        "handling, record amounts due from self-billed invoices that customers issue on the seller's behalf, "
        "and apply the applicable tax determinations and record the resulting tax liabilities, where "
        "applicable.",
    ),
    (
        "capability/otc-billing",
        "Ability to prepare and issue invoices to customers, issue invoices for billing cases that need "
        "separate handling, record amounts due from self-billed invoices that customers issue on the seller's "
        "behalf, and apply the applicable tax determinations and record the resulting tax liabilities, where "
        "applicable.",
    ),
    (
        "value-stream-process/otc-accounting-self-billing",
        "Validate customer-issued billing documents against fulfilment evidence, governed prices and the terms "
        "of the applicable self-billing arrangement, and record the validated amounts under the applicable "
        "accounting rules.",
    ),
    (
        "value-stream-process/otc-create-distribute-bill",
        "Prepare the invoice to the customer and send it, using the billing basis and supporting information "
        "that apply to the transaction.",
    ),
    (
        "value-stream-process/otc-create-exception-invoice",
        "Issue the invoice or debit adjustment that an approved billing exception or correction calls for "
        "under the applicable billing rules.",
    ),
    (
        "value-stream-process/otc-determine-taxability",
        "Apply the applicable tax determinations and governed data to calculate and record the tax on invoiced "
        "supplies, including any tax liability the seller must record.",
    ),
    (
        "stage/otc-receipt",
        "Identify and record payments received from customers, receive payers' remittance advice, apply "
        "receipts to the receivables they pay, investigate receipts that cannot yet be applied, and compare "
        "payment and settlement records with transaction records.",
    ),
    (
        "capability/otc-cash-application",
        "Ability to identify and record payments received from customers, use payers' remittance advice to "
        "allocate them, apply receipts to receivables, investigate receipts that cannot yet be applied, and "
        "compare payment and settlement records with transaction records.",
    ),
    (
        "value-stream-process/otc-apply-receipts",
        "Match payments received from customers to the open receivables they pay and post each application to "
        "those receivables.",
    ),
    (
        "value-stream-process/otc-manage-unapplied-receipts",
        "Identify receipts, or parts of receipts, that cannot yet be applied, whether because the receipt "
        "cannot be identified or because it does not match an open receivable, investigate what they relate "
        "to, and determine where to apply them or how else to resolve them.",
    ),
    (
        "value-stream-process/otc-perform-reconciliations-settlements",
        "Compare payment and settlement records with recorded receipts and receivable transactions, "
        "investigate differences, and pass unresolved differences to the applicable process.",
    ),
    (
        "value-stream-process/otc-receive-payments",
        "Identify payments received from customers from evidence that the funds have been received, and record "
        "them so they can be applied to the appropriate receivables.",
    ),
    (
        "value-stream-process/otc-receive-remittance-advice",
        "Receive the payer's notice of a payment and capture the documents it references and the amounts it "
        "states as due and as to be remitted, for use in cash application. Receipt of the advice does not "
        "establish receipt of funds.",
    ),
]

COLLECTION = [
    (
        "stage/otc-collection",
        "Analyze the age of unpaid receivables, set attainable collection goals, follow up on overdue amounts, "
        "negotiate authorized settlements of undisputed amounts, and refer unpaid amounts for legal action "
        "where law and authority allow.",
    ),
    (
        "capability/otc-collections",
        "Ability to assess unpaid receivables by age, set attainable collection goals, follow up on overdue "
        "amounts, negotiate authorized settlements of undisputed balances, and refer unpaid amounts for legal "
        "action where law and authority allow. Disputed balances stay with their dispute owners.",
    ),
    (
        "value-stream-process/otc-analyze-ar-aging",
        "Classify open receivables by the length of time amounts have been due or past due, on a recorded age "
        "basis, and use the classification to monitor receivables and inform collection work.",
    ),
    (
        "value-stream-process/otc-establish-collection-targets",
        "Set attainable goals for collecting receivables, each stated against a chosen collection measure and "
        "period.",
    ),
    (
        "value-stream-process/otc-execute-collections",
        "Follow up with customers on overdue receivables and record the actions taken. Legal referral and "
        "legal execution are outside this process.",
    ),
    (
        "value-stream-process/otc-initiate-legal-action",
        "Refer unpaid receivables, under the applicable law and authority, to the party accountable for legal "
        "action. Conducting the legal action is outside this process.",
    ),
    (
        "value-stream-process/otc-negotiate-settlements",
        "Negotiate with the customer, under the applicable authority, terms that resolve an undisputed overdue "
        "receivable, and record any agreement reached. Settlement here means the agreed resolution of the "
        "obligation between the organization and the customer. Moving the payment and resolving disputed "
        "amounts are outside this process.",
    ),
]

DISPUTE_AND_CLOSE = [
    (
        "stage/otc-dispute",
        "Receive customer queries and claims, validate disputed amounts and deductions, coordinate authorized "
        "resolutions and instruct the related billing actions, and identify the causes of substantiated issues "
        "that require corrective action.",
    ),
    (
        "capability/otc-disputes",
        "Ability to investigate claims and deductions, coordinate authorized resolutions, instruct the related "
        "billing actions, and identify the causes of substantiated issues for corrective action.",
    ),
    (
        "value-stream-process/otc-create-credit-memo-chargeback",
        "Issue the credit memo required by an authorized resolution of a customer claim or deduction.",
    ),
    (
        "value-stream-process/otc-perform-appeasements",
        "Identify a request for a customer concession and route it to the authority that can consider it "
        "separately from adjudication of the billed amount.",
    ),
    (
        "value-stream-process/otc-receive-validate-queries",
        "Receive a customer query or claim, identify the transactions it concerns, and review the available "
        "information to determine whether it can proceed for resolution.",
    ),
    (
        "value-stream-process/otc-root-cause-action-plan",
        "Analyze the causes of substantiated issues and define corrective actions for the processes that can "
        "prevent recurrence.",
    ),
    (
        "value-stream-process/otc-validate-deductions",
        "Review an amount a customer has withheld from payment, assess its basis against the relevant "
        "documents and terms, and record the outcome for any required follow-up.",
    ),
    (
        "stage/otc-close",
        "Complete the period's receivables and revenue accounting, including estimating credit losses and "
        "reconciling the receivables subledger and indirect tax balances.",
    ),
    (
        "capability/otc-close",
        "Ability to complete period-end receivables and revenue accounting, assess credit losses, and "
        "reconcile the receivables subledger and indirect tax balances.",
    ),
    (
        "value-stream-process/otc-close-ar-sub-ledger",
        "Close receivables for the accounting period, reconcile the subledger to the general ledger, and "
        "resolve or document outstanding differences under the applicable procedures.",
    ),
    (
        "value-stream-process/otc-perform-revenue-accounting",
        "Determine and record the revenue-related amounts required by the applicable accounting framework, "
        "including contract assets or receivables where appropriate.",
    ),
    (
        "value-stream-process/otc-process-bad-debt",
        "Assess expected credit losses on receivables and record the required loss allowance and changes to it "
        "under the applicable accounting framework.",
    ),
    (
        "value-stream-process/otc-reconcile-indirect-tax",
        "Compare recorded indirect tax amounts with the underlying transactions and tax reporting records, "
        "investigate differences, and resolve or explain and document them.",
    ),
]

QUOTE_AND_CREDIT = [
    (
        "stage/otc-quote-sale",
        "Maintain the seller's commercial policies and payment methods, plus customer financing options where "
        "part of the commercial offering. Issue quotations and renewal terms, establish agreed commercial "
        "terms and contracts, prepare and monitor the revenue plan, and analyze customer profitability.",
    ),
    (
        "capability/otc-quote-sale",
        "Ability to maintain commercial policies and payment methods, plus customer financing options where "
        "part of the commercial offering. The capability also covers issuing quotations and renewal terms, "
        "establishing agreed commercial terms and contracts, planning and monitoring sales revenue, and "
        "analyzing customer profitability.",
    ),
    (
        "value-stream-process/otc-analyze-customer-profitability",
        "Allocate revenues and costs to customers on an agreed basis and compare them to assess customer "
        "profitability.",
    ),
    (
        "value-stream-process/otc-define-financing-payment-methods",
        "Define the payment methods and payment conditions the seller makes available to customers under its "
        "commercial terms and, where a customer financing arrangement forms part of its commercial offering, "
        "the financing options it offers or arranges for customers.",
    ),
    (
        "value-stream-process/otc-develop-monitor-revenue-plan",
        "Prepare the seller's plan of expected sales revenue from its sales forecasts and compare actual "
        "revenue with the plan over the planning period.",
    ),
    (
        "value-stream-process/otc-establish-commercial-terms-contracts",
        "Prepare and agree with the customer the standing commercial terms under which the customer transacts, "
        "and record the resulting agreement.",
    ),
    (
        "value-stream-process/otc-issue-quotes-renewals",
        "Prepare and communicate quotations to customers, and communicate the terms on which an existing sales "
        "arrangement may be renewed or extended where renewal is available.",
    ),
    (
        "value-stream-process/otc-maintain-commercial-policies",
        "Maintain the seller's standing commercial terms and the rules for which of those terms it offers to "
        "customers.",
    ),
    (
        "stage/otc-credit-risk",
        "Maintain credit policies, assess customers' creditworthiness, establish credit limits and credit risk "
        "classifications, review credit limits and, where the credit policy provides for it, credit risk "
        "classifications, monitor credit exposure against limits, withdraw and restore eligibility to buy on "
        "credit, and assess aggregate credit exposure and its concentration across the seller's customers.",
    ),
    (
        "capability/otc-customer-credit",
        "Ability to maintain credit policy, assess customer credit risk, establish credit limits and credit "
        "risk classifications, review credit limits and, where the credit policy provides for it, credit risk "
        "classifications, monitor exposure against limits, withdraw and restore eligibility to buy on credit, "
        "and assess aggregate credit exposure and its concentration across the seller's customers.",
    ),
    (
        "value-stream-process/otc-analyze-portfolio-credit-risk",
        "Assess aggregate credit exposure and its concentration across the seller's customers.",
    ),
    (
        "value-stream-process/otc-customer-closure-reinstatement",
        "Withdraw or suspend a customer's eligibility to buy on credit where the applicable credit terms or "
        "policy allow, and restore it only through a credit approval under those terms or policy.",
    ),
    (
        "value-stream-process/otc-establish-credit-limit-risk-code",
        "Assess a customer's creditworthiness, set its credit limit and assign its credit risk classification.",
    ),
    (
        "value-stream-process/otc-maintain-credit-policies",
        "Maintain the seller's rules for assessing customer credit risk, establishing and extending credit "
        "limits, setting credit payment terms and approving credit decisions.",
    ),
    (
        "value-stream-process/otc-monitor-credit-against-limit",
        "Compare a customer's credit exposure with its approved credit limit and, when the limit is exceeded, "
        "decide or refer the response allowed by the applicable credit terms or policy.",
    ),
    (
        "value-stream-process/otc-review-credit-limit-risk-code",
        "Reassess a customer's creditworthiness and decide whether to keep or change its credit limit and, "
        "where the seller's credit policy provides for it, its credit risk classification.",
    ),
]


ORDER_TO_CASH_STREAM = [
    (
        "stream/order-to-cash",
        "Maintain the reference data and commercial terms that support sales, issue quotations, manage "
        "customer orders and coordinate fulfilment, issue or record invoices, receive customer payments and "
        "apply them to receivables, and complete the period's receivables and revenue accounting. Manage "
        "customer credit, collection of unpaid receivables and disputes where they apply.",
    ),
]

DEFINITIONS = (
    ORDER_AND_FULFILMENT + MASTER_DATA_MANAGEMENT + BILLING_AND_RECEIPT + COLLECTION + DISPUTE_AND_CLOSE
    + QUOTE_AND_CREDIT + ORDER_TO_CASH_STREAM
)

STREAM_METADATA = {
    URIRef(NS + "trigger"): Literal(
        "The seller starts commercial work on a prospective or agreed sale. Reference-data setup, work on "
        "commercial terms and credit policy, and period close are supporting work that can start separately where it occurs.", datatype=XSD.string,
    ),
    URIRef(NS + "outcome"): Literal(
        "Sales and receivables are accounted for under the applicable rules. Payments received are applied "
        "where possible. Outstanding and unapplied amounts and any open disputes have a recorded status.",
        datatype=XSD.string,
    ),
    SKOS.note: Literal(
        "Evidence class I (interpretation). The grouping of work into stages and the stages' sorting order "
        "are the model's arrangement, not a sequence every sale follows. Public evidence for the linked processes "
        "varies. The Order to Cash review is complete across DSBP-DEC-0137 through DSBP-DEC-0143, as amended by "
        "DSBP-DEC-0144. The Commercial Hydrocarbon Lifecycle review is owed separately. The inherited stage "
        "structure follows DSBP-DEC-0109 and decision pack 2, MV-S-4 and MV-S-6.",
        lang="en",
    ),
}


@pytest.fixture(scope="module")
def module():
    return Graph().parse(MODULE, format="turtle")


@pytest.mark.parametrize(("term", "definition"), DEFINITIONS)
def test_definition_matches_the_domain_decision(module, term, definition):
    assert set(module.objects(URIRef(NS + term), SKOS.definition)) == {Literal(definition, lang="en")}


@pytest.fixture(scope="module")
def builder():
    spec = importlib.util.spec_from_file_location("b57_build_candidate", HERE / "build_candidate.py")
    candidate = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(candidate)
    return candidate


@pytest.fixture(scope="module")
def baseline(builder):
    return Graph().parse(data=builder.b34.build()["module"], format="turtle")


def assert_only_rewritten_annotations_and_public_records_change(module, baseline):
    terms = {URIRef(NS + term) for term, _ in DEFINITIONS}
    annotations = {SKOS.definition, SKOS.scopeNote, DCTERMS.source}
    old, new = set(baseline), set(module)
    assert {subject for subject, predicate, _ in old - new if predicate == SKOS.definition} == terms
    stream = URIRef(NS + "stream/order-to-cash")
    credit_review = URIRef(NS + "value-stream-process/otc-review-credit-limit-risk-code")
    assert {predicate for subject, predicate, _ in old - new if subject == stream} == {
        SKOS.definition, *STREAM_METADATA
    }
    assert all(
        (subject in terms and predicate == SKOS.definition)
        or (subject == stream and predicate in STREAM_METADATA)
        or (subject == credit_review and predicate == SKOS.scopeNote)
        for subject, predicate, _ in old - new
    )
    source_records = set(module.subjects(RDF.type, DCTERMS.BibliographicResource))
    new_records = source_records - set(baseline.subjects(RDF.type, DCTERMS.BibliographicResource))
    bibliography = {DCTERMS.title, DCTERMS.publisher, DCTERMS.hasVersion, DCTERMS.description, DCTERMS.issued,
                    URIRef(NS + "accessDate")}
    assert all(
        (subject in terms and predicate in annotations)
        or (subject == stream and predicate in STREAM_METADATA)
        or (subject in new_records and (predicate in bibliography or
                                         (predicate == RDF.type and obj == DCTERMS.BibliographicResource)))
        for subject, predicate, obj in new - old
    )
    assert new_records.isdisjoint(baseline.subjects())


def test_only_rewritten_annotations_and_public_records_change(builder, baseline):
    historical = Graph().parse(data=builder.build()["module"], format="turtle")
    assert_only_rewritten_annotations_and_public_records_change(historical, baseline)


def test_a_bibliographic_resource_cannot_inject_a_business_relationship(builder, baseline):
    module = Graph().parse(data=builder.build()["module"], format="turtle")
    broken = module + Graph()
    source = next(
        url for url in module.subjects(RDF.type, DCTERMS.BibliographicResource)
        if (url, None, None) not in baseline
    )
    broken.add((source, URIRef(NS + "hasStage"), URIRef(NS + "stage/otc-billing")))
    with pytest.raises(AssertionError):
        assert_only_rewritten_annotations_and_public_records_change(broken, baseline)


def assert_reviewed_annotations(module, builder):
    d = builder.b34.d
    core = d.load(d.WORKING_CORE)
    records = module + core
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as source:
        urls = {row["key"]: URIRef(row["url"]) for row in csv.DictReader(source)}
    urls["wfs-refined-products"] = URIRef(
        "https://www.worldfuel.com/wp-content/uploads/2026/09/"
        "202609_GSD_OTH_NAM_PDF_land-refined-products-north-america-general-terms-and-conditions.pdf"
    )
    with (HERE / "definitions.csv").open(newline="", encoding="utf-8") as source:
        decisions = {row["term"]: row for row in csv.DictReader(source)}
    assert decisions.keys() == {term for term, _ in DEFINITIONS}
    for term, _ in DEFINITIONS:
        subject = URIRef(NS + term)
        row = decisions[term]
        actual = set(module.objects(subject, DCTERMS.source))
        expected = {urls[key] for key in row["sources"].split()}
        assert actual == expected
        assert actual
        assert not any("apqc" in str(source).lower() for source in actual)
        assert all((source, RDF.type, DCTERMS.BibliographicResource) in records and not d._public(records, source)
                   for source in actual)
        assert set(module.objects(subject, SKOS.scopeNote)) == {Literal(row["scope_note"], lang="en")}


def test_the_rewritten_terms_have_their_reviewed_scope_notes_and_sources(builder):
    historical = Graph().parse(data=builder.build()["module"], format="turtle")
    assert_reviewed_annotations(historical, builder)


@pytest.mark.parametrize("predicate", (SKOS.scopeNote, DCTERMS.source))
def test_a_missing_scope_or_source_fails_the_reviewed_annotations_check(builder, predicate):
    broken = Graph().parse(data=builder.build()["module"], format="turtle")
    broken.remove((URIRef(NS + "value-stream-process/otc-manage-returns"), predicate, None))
    with pytest.raises(AssertionError):
        assert_reviewed_annotations(broken, builder)


def test_only_rewritten_terms_change_map_disposition(builder):
    expected = {NS + term for term, _ in DEFINITIONS}
    decisions = {
        NS + term: decision
        for definitions, decision in (
            (ORDER_AND_FULFILMENT, "DSBP-DEC-0137"),
            (MASTER_DATA_MANAGEMENT, "DSBP-DEC-0138"),
            (BILLING_AND_RECEIPT, "DSBP-DEC-0139"),
            (COLLECTION, "DSBP-DEC-0140"),
            (DISPUTE_AND_CLOSE, "DSBP-DEC-0141"),
            (QUOTE_AND_CREDIT, "DSBP-DEC-0142"),
            (ORDER_TO_CASH_STREAM, "DSBP-DEC-0143"),
        )
        for term, _ in definitions
    }
    amended = {
        "stage/otc-order-fulfilment",
        "value-stream-process/otc-track-forecast-order",
        "capability/otc-disputes",
        "capability/otc-billing",
        "capability/otc-cash-application",
        "capability/otc-collections",
        "capability/otc-master-data-management",
        "capability/otc-quote-sale",
        "stage/otc-billing",
        "stage/otc-quote-sale",
        "stage/otc-receipt",
        "stream/order-to-cash",
        "value-stream-process/otc-accounting-self-billing",
        "value-stream-process/otc-create-credit-memo-chargeback",
        "value-stream-process/otc-create-distribute-bill",
        "value-stream-process/otc-create-exception-invoice",
        "value-stream-process/otc-determine-taxability",
        "value-stream-process/otc-establish-commercial-terms-contracts",
        "value-stream-process/otc-monitor-credit-against-limit",
        "value-stream-process/otc-perform-appeasements",
        "value-stream-process/otc-perform-reconciliations-settlements",
        "value-stream-process/otc-process-bad-debt",
    }
    decisions.update({NS + term: "DSBP-DEC-0144" for term in amended})
    inherited = list(csv.DictReader(builder.b34.build()["map"].splitlines()))
    current = list(csv.DictReader(builder.build()["map"].splitlines()))
    assert [(r["baseline_iri"], r["new_iri"]) for r in current] == [
        (r["baseline_iri"], r["new_iri"]) for r in inherited
    ]
    for before, after in zip(inherited, current, strict=True):
        if after["new_iri"] in expected:
            assert after["status"] == "modified"
            assert decisions[after["new_iri"]] in after["note"]
            assert "kept as 1.2 has it" not in after["note"]
            if after["new_iri"] == NS + "stream/order-to-cash":
                assert "trigger, outcome and evidence note" in after["note"]
            if after["new_iri"] == NS + "value-stream-process/otc-review-credit-limit-risk-code":
                assert "replaced inherited scope note" in after["note"]
        elif after["baseline_iri"] == "https://w3id.org/mpc/ontology/source/value-stream-order-to-cash":
            assert after["status"] == before["status"] == "excluded"
            assert "definitions now cite public evidence" in after["note"]
        else:
            assert after == before


def test_q10_answers_are_unchanged(module, builder):
    d = builder.b34.d
    graph = module + d.load(d.WORKING_CORE)
    regression = DSBP_ROOT / "regression"
    assert d.competency_questions(
        graph, regression / "queries", regression / "answers", list(builder.b34.QUERIES)
    ) == []


def test_credit_review_scope_distinguishes_the_inherited_model_controls(module):
    term = URIRef(NS + "value-stream-process/otc-review-credit-limit-risk-code")
    scope = str(module.value(term, SKOS.scopeNote, any=False))
    assert "conditional on the seller's policy" in scope
    assert "event-triggered reviews under the model decision of 2026-10-23" in scope
    assert "Monitor Credit Against Limit (DSBP-P-000621) monitors the exposure" in scope


def test_stream_metadata_matches_the_same_scope_as_its_definition(module, builder):
    stream = URIRef(NS + "stream/order-to-cash")
    historical = Graph().parse(data=builder.build()["module"], format="turtle")
    for predicate, literal in STREAM_METADATA.items():
        assert set(historical.objects(stream, predicate)) == {literal}
        if predicate != SKOS.note:
            assert set(module.objects(stream, predicate)) == {literal}
    scope = module.value(stream, SKOS.scopeNote, any=False)
    assert "A request for quotation or an order can start its respective exchange" in str(scope)
    assert "may begin independently of a request for quotation or an order" in str(scope)


def test_the_decisions_cover_the_entire_inherited_order_to_cash_stream(baseline):
    stream = URIRef(NS + "stream/order-to-cash")
    stages = set(baseline.objects(stream, URIRef(NS + "hasStage")))
    capabilities = set(baseline.objects(stream, URIRef(NS + "usesCapabilityInStream")))
    processes = {
        process for stage in stages
        for process in baseline.objects(stage, URIRef(NS + "hasProcess"))
    }
    assert (len(stages), len(capabilities), len(processes)) == (9, 9, 46)
    assert {URIRef(NS + term) for term, _ in DEFINITIONS} == {stream} | stages | capabilities | processes


def test_manifest_records_only_the_other_streams_definition_review_as_owed(builder):
    manifest = json.loads(builder.build()["manifest"])
    assert manifest["decisions"][-8:] == [f"DSBP-DEC-{n:04d}" for n in range(137, 145)]
    assert "Order to Cash definitions reviewed under VS-3" in manifest["evidence"]
    assert manifest["owed"]["definition-review"] == (
        "Review the inherited Commercial Hydrocarbon Lifecycle definitions before release."
    )


def test_the_historical_release_outputs_match_a_fresh_build(builder, tmp_path):
    subprocess.run(
        [sys.executable, str(HERE / "build_candidate.py"), "--out-dir", str(tmp_path)],
        check=True,
    )
    for entry in (HERE / "applied.sha256").read_text(encoding="utf-8").splitlines():
        digest, name = entry.split("  ", 1)
        written = (tmp_path / name).read_bytes()
        assert hashlib.sha256(written).hexdigest() == digest
        assert b"\r" not in written


def test_invoice_issue_alone_does_not_post_a_receivable(module):
    for term in ("otc-create-distribute-bill", "otc-create-exception-invoice"):
        invoicing = URIRef(NS + "value-stream-process/" + term)
        definition = module.value(invoicing, SKOS.definition, any=False)
        assert isinstance(definition, Literal)
        assert "receivable" not in str(definition).lower()
    ordinary_invoice = URIRef(NS + "value-stream-process/otc-create-distribute-bill")
    scope = str(module.value(ordinary_invoice, SKOS.scopeNote, any=False))
    assert "Issuing the invoice records the invoicing event." in scope
    assert "the receivable requires an unconditional right to consideration" in scope


def test_credit_memo_scope_keeps_chargeback_document_authority_open(module):
    term = URIRef(NS + "value-stream-process/otc-create-credit-memo-chargeback")
    realizes = URIRef(NS + "realizes")
    scope = str(module.value(term, SKOS.scopeNote, any=False))
    assert set(module.objects(term, realizes)) == {URIRef(NS + "process/DSBP-P-000637")}
    assert "Whether it requires a debit document and who issues it remain open." in scope

    ubl = URIRef("https://docs.oasis-open.org/ubl/os-UBL-2.3/UBL-2.3.html")
    assert (term, DCTERMS.source, ubl) in module
    description = str(module.value(ubl, DCTERMS.description, any=False))
    assert "§ 2.3.7.1.3.1" in description
    assert "credit note or debit note" in description


def test_incomplete_source_cannot_hide_beside_a_valid_source(builder):
    broken = Graph().parse(data=builder.build()["module"], format="turtle")
    term = URIRef(NS + "value-stream-process/otc-capture-validate-order")
    broken.add((term, DCTERMS.source, URIRef("https://example.org/unregistered")))
    with pytest.raises(AssertionError):
        assert_reviewed_annotations(broken, builder)


def test_registry_contains_every_new_cited_source():
    with (HERE / "sources.csv").open(newline="", encoding="utf-8") as source:
        expected = {row["key"]: row["url"] for row in csv.DictReader(source)}
    with (DSBP_ROOT / "registers" / "sources.csv").open(newline="", encoding="utf-8") as register:
        batch = f"batches/{HERE.name}/sources.csv"
        current = {row["key"]: row for row in csv.DictReader(register) if row["listed_in"] == batch}
    assert {key: row["address"] for key, row in current.items()} == expected
    assert all(int(row["cited_by"]) > 0 for row in current.values())
