"""
AI Readiness Agent - Smoke Test
================================
Run from project root:
    python scripts/smoke_test_readiness.py

Asserts the behaviour the AI Validation Readiness Sprint is sold
on, so a regression cannot reach a client deliverable:

1.  A generative system in a critical GMP application raises the
    draft Annex 22 flag.
2.  A continuously-learning autonomous system in manufacturing is
    critical under Annex 22 and demands rigorous scripted testing.
3.  An HR screening system is EU AI Act high risk with the Annex
    III obligation date, while sitting outside GMP scope.
4.  A system with every control in place scores 100%.
5.  A non-GxP admin tool is out of scope but still owes inventory
    registration.
6.  The same inventory produces an identical classification twice
    (determinism), which is what makes the assessment defensible.
7.  Invalid vocabulary and empty inventories fail loudly.
8.  The signed PDF deliverable renders.
"""
import sys
from pathlib import Path

# Allow imports from project root
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from Agents.readiness_agent import (
    CONTROL_SET,
    AIActClass,
    AISystemIntake,
    Annex22Scope,
    InvalidSystemError,
    ReadinessAgent,
    ReadinessError,
    ValidationRigour,
)

PASSED = 0


def check(label: str, condition: bool, detail: str = "") -> None:
    """Assert one expectation and report it."""
    global PASSED
    if condition:
        PASSED += 1
        print(f"  PASS  {label}")
        return
    print(f"  FAIL  {label}")
    if detail:
        print(f"        {detail}")
    raise AssertionError(label)


def _gen_critical() -> AISystemIntake:
    """Generative LLM drafting GxP-direct QMS records."""
    return AISystemIntake(
        system_name="DeviationCopilot",
        intended_use="Drafts deviation investigations",
        business_domain="QMS / deviation / CAPA",
        gxp_impact="GxP Direct",
        model_type="Generative AI / LLM",
        learning_mode="Static (locked)",
        autonomy_level="Human on the loop",
        supplier="Acme AI",
        supplier_type="Multi-tenant SaaS",
        eu_market=True,
        personal_data=True,
        controls_in_place=["CTL-01", "CTL-08"],
    )


def _vision() -> AISystemIntake:
    """Autonomous continuously-learning line inspection."""
    return AISystemIntake(
        system_name="VisionInspect",
        intended_use="Classifies vial defects on the line",
        business_domain="Manufacturing control",
        gxp_impact="GxP Direct",
        model_type="Deep Learning",
        learning_mode="Continuously learning",
        autonomy_level="Autonomous",
        supplier="Internal",
        supplier_type="In-house developed",
        patient_safety_impact=True,
        eu_market=True,
        controls_in_place=["CTL-01", "CTL-04"],
    )


def _hr() -> AISystemIntake:
    """Applicant ranking: Annex III, outside GMP."""
    return AISystemIntake(
        system_name="CVScreener",
        intended_use="Ranks job applicants",
        business_domain="HR / recruitment",
        gxp_impact="Non-GxP",
        model_type="Classical ML",
        learning_mode="Periodically retrained",
        autonomy_level="Human in the loop",
        supplier="HireCo",
        supplier_type="Multi-tenant SaaS",
        eu_market=True,
        personal_data=True,
    )


def _admin() -> AISystemIntake:
    """Non-GxP back-office summariser."""
    return AISystemIntake(
        system_name="MeetingNotes",
        intended_use="Summarises internal meetings",
        business_domain="Administrative / back office",
        gxp_impact="Non-GxP",
        model_type="Generative AI / LLM",
        learning_mode="Static (locked)",
        autonomy_level="Human in the loop",
        supplier="Vendor X",
        supplier_type="Multi-tenant SaaS",
        eu_market=False,
    )


def main() -> int:
    """Run every readiness smoke scenario."""
    agent = ReadinessAgent()
    print()
    print("AI READINESS AGENT - SMOKE TEST")
    print("=" * 58)

    # 1. Generative AI in a critical GMP application
    gen = agent.assess_system(_gen_critical())
    check(
        "Generative in critical GMP is Annex 22 critical",
        gen.annex22_scope == Annex22Scope.CRITICAL.value,
        gen.annex22_scope,
    )
    check(
        "Generative in critical GMP raises a draft flag",
        any(
            "generative" in f.lower()
            for f in gen.annex22_flags
        ),
        str(gen.annex22_flags),
    )
    check(
        "Generative system owes transparency obligations",
        gen.ai_act_class == AIActClass.TRANSPARENCY.value,
        gen.ai_act_class,
    )
    check(
        "Critical application requires rigorous testing",
        gen.validation_rigour == ValidationRigour.RIGOROUS.value,
        gen.validation_rigour,
    )
    check(
        "Personal data pulls in the privacy control",
        "CTL-12" in gen.required_controls,
        str(gen.required_controls),
    )
    check(
        "Established controls are not reported as gaps",
        all(
            g["control_id"] not in ("CTL-01", "CTL-08")
            for g in gen.gaps
        ),
    )

    # 2. Continuous learning, autonomous, patient safety
    vis = agent.assess_system(_vision())
    check(
        "Autonomous line inspection is Annex 22 critical",
        vis.annex22_scope == Annex22Scope.CRITICAL.value,
        vis.annex22_scope,
    )
    check(
        "Continuous learning is flagged against draft scope",
        any(
            "continuously learning" in f.lower()
            for f in vis.annex22_flags
        ),
        str(vis.annex22_flags),
    )
    check(
        "Autonomy in a critical application is flagged",
        any(
            "autonomous" in f.lower()
            for f in vis.annex22_flags
        ),
        str(vis.annex22_flags),
    )
    check(
        "Continuous learning requires drift monitoring",
        "CTL-05" in vis.required_controls,
        str(vis.required_controls),
    )
    check(
        "In-house build maps to GAMP Category 5",
        "Category 5" in vis.gamp_category,
        vis.gamp_category,
    )
    check(
        "GMP-critical but low AI Act class is explained",
        bool(vis.divergence_note),
        vis.divergence_note,
    )

    # 3. HR screening: Annex III high risk, outside GMP
    hr = agent.assess_system(_hr())
    check(
        "HR screening is EU AI Act high risk",
        hr.ai_act_class == AIActClass.HIGH_RISK.value,
        hr.ai_act_class,
    )
    check(
        "High-risk Annex III date is attached",
        hr.ai_act_deadline == "2027-12-02",
        hr.ai_act_deadline,
    )
    check(
        "HR screening sits outside Annex 22 scope",
        hr.annex22_scope == Annex22Scope.OUT_OF_SCOPE.value,
        hr.annex22_scope,
    )
    check(
        "High risk requires bias and robustness testing",
        "CTL-11" in hr.required_controls,
        str(hr.required_controls),
    )

    # 4. Fully controlled system scores 100%
    full = _gen_critical()
    full.system_name = "FullyControlled"
    full.controls_in_place = list(CONTROL_SET.keys())
    done = agent.assess_system(full)
    check(
        "A fully controlled system scores 100%",
        done.readiness_score == 100.0,
        str(done.readiness_score),
    )
    check(
        "A fully controlled system reports no gaps",
        not done.gaps,
        str(len(done.gaps)),
    )

    # 5. Non-GxP admin tool
    admin = agent.assess_system(_admin())
    check(
        "Non-GxP admin tool is out of Annex 22 scope",
        admin.annex22_scope == Annex22Scope.OUT_OF_SCOPE.value,
        admin.annex22_scope,
    )
    check(
        "Non-EU system is outside the AI Act",
        admin.ai_act_class == AIActClass.OUT_OF_SCOPE.value,
        admin.ai_act_class,
    )
    check(
        "Out-of-scope tool still owes inventory registration",
        "CTL-16" in admin.required_controls,
        str(admin.required_controls),
    )
    check(
        "Out-of-scope tool needs only unscripted assurance",
        admin.validation_rigour
        == ValidationRigour.UNSCRIPTED.value,
        admin.validation_rigour,
    )

    # 6. Determinism
    systems = [_gen_critical(), _vision(), _hr(), _admin()]
    first = agent.assess_portfolio("Repro Ltd", systems)
    second = agent.assess_portfolio("Repro Ltd", systems)
    check(
        "The same inventory yields the same classification",
        [a["annex22_scope"] for a in first["assessments"]]
        == [a["annex22_scope"] for a in second["assessments"]]
        and first["portfolio_score"]
        == second["portfolio_score"],
    )
    check(
        "The roadmap is sequenced and cumulative",
        [r["sequence"] for r in first["roadmap"]]
        == list(range(1, len(first["roadmap"]) + 1)),
    )
    check(
        "P1 actions are sequenced ahead of P3 actions",
        all(
            first["roadmap"][i]["priority"]
            <= first["roadmap"][i + 1]["priority"]
            for i in range(len(first["roadmap"]) - 1)
        ),
    )
    check(
        "Obligation dates are grouped in date order",
        [
            c["applies_from"]
            for c in first["deadline_calendar"]
        ]
        == sorted(
            c["applies_from"]
            for c in first["deadline_calendar"]
        ),
    )

    # 7. Error handling
    try:
        agent.assess_portfolio("Empty Ltd", [])
        check("Empty inventory is rejected", False)
    except ReadinessError as exc:
        check(
            "Empty inventory is rejected with CSV-070",
            "CSV-070" in str(exc),
            str(exc),
        )

    bad = _gen_critical()
    bad.business_domain = "Not A Domain"
    try:
        agent.assess_system(bad)
        check("Invalid vocabulary is rejected", False)
    except InvalidSystemError as exc:
        check(
            "Invalid vocabulary is rejected with CSV-071",
            "CSV-071" in str(exc),
            str(exc),
        )

    missing_use = _gen_critical()
    missing_use.intended_use = "   "
    try:
        agent.assess_system(missing_use)
        check("Missing intended use is rejected", False)
    except InvalidSystemError as exc:
        check(
            "Missing intended use is rejected",
            "intended_use" in str(exc),
            str(exc),
        )

    unknown_ctl = _gen_critical()
    unknown_ctl.controls_in_place = ["CTL-99"]
    try:
        agent.assess_system(unknown_ctl)
        check("Unknown control ID is rejected", False)
    except InvalidSystemError as exc:
        check(
            "Unknown control ID is rejected",
            "CTL-99" in str(exc),
            str(exc),
        )

    # 8. Deliverable renders
    try:
        from utils.pdf_generator import (
            generate_readiness_report_pdf,
        )

        pdf = generate_readiness_report_pdf(
            report=first, signer_name="Smoke Test"
        )
        check(
            "Signed PDF deliverable renders",
            isinstance(pdf, (bytes, bytearray))
            and len(pdf) > 5000,
            f"{len(pdf)} bytes",
        )
    except ImportError:
        print("  SKIP  PDF render (fpdf2 not installed)")

    print("=" * 58)
    print(f"  All {PASSED} readiness smoke checks passed.")
    print()
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except AssertionError:
        print()
        print("  SMOKE TEST FAILED")
        sys.exit(1)
