"""
AI Validation Readiness Sprint Runner.

Command-line entry point for the readiness engine. Takes a client
AI inventory as CSV or JSON, classifies it against EU GMP
Annex 22, the EU AI Act and the ISPE GAMP AI Guide, and writes
both the machine-readable report and the signed client PDF.

Typical engagement sequence::

    # Day 1: hand the client a blank intake sheet
    python scripts/run_readiness_sprint.py \
        --template output/readiness/intake_template.csv

    # Day 8: classify the completed inventory
    python scripts/run_readiness_sprint.py \
        -f inventory.csv -n "Acme Pharma" -s "A. Assessor"

    # Anytime: see the output shape with a worked example
    python scripts/run_readiness_sprint.py --demo

:requirement: URS-53.14 - Provide a command-line runner for the
              AI Validation Readiness Sprint.
:requirement: URS-53.15 - Emit a blank inventory intake template.
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from dataclasses import fields as dataclass_fields
from pathlib import Path
from typing import Any, Dict, List

# Allow execution as `python scripts/run_readiness_sprint.py`
sys.path.insert(0, str(Path(__file__).parent.parent))

from Agents.readiness_agent import (  # noqa: E402
    CONTROL_SET,
    AISystemIntake,
    AutonomyLevel,
    BusinessDomain,
    GxPImpact,
    LearningMode,
    ModelType,
    ReadinessAgent,
    ReadinessError,
    RegulatoryRole,
    SupplierType,
)

PROJECT_ROOT = Path(__file__).parent.parent
DEFAULT_OUT_DIR = PROJECT_ROOT / "output" / "readiness"

_BOOL_FIELDS = (
    "patient_safety_impact",
    "eu_market",
    "personal_data",
)

_TRUE_VALUES = {"true", "yes", "y", "1", "x"}


def intake_columns() -> List[str]:
    """
    List the intake column names in declaration order.

    :return: Field names of the AISystemIntake record.
    :requirement: URS-53.15 - Blank inventory intake template.
    """
    return [f.name for f in dataclass_fields(AISystemIntake)]


def write_template(path: Path) -> Path:
    """
    Write a blank intake CSV plus a controlled-vocabulary guide.

    The client fills this in. Keeping the allowed values beside
    the sheet is what keeps a two-week sprint from losing three
    days to free-text cleanup.

    :param path: Destination CSV path.
    :return: The path written.
    :requirement: URS-53.15 - Blank inventory intake template.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(intake_columns())
        writer.writerow(
            [
                "Example: DeviationCopilot",
                "Drafts deviation investigation summaries",
                BusinessDomain.QMS_DEVIATION.value,
                GxPImpact.DIRECT.value,
                ModelType.GENERATIVE.value,
                LearningMode.STATIC.value,
                AutonomyLevel.HUMAN_ON_LOOP.value,
                "Acme AI Ltd",
                SupplierType.SAAS.value,
                "FALSE",
                "TRUE",
                RegulatoryRole.DEPLOYER.value,
                "TRUE",
                "Proposes a root cause for QA approval",
                "Vendor-trained on public corpora",
                "CTL-01;CTL-08",
            ]
        )

    guide = path.with_name(path.stem + "_vocabulary.txt")
    lines: List[str] = [
        "AI INVENTORY INTAKE - ALLOWED VALUES",
        "",
        "Use these values exactly. Any other value is "
        "rejected so that classification stays reproducible.",
        "",
    ]
    for label, enum_cls in (
        ("business_domain", BusinessDomain),
        ("gxp_impact", GxPImpact),
        ("model_type", ModelType),
        ("learning_mode", LearningMode),
        ("autonomy_level", AutonomyLevel),
        ("supplier_type", SupplierType),
        ("regulatory_role", RegulatoryRole),
    ):
        lines.append(f"{label}:")
        for member in enum_cls:
            lines.append(f"  - {member.value}")
        lines.append("")
    lines.append(
        "patient_safety_impact / eu_market / personal_data:"
    )
    lines.append("  - TRUE or FALSE")
    lines.append("")
    lines.append(
        "controls_in_place: semicolon-separated control IDs "
        "already established and evidenced"
    )
    for control in CONTROL_SET.values():
        lines.append(
            f"  - {control.control_id}: {control.name}"
        )
    guide.write_text("\n".join(lines), encoding="utf-8")
    return path


def _parse_bool(value: Any) -> bool:
    """Interpret a spreadsheet truthy value."""
    if isinstance(value, bool):
        return value
    return str(value).strip().lower() in _TRUE_VALUES


def _row_to_intake(row: Dict[str, Any]) -> AISystemIntake:
    """Convert one inventory row into an intake record."""
    data: Dict[str, Any] = {}
    for name in intake_columns():
        raw = row.get(name, "")
        if name in _BOOL_FIELDS:
            data[name] = _parse_bool(raw)
        elif name == "controls_in_place":
            if isinstance(raw, list):
                items = raw
            else:
                items = [
                    part.strip()
                    for part in str(raw)
                    .replace(",", ";")
                    .split(";")
                ]
            data[name] = [i for i in items if i]
        else:
            data[name] = str(raw).strip()
    return AISystemIntake(**data)


def load_inventory(path: Path) -> List[AISystemIntake]:
    """
    Load an AI inventory from CSV or JSON.

    :param path: Path to the inventory file.
    :return: The parsed intake records.
    :raises ReadinessError: If the file is empty or unreadable.
    :requirement: URS-53.14 - Command-line sprint runner.
    """
    if not path.exists():
        raise ReadinessError(
            f"{ReadinessError.error_code}: inventory file not "
            f"found: {path}"
        )
    if path.suffix.lower() == ".json":
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = (
            payload
            if isinstance(payload, list)
            else payload.get("systems", [])
        )
    else:
        with path.open("r", encoding="utf-8-sig") as handle:
            rows = list(csv.DictReader(handle))
    rows = [
        r
        for r in rows
        if str(r.get("system_name", "")).strip()
        and not str(r.get("system_name", ""))
        .strip()
        .lower()
        .startswith("example:")
    ]
    if not rows:
        raise ReadinessError(
            f"{ReadinessError.error_code}: no usable rows in "
            f"{path}. Remove the example row only after adding "
            "real systems."
        )
    return [_row_to_intake(r) for r in rows]


def demo_inventory() -> List[AISystemIntake]:
    """
    Build a worked three-system inventory.

    :return: Demo intake records spanning the main outcomes.
    :requirement: URS-53.14 - Command-line sprint runner.
    """
    return [
        AISystemIntake(
            system_name="DeviationCopilot",
            intended_use=(
                "Drafts deviation investigation summaries and "
                "proposes a probable root cause for QA review"
            ),
            business_domain=BusinessDomain.QMS_DEVIATION.value,
            gxp_impact=GxPImpact.DIRECT.value,
            model_type=ModelType.GENERATIVE.value,
            learning_mode=LearningMode.STATIC.value,
            autonomy_level=AutonomyLevel.HUMAN_ON_LOOP.value,
            supplier="Acme AI Ltd",
            supplier_type=SupplierType.SAAS.value,
            eu_market=True,
            personal_data=True,
            decision_scope=(
                "Proposes root cause; QA approves or rejects"
            ),
            training_data_provenance=(
                "Vendor foundation model, no client data in "
                "training"
            ),
            controls_in_place=["CTL-01", "CTL-08", "CTL-14"],
        ),
        AISystemIntake(
            system_name="VisionInspect",
            intended_use=(
                "Classifies vial cosmetic and seal defects on "
                "the sterile filling line"
            ),
            business_domain=(
                BusinessDomain.MANUFACTURING_CONTROL.value
            ),
            gxp_impact=GxPImpact.DIRECT.value,
            model_type=ModelType.DEEP_LEARNING.value,
            learning_mode=LearningMode.CONTINUOUS.value,
            autonomy_level=AutonomyLevel.AUTONOMOUS.value,
            supplier="Internal data science team",
            supplier_type=SupplierType.IN_HOUSE.value,
            patient_safety_impact=True,
            eu_market=True,
            decision_scope=(
                "Rejects vials without human confirmation"
            ),
            training_data_provenance=(
                "Site-collected images, retrained weekly"
            ),
            controls_in_place=["CTL-01", "CTL-04", "CTL-08"],
        ),
        AISystemIntake(
            system_name="CVScreener",
            intended_use=(
                "Ranks job applicants for manufacturing roles"
            ),
            business_domain=BusinessDomain.HR_RECRUITMENT.value,
            gxp_impact=GxPImpact.NONE.value,
            model_type=ModelType.CLASSICAL_ML.value,
            learning_mode=LearningMode.PERIODIC_RETRAIN.value,
            autonomy_level=AutonomyLevel.HUMAN_IN_LOOP.value,
            supplier="HireCo",
            supplier_type=SupplierType.SAAS.value,
            eu_market=True,
            personal_data=True,
            decision_scope="Shortlists candidates for review",
            training_data_provenance="Vendor proprietary",
            controls_in_place=["CTL-01"],
        ),
    ]


def _print_summary(report: Dict[str, Any]) -> None:
    """Print a terminal summary of the assessment."""
    print()
    print("=" * 62)
    print("  AI VALIDATION READINESS ASSESSMENT")
    print("=" * 62)
    print(f"  Client            : {report['client_name']}")
    print(f"  Assessment ID     : {report['assessment_id']}")
    print(f"  Systems assessed  : {report['systems_assessed']}")
    print(
        f"  Portfolio ready   : {report['portfolio_score']}%"
    )
    print(
        f"  Critical findings : "
        f"{len(report['critical_findings'])}"
    )
    print(
        f"  Remediation est.  : "
        f"{report['total_remediation_days']} days"
    )
    print("-" * 62)
    for item in report["assessments"]:
        print(f"  {item['system_name']}")
        print(
            f"     Annex 22 : {item['annex22_scope']}"
        )
        print(
            f"     AI Act   : {item['ai_act_class']}"
            f"  (from {item['ai_act_deadline']})"
        )
        print(
            f"     Rigour   : {item['validation_rigour']}"
        )
        print(
            f"     Readiness: {item['readiness_score']}%  "
            f"({len(item['gaps'])} gaps)"
        )
    print("-" * 62)
    if report["critical_findings"]:
        print("  TOP CRITICAL FINDINGS")
        for finding in report["critical_findings"][:5]:
            print(
                f"   - [{finding['system_name']}] "
                f"{finding['type']}"
            )
    print("=" * 62)


def run(
    client_name: str,
    systems: List[AISystemIntake],
    signer: str,
    out_dir: Path,
    json_only: bool = False,
) -> Dict[str, Any]:
    """
    Assess an inventory and write the sprint deliverables.

    :param client_name: Client or site name for the report.
    :param systems: The AI inventory records to assess.
    :param signer: Name recorded on the signature page.
    :param out_dir: Directory for the written deliverables.
    :param json_only: Skip PDF generation when True.
    :return: The portfolio readiness report dict.
    :requirement: URS-53.14 - Command-line sprint runner.
    """
    agent = ReadinessAgent()
    report = agent.assess_portfolio(
        client_name=client_name,
        systems=systems,
        assessor=signer or "SYSTEM",
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = report["assessment_id"]

    json_path = out_dir / f"{stem}.json"
    json_path.write_text(
        json.dumps(report, indent=2), encoding="utf-8"
    )
    print(f"  JSON report : {json_path}")

    if not json_only:
        from utils.pdf_generator import (
            generate_readiness_report_pdf,
        )

        pdf_path = out_dir / f"{stem}.pdf"
        pdf_path.write_bytes(
            generate_readiness_report_pdf(
                report=report,
                signer_name=signer or "Unsigned draft",
            )
        )
        print(f"  PDF report  : {pdf_path}")
    return report


def main() -> int:
    """
    Parse arguments and run the sprint.

    :return: Process exit code.
    :requirement: URS-53.14 - Command-line sprint runner.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Classify an AI inventory against Annex 22, the "
            "EU AI Act and the GAMP AI Guide."
        )
    )
    parser.add_argument(
        "-f", "--file", help="Inventory CSV or JSON path"
    )
    parser.add_argument(
        "-n", "--name", default="Client",
        help="Client or site name",
    )
    parser.add_argument(
        "-s", "--signer", default="",
        help="Name for the signature page and audit trail",
    )
    parser.add_argument(
        "-o", "--out-dir", default=str(DEFAULT_OUT_DIR),
        help="Output directory for the deliverables",
    )
    parser.add_argument(
        "--template",
        help="Write a blank intake template here and exit",
    )
    parser.add_argument(
        "--demo", action="store_true",
        help="Run against a worked three-system inventory",
    )
    parser.add_argument(
        "--json-only", action="store_true",
        help="Skip PDF generation",
    )
    args = parser.parse_args()

    if args.template:
        path = write_template(Path(args.template))
        guide = path.with_name(path.stem + "_vocabulary.txt")
        print(f"  Intake template : {path}")
        print(f"  Allowed values  : {guide}")
        return 0

    try:
        if args.demo:
            systems = demo_inventory()
            client = (
                args.name
                if args.name != "Client"
                else "Demo Pharma Ltd"
            )
        elif args.file:
            systems = load_inventory(Path(args.file))
            client = args.name
        else:
            parser.error(
                "provide --file, --demo or --template"
            )
            return 2

        report = run(
            client_name=client,
            systems=systems,
            signer=args.signer,
            out_dir=Path(args.out_dir),
            json_only=args.json_only,
        )
        _print_summary(report)
        return 0
    except ReadinessError as exc:
        print(f"  ERROR {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
