"""Check the source context retained in file-only EIA observation imports."""

import argparse
from decimal import Decimal, DecimalException, localcontext
import json
import re
from pathlib import Path

GROSS_INPUT = "https://www.eia.gov/dnav/pet/pet_pnp_unc_dcu_nus_m.htm"
EIA_819 = "https://www.eia.gov/survey/form/eia_819/instructions.pdf"
NET_PRODUCTION = "https://www.eia.gov/dnav/pet/pet_pnp_refp2_dc_nus_mbblpd_m.htm"
YIELD_METHOD = "https://www.eia.gov/dnav/pet/tbldefs/pet_pnp_pct_tbldef2.asp"
CURRENT_YIELD_START = "2009-01"  # See the Refinery Yield entry in YIELD_METHOD.
PRODUCT_ADJUSTMENTS = {
    "finished motor gasoline": {
        "natural gas liquids", "fuel ethanol", "oxygenates", "motor gasoline blending components",
    },
    "finished aviation gasoline": {"aviation gasoline blending components"},
    "distillate fuel oil": {"renewable fuels except fuel ethanol"},
}


OTHER_YIELD_PRODUCTS = {
    "hydrocarbon gas liquids", "kerosene-type jet fuel", "kerosene", "residual fuel oil",
    "naphtha for petrochemical feedstock use", "other oils for petrochemical feedstock use",
    "special naphthas", "lubricants", "waxes", "petroleum coke", "asphalt and road oil",
    "still gas", "miscellaneous products",
}


ETHANOL_COLUMNS = {
    "DSBP-M-000173": ("production from renewable feedstocks", {"195", "197", "221"}),
    "DSBP-M-000175": ("shipments", {"190", "195", "197", "221"}),
}


def observation_period(record):
    period = record.get("period")
    return period if isinstance(period, str) and re.fullmatch(r"[0-9]{4}-(0[1-9]|1[0-2])", period) else ""


def value_preserved(record, exponent_shift, factor=1):
    try:
        reported = Decimal(str(record.get("reported_value")))
        normalized = Decimal(str(record.get("value")))
        if not reported.is_finite() or not normalized.is_finite():
            return False
        if factor != 1:
            with localcontext() as context:
                context.prec = len(reported.as_tuple().digits) + len(str(factor))
                reported *= factor
        sign, digits, exponent = reported.as_tuple()
        return normalized == Decimal((sign, digits, exponent + exponent_shift))
    except (DecimalException, OverflowError):
        return False


def verify(records):
    """Reject an import that loses its original scale or product formula scope."""
    findings = []
    for i, record in enumerate(records, start=1):
        if not isinstance(record, dict):
            findings.append(f"Row {i}: expected an observation object.")
            continue
        measure = record.get("measure")
        if measure in ("DSBP-M-000001", "DSBP-M-000005"):
            gross_input = measure == "DSBP-M-000001"
            if (
                record.get("source") != (GROSS_INPUT if gross_input else NET_PRODUCTION)
                or record.get("reported_unit") != "thousand barrels per day"
                or record.get("unit") != "http://qudt.org/vocab/unit/BBL_US-PER-DAY"
                or record.get("multiplier") != 1000
                or not observation_period(record)
                or (gross_input and record.get("basis") != "monthly average daily rate")
            ):
                findings.append(f"Row {i}: preserve the EIA series, reported unit, scale, period and applicable rate basis.")
                continue
            if not value_preserved(record, 3):
                findings.append(f"Row {i}: normalized value must equal reported value times 1,000.")
        elif isinstance(measure, str) and measure in ETHANOL_COLUMNS:
            column, codes = ETHANOL_COLUMNS[measure]
            code = record.get("product_code")
            plant = record.get("reporting_plant")
            if (
                record.get("source") != EIA_819
                or record.get("basis") != "cumulative report month"
                or record.get("column") != column
                or not isinstance(code, str)
                or code not in codes
                or not isinstance(plant, str)
                or not plant.strip()
                or not observation_period(record)
                or record.get("unit") != "http://qudt.org/vocab/unit/GAL_US"
            ):
                findings.append(f"Row {i}: preserve the EIA-819 plant, product code, column and monthly volume basis.")
                continue
            reported_unit = record.get("reported_unit")
            multiplier = record.get("multiplier", 1)
            if reported_unit == "gallons" and type(multiplier) is int and multiplier == 1:
                if not value_preserved(record, 0):
                    findings.append(f"Row {i}: carry reported gallons without rescaling.")
            elif reported_unit == "thousand barrels" and measure == "DSBP-M-000173":
                original_record = record.get("original_record")
                if (
                    type(multiplier) is not int
                    or multiplier != 42000
                    or not isinstance(original_record, str)
                    or not original_record.strip()
                    or not value_preserved(record, 3, factor=42)
                ):
                    findings.append(f"Row {i}: record the original plant observation and convert at 42 U.S. gallons per barrel.")
            else:
                findings.append(f"Row {i}: preserve the reported EIA-819 volume unit and its conversion.")
        elif measure == "DSBP-M-000006":
            product = record.get("product")
            product_key = product.casefold() if isinstance(product, str) else ""
            expected = set() if product_key in OTHER_YIELD_PRODUCTS else PRODUCT_ADJUSTMENTS.get(product_key)
            adjustments = record.get("numerator_adjustments")
            if (
                record.get("method_source") != YIELD_METHOD
                or record.get("unit") != "http://qudt.org/vocab/unit/PERCENT"
                or record.get("reported_unit") != "percent"
                or observation_period(record) < CURRENT_YIELD_START
                or expected is None
                or not isinstance(adjustments, list)
                or not all(isinstance(value, str) for value in adjustments)
                or set(adjustments) != expected
                or len(adjustments) != len(expected)
            ):
                findings.append(f"Row {i}: preserve the EIA product, period, method and numerator adjustments.")
            elif not value_preserved(record, 0):
                findings.append(f"Row {i}: preserve the reported percentage without rescaling.")
        else:
            findings.append(f"Row {i}: use an EIA observation measure covered by this check.")
    return findings


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("observations", type=Path, help="JSON array of prepared EIA observation records")
    args = parser.parse_args()
    try:
        rows = json.loads(args.observations.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")
    if not isinstance(rows, list) or not rows:
        parser.error("Expected a non-empty array of observations.")
    findings = verify(rows)
    if findings:
        parser.exit(1, "\n".join(findings) + "\n")
    print(f"{len(rows)} EIA observation records passed the source-context check.")


if __name__ == "__main__":
    main()
