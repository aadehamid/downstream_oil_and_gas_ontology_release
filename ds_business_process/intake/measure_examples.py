"""Build the illustrated KPI answers from the selected reference measures."""

import re
import tomllib

from ds_business_process.intake import classification
from ds_business_process.intake.answers import Intake

SPEC = "examples/examples.toml"
DATE = "2026-11-11"


def build(specification, cat, built):
    if "kpi" not in built["versions"]:
        return {}
    measures = {row["notation"]: row for row in built["lists"]["measures"]}
    examples = {}
    for spec in tomllib.loads(specification.decode("utf-8"))["example"]:
        filename, notation = spec["file"], spec["measure"]
        if not re.fullmatch(r"[a-z][a-z0-9-]*", filename) or filename in examples:
            raise ValueError(f"Invalid or duplicate measure example filename: {filename}")
        measure = measures.get(notation)
        if not measure:
            raise ValueError(f"Measure illustration needs {notation} in the selected KPI package.")
        fields = {
            "3.7": "anyone", "3.9": "draft", "4.1": "yes", "7.1": "@no-data-yet",
            **spec["answers"],
        }
        main_use = fields.get("1.3", fields["1.2"])
        if main_use not in measure["informs"]:
            raise ValueError(f"{notation} does not inform the configured example process: {main_use}")
        fields.update({
            "2.1": measure["preferred_name"],
            "2.2": measure["definition"],
            classification.MEASURE_NATURE: measure["nature"],
            classification.MEASURE_ROLES: measure["roles"],
            classification.MEASURED_PROCESS: measure["process"],
            classification.ROLE_REASONS: [spec["role_reasons"][role.rsplit("/", 1)[-1]] for role in measure["roles"]],
        })
        other_uses = [process for process in measure["informs"] if process != main_use]
        if other_uses:
            fields["6.2"] = other_uses
        examples[filename] = Intake(
            catalogue_version=cat.version, kpi_name=measure["preferred_name"], example_of=notation,
            request={"number": f"EXAMPLE-{notation}", "date": DATE, "requester_role": "", "invited": ""},
            answers=fields,
            sign_offs={signer: {"name": f"Example {signer.replace('-', ' ')}", "date": DATE}
                       for signer in ("data-owner", "domain-confirmation", "architect")},
            comment="The selected measure supplies the definition and classification. The deployment and signatures are fictional.",
        )
    return examples
