"""Apply the enterprise tax definition and the reviewed process handoffs."""

import argparse
from pathlib import Path
import runpy
import sys

from rdflib import Literal
from rdflib.namespace import DCTERMS, RDF, SKOS


HERE = Path(__file__).resolve().parent
if __name__ == "__main__":
    sys.path.insert(0, str(HERE.parents[2]))

PREVIOUS = runpy.run_path(str(HERE.parent / "B230-enterprise-trading-risk/build_candidate.py"))
WRITER = PREVIOUS["WRITER"]
SOURCE_TOOLS = PREVIOUS["SOURCE_TOOLS"]
PROCESS = PREVIOUS["PROCESS"]
ENTERPRISE = PROCESS["DSBP-P-000772"]
PAY = PROCESS["DSBP-P-000782"]
EXCISE = PROCESS["DSBP-P-000773"]
TRADING = PROCESS["DSBP-P-000329"]
INDIRECT = PROCESS["DSBP-P-000655"]
DEFINITION = Literal(
    "Determine the taxes the company owes or collects. Maintain required registrations, calculate and report taxes, "
    "submit required returns, and coordinate payment or recovery under the applicable rules.",
    lang="en",
)
ENTERPRISE_SCOPE = Literal(
    "Covers company income tax, applicable indirect taxes including product excise, and employment-related withholding. "
    "Supply the applicable withholding rules to payroll and use payroll results for reporting and remittance coordination. "
    "Human Resources supplies authorized payroll inputs through Set Pay and Benefits (DSBP-P-000782). "
    "Payroll calculates wages and deductions. The assigned payment channel executes payment or recovery. "
    "Recovery here covers reclaimable tax under an applicable return. "
    "Commercial and operational processes supply transaction and quantity data. Manage Taxes (DSBP-P-000329) "
    "applies approved rules to trading transactions and supplies filing support. Manage Tax Compliance (DSBP-P-000344) "
    "monitors trading compliance. Operational Accounting supplies governed tax master data, invoice taxability, "
    "and reconciled indirect tax and return support, including from Reconcile And Report Indirect Tax (DSBP-P-000655).",
    lang="en",
)
PAY_SCOPE = Literal(
    "This process supplies the authorized pay, time, attendance and deduction inputs. Finance, or its designated payroll "
    "service, calculates and pays wages, withholds payroll taxes under applicable rules, and accounts for payroll. "
    "Payroll supplies the withholding results to Manage Enterprise Taxes (DSBP-P-000772) for reporting and remittance "
    "coordination. The assigned payment channel executes remittance and may be the designated payroll service.",
    lang="en",
)
SUPPORT_SCOPES = {
    TRADING: Literal(
        "Supply the transaction-tax amounts and controlled filing support to Manage Enterprise Taxes (DSBP-P-000772).",
        lang="en",
    ),
    INDIRECT: Literal(
        "Supply the reconciled amounts and prepared return support to Manage Enterprise Taxes (DSBP-P-000772). "
        "The assigned payment channel executes payment or recovery.",
        lang="en",
    ),
}
SOURCE_KEYS = {
    ENTERPRISE: (
        "hmrc-corporation-tax", "hmrc-vat-return", "hmrc-paye-payroll",
        "cra-excise-returns", "shell-2025-tax-contribution", "repsol-2025-tax-contribution",
    ),
    EXCISE: ("cra-excise-returns", "cra-excise-b200"),
    PAY: ("hmrc-paye-payroll",),
}


def apply_tax_scope(graph):
    prior = graph.value(ENTERPRISE, SKOS.definition, any=False)
    enterprise_note = graph.value(ENTERPRISE, SKOS.scopeNote, any=False)
    pay_note = graph.value(PAY, SKOS.scopeNote, any=False)
    if (
        prior is None or not str(prior).startswith("Report the company's income")
        or enterprise_note is None or not str(enterprise_note).startswith("Files the company's own returns")
        or pay_note is None or not str(pay_note).startswith("Finance, or a payroll service it designates")
        or (ENTERPRISE, SKOS.broader, PROCESS["DSBP-P-000679"]) not in graph
        or (EXCISE, SKOS.broader, ENTERPRISE) not in graph
    ):
        raise ValueError("Expected the predecessor tax and payroll scope and Finance placement.")

    graph.set((ENTERPRISE, SKOS.definition, DEFINITION))
    graph.set((ENTERPRISE, SKOS.scopeNote, ENTERPRISE_SCOPE))
    graph.add((ENTERPRISE, SKOS.scopeNote, Literal(f"United States application. {prior}", lang=prior.language)))
    graph.set((PAY, SKOS.scopeNote, PAY_SCOPE))

    sources = {
        key: SOURCE_TOOLS["ADD_SOURCE"](graph, row)
        for key, row in SOURCE_TOOLS["READ_SOURCES"](HERE / "sources.csv").items()
    }
    for process, keys in SOURCE_KEYS.items():
        for key in keys:
            graph.add((process, DCTERMS.source, sources[key]))

    changed = {*SOURCE_KEYS, *SUPPORT_SCOPES}
    for process in changed:
        if (process, RDF.type, SKOS.Concept) not in graph:
            raise ValueError(f"Expected existing tax or payroll process {process}.")
        graph.add((process, SKOS.changeNote, Literal("Applied the tax scope review in B233 under DSBP-DEC-0375.", lang="en")))
    for process, note in SUPPORT_SCOPES.items():
        graph.add((process, SKOS.scopeNote, note))
    return {str(resource) for resource in changed | set(sources.values())}


def build():
    graph, rows, approved, terms, sources, facts, removals, table = PREVIOUS["build"]()
    approved.update(apply_tax_scope(graph))
    return graph, rows, approved, terms, sources, facts, removals, table


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    WRITER["output_arguments"](parser)
    WRITER["write_outputs"](build(), parser.parse_args(), canonical_end=True)
