"""
AI Readiness Agent Module.

Classifies an inventory of AI/ML systems against the regulatory
frameworks that now govern artificial intelligence in GxP
environments, and produces the complete deliverable set for an
AI Validation Readiness Sprint:

* EU GMP Annex 22 (Artificial Intelligence) scope + criticality
* EU AI Act risk class, regulatory role and obligation deadline
* ISPE GAMP AI Guide / GAMP 5 2nd Ed. software category
* CSA-aligned validation rigour recommendation
* Control gap analysis against a 16-control GxP AI control set
* Sequenced remediation roadmap with effort estimates
* Per-system and portfolio readiness scores

The engine is fully deterministic. No LLM, embedding or vector
store call is made, so a given inventory always yields an
identical classification. That is a validation prerequisite: an
assessment offered as regulatory evidence must itself be
reproducible to be defensible to an inspector.

Regulatory status is encoded in ``REG_STATUS`` and MUST be
reviewed before each engagement. At time of writing EU GMP
Annex 22 remained a draft, and the EU AI Act high-risk
application dates were amended by the Digital Omnibus.

:requirement: URS-53.1 - System shall classify AI systems
              against Annex 22, the EU AI Act and the GAMP AI
              Guide.
:requirement: URS-53.2 - System shall produce a deterministic,
              reproducible readiness assessment.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Tuple

from Agents.integrity_manager import log_audit_event


# ------------------------------------------------------------------
# Regulatory status register
#
# Every date and scope statement an engagement relies on is held
# here so that it can be reviewed, dated and cited rather than
# buried in logic. A ``status`` of "Draft" means the obligation
# is not yet law and must be presented to the client as such.
# ------------------------------------------------------------------

REG_STATUS: Dict[str, Dict[str, str]] = {
    "ANNEX_22": {
        "title": "EU GMP Annex 22 - Artificial Intelligence",
        "status": "Draft",
        "applies_from": "Not yet in force",
        "note": (
            "Public consultation closed October 2025. Final text "
            "expected to pass to the European Commission in Q4 "
            "2026. Scope and the generative-AI restriction may "
            "change in the final version."
        ),
        "verify_at": "EudraLex Volume 4 / EMA GMDP inspectors",
    },
    "AI_ACT_ANNEX_III": {
        "title": "EU AI Act - Annex III high-risk systems",
        "status": "In force, obligations deferred",
        "applies_from": "2027-12-02",
        "note": (
            "Date reflects the Digital Omnibus amendment "
            "deferring Annex III obligations. Confirm on EUR-Lex "
            "before relying on it in a client deliverable."
        ),
        "verify_at": "EUR-Lex / European Commission AI Act page",
    },
    "AI_ACT_ANNEX_I": {
        "title": "EU AI Act - Annex I product-embedded AI",
        "status": "In force, obligations deferred",
        "applies_from": "2027-08-02",
        "note": (
            "Applies to AI as a safety component of a product "
            "already subject to EU conformity assessment, "
            "including medical devices."
        ),
        "verify_at": "EUR-Lex / European Commission AI Act page",
    },
    "AI_ACT_TRANSPARENCY": {
        "title": "EU AI Act - transparency obligations",
        "status": "In force",
        "applies_from": "2025-08-02",
        "note": (
            "Disclosure that content or interaction is "
            "AI-generated or AI-mediated."
        ),
        "verify_at": "EUR-Lex",
    },
    "GAMP_AI_GUIDE": {
        "title": "ISPE GAMP Guide: Artificial Intelligence",
        "status": "Published",
        "applies_from": "Current",
        "note": (
            "Published by ISPE as a stand-alone guide for use "
            "alongside GAMP 5 Second Edition."
        ),
        "verify_at": "ispe.org",
    },
    "FDA_CSA": {
        "title": "FDA Computer Software Assurance guidance",
        "status": "Final",
        "applies_from": "2026-02-03",
        "note": (
            "Addresses production and quality-system software "
            "for devices. Pharmaceutical GxP systems apply it "
            "alongside GAMP 5 rather than in place of it."
        ),
        "verify_at": "fda.gov",
    },
    "FDA_EMA_AI_PRINCIPLES": {
        "title": (
            "FDA/EMA guiding principles for AI in drug "
            "development"
        ),
        "status": "Published",
        "applies_from": "2026-01-01",
        "note": (
            "Ten joint principles requiring human oversight "
            "proportionate to risk."
        ),
        "verify_at": "fda.gov / ema.europa.eu",
    },
    "PART_11": {
        "title": "21 CFR Part 11 / EU GMP Annex 11",
        "status": "Final",
        "applies_from": "Current",
        "note": (
            "Electronic records and signatures. Applies to AI "
            "systems that create, modify or retain GxP records."
        ),
        "verify_at": "ecfr.gov / EudraLex Volume 4",
    },
}


# ------------------------------------------------------------------
# Exceptions
# ------------------------------------------------------------------


class ReadinessError(Exception):
    """
    Base exception for AI readiness assessment failures.

    Error code: CSV-070 - Readiness assessment failed.
    """

    error_code = "CSV-070"


class InvalidSystemError(ReadinessError):
    """
    Raised when an intake record is missing required fields or
    carries a value outside the controlled vocabulary.

    Error code: CSV-071 - AI system intake record invalid.
    """

    error_code = "CSV-071"


# ------------------------------------------------------------------
# Controlled vocabularies
# ------------------------------------------------------------------


class GxPImpact(Enum):
    """GxP impact of the AI system output."""

    DIRECT = "GxP Direct"
    INDIRECT = "GxP Indirect"
    NONE = "Non-GxP"


class ModelType(Enum):
    """Technical nature of the model."""

    RULES = "Deterministic Rules"
    CLASSICAL_ML = "Classical ML"
    DEEP_LEARNING = "Deep Learning"
    GENERATIVE = "Generative AI / LLM"
    AGENTIC = "Agentic (LLM + tools)"


class LearningMode(Enum):
    """Whether the deployed model changes after release."""

    STATIC = "Static (locked)"
    PERIODIC_RETRAIN = "Periodically retrained"
    CONTINUOUS = "Continuously learning"


class AutonomyLevel(Enum):
    """Degree of human involvement in the decision."""

    HUMAN_IN_LOOP = "Human in the loop"
    HUMAN_ON_LOOP = "Human on the loop"
    AUTONOMOUS = "Autonomous"


class SupplierType(Enum):
    """Provenance of the software."""

    IN_HOUSE = "In-house developed"
    COTS = "COTS (unconfigured)"
    COTS_CONFIGURED = "COTS (configured)"
    SAAS = "Multi-tenant SaaS"
    FOUNDATION_API = "Foundation model API"


class BusinessDomain(Enum):
    """Where in the business the system is used."""

    MANUFACTURING_CONTROL = "Manufacturing control"
    BATCH_RELEASE = "Batch release / disposition"
    QC_TESTING = "QC laboratory / testing"
    QMS_DEVIATION = "QMS / deviation / CAPA"
    PHARMACOVIGILANCE = "Pharmacovigilance"
    CLINICAL = "Clinical development"
    REGULATORY_AFFAIRS = "Regulatory affairs"
    SUPPLY_CHAIN = "Supply chain / warehouse"
    DEVICE_COMPONENT = "Medical device component"
    HR_RECRUITMENT = "HR / recruitment"
    IT_OPERATIONS = "IT operations"
    COMMERCIAL = "Commercial / marketing"
    ADMINISTRATIVE = "Administrative / back office"


class RegulatoryRole(Enum):
    """Role under the EU AI Act."""

    PROVIDER = "Provider"
    DEPLOYER = "Deployer"
    BOTH = "Provider and Deployer"


class Annex22Scope(Enum):
    """Annex 22 scope determination."""

    CRITICAL = "In scope - critical application"
    NON_CRITICAL = "In scope - non-critical application"
    OUT_OF_SCOPE = "Out of scope"


class AIActClass(Enum):
    """EU AI Act risk classification."""

    PROHIBITED = "Prohibited practice"
    HIGH_RISK = "High risk"
    TRANSPARENCY = "Limited risk - transparency only"
    MINIMAL = "Minimal risk"
    OUT_OF_SCOPE = "Out of scope"


class GAMPCategory(Enum):
    """GAMP 5 software category."""

    CAT_1 = "Category 1 - Infrastructure"
    CAT_3 = "Category 3 - Non-configured"
    CAT_4 = "Category 4 - Configured"
    CAT_5 = "Category 5 - Custom"


class ValidationRigour(Enum):
    """CSA-aligned assurance effort."""

    UNSCRIPTED = "Unscripted / supplier evidence"
    HYBRID = "Hybrid (targeted scripted + unscripted)"
    RIGOROUS = "Rigorous scripted (OQ and UAT)"


class GapSeverity(Enum):
    """Severity of a missing control."""

    CRITICAL = "Critical"
    MAJOR = "Major"
    MINOR = "Minor"


class Priority(Enum):
    """Remediation sequencing band."""

    P1 = "P1 - Before next inspection"
    P2 = "P2 - Before obligation date"
    P3 = "P3 - Continuous improvement"


# ------------------------------------------------------------------
# Domains treated as critical GMP / GxP applications
# ------------------------------------------------------------------

_CRITICAL_DOMAINS = {
    BusinessDomain.MANUFACTURING_CONTROL,
    BusinessDomain.BATCH_RELEASE,
    BusinessDomain.QC_TESTING,
    BusinessDomain.PHARMACOVIGILANCE,
    BusinessDomain.DEVICE_COMPONENT,
}

_GXP_DOMAINS = _CRITICAL_DOMAINS | {
    BusinessDomain.QMS_DEVIATION,
    BusinessDomain.CLINICAL,
    BusinessDomain.REGULATORY_AFFAIRS,
    BusinessDomain.SUPPLY_CHAIN,
}

# Annex III of the EU AI Act, as it bears on life sciences.
_AI_ACT_ANNEX_III_DOMAINS = {
    BusinessDomain.HR_RECRUITMENT,
    BusinessDomain.CLINICAL,
}

# Annex I: AI as a safety component of a CE-marked product.
_AI_ACT_ANNEX_I_DOMAINS = {
    BusinessDomain.DEVICE_COMPONENT,
}


# ------------------------------------------------------------------
# GxP AI control set
# ------------------------------------------------------------------


@dataclass(frozen=True)
class Control:
    """
    One control in the GxP AI control set.

    ``weight`` drives the readiness score; ``effort_days`` is the
    planning estimate used to size the remediation roadmap.

    :requirement: URS-53.3 - Maintain a weighted GxP AI control
                  set with regulatory anchors.
    """

    control_id: str
    name: str
    weight: int
    effort_days: float
    owner: str
    anchors: Tuple[str, ...]

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialise the control for report rendering.

        :return: Dict of the control fields.
        :requirement: URS-53.3 - Weighted GxP AI control set.
        """
        data = asdict(self)
        data["anchors"] = list(self.anchors)
        return data


CONTROL_SET: Dict[str, Control] = {
    c.control_id: c
    for c in (
        Control(
            "CTL-01",
            "Documented intended use and operational boundaries",
            weight=5,
            effort_days=2.0,
            owner="System Owner",
            anchors=("GAMP AI Guide", "FDA/EMA Principle 1"),
        ),
        Control(
            "CTL-02",
            "Human oversight proportionate to risk",
            weight=5,
            effort_days=3.0,
            owner="Process Owner",
            anchors=(
                "Annex 22 (draft)",
                "EU AI Act Art. 14",
                "FDA/EMA Principles",
            ),
        ),
        Control(
            "CTL-03",
            "Training and input data governance with provenance",
            weight=5,
            effort_days=5.0,
            owner="Data Owner",
            anchors=("Annex 22 (draft)", "EU AI Act Art. 10"),
        ),
        Control(
            "CTL-04",
            "Documented model acceptance criteria and test set",
            weight=5,
            effort_days=4.0,
            owner="Validation Lead",
            anchors=("GAMP AI Guide", "FDA CSA", "Annex 22"),
        ),
        Control(
            "CTL-05",
            "Ongoing performance monitoring and drift detection",
            weight=4,
            effort_days=5.0,
            owner="System Owner",
            anchors=("Annex 22 (draft)", "EU AI Act Art. 72"),
        ),
        Control(
            "CTL-06",
            "Model change control and re-validation triggers",
            weight=5,
            effort_days=3.0,
            owner="QA",
            anchors=("GAMP 5", "Annex 22 (draft)"),
        ),
        Control(
            "CTL-07",
            "Decision traceability and explainability record",
            weight=4,
            effort_days=4.0,
            owner="System Owner",
            anchors=("Annex 22 (draft)", "EU AI Act Art. 13"),
        ),
        Control(
            "CTL-08",
            "Part 11 / Annex 11 compliant audit trail",
            weight=5,
            effort_days=3.0,
            owner="QA",
            anchors=("21 CFR Part 11", "EU GMP Annex 11"),
        ),
        Control(
            "CTL-09",
            "Electronic signature controls",
            weight=3,
            effort_days=2.0,
            owner="QA",
            anchors=("21 CFR Part 11 Subpart C",),
        ),
        Control(
            "CTL-10",
            "Supplier assessment and vendor evidence package",
            weight=4,
            effort_days=3.0,
            owner="Procurement / QA",
            anchors=("GAMP 5 Appendix M2", "FDA CSA"),
        ),
        Control(
            "CTL-11",
            "Bias, robustness and adversarial testing",
            weight=3,
            effort_days=5.0,
            owner="Validation Lead",
            anchors=("EU AI Act Art. 15", "GAMP AI Guide"),
        ),
        Control(
            "CTL-12",
            "Privacy basis and data protection assessment",
            weight=3,
            effort_days=3.0,
            owner="DPO",
            anchors=("GDPR Art. 35",),
        ),
        Control(
            "CTL-13",
            "Fallback procedure on model failure",
            weight=4,
            effort_days=2.0,
            owner="Process Owner",
            anchors=("Annex 22 (draft)", "GAMP 5"),
        ),
        Control(
            "CTL-14",
            "Role-based access control",
            weight=3,
            effort_days=2.0,
            owner="IT Security",
            anchors=("21 CFR Part 11", "EU GMP Annex 11"),
        ),
        Control(
            "CTL-15",
            "Periodic review and revalidation schedule",
            weight=3,
            effort_days=1.5,
            owner="QA",
            anchors=("GAMP 5", "EU GMP Chapter 4"),
        ),
        Control(
            "CTL-16",
            "AI inventory registration and risk classification",
            weight=5,
            effort_days=1.0,
            owner="QA",
            anchors=(
                "EU AI Act Art. 49",
                "Annex 22 (draft)",
            ),
        ),
    )
}

# Baseline controls expected of any in-scope GxP AI system.
_BASELINE_CONTROLS = (
    "CTL-01",
    "CTL-04",
    "CTL-06",
    "CTL-08",
    "CTL-14",
    "CTL-15",
    "CTL-16",
)


# ------------------------------------------------------------------
# Intake and result structures
# ------------------------------------------------------------------


@dataclass
class AISystemIntake:
    """
    One row of the client AI inventory.

    Every field is answerable by a system or process owner in a
    short interview, which is what makes a two-week sprint
    deliverable.

    :requirement: URS-53.4 - Accept a structured AI system
                  inventory as assessment input.
    """

    system_name: str
    intended_use: str
    business_domain: str
    gxp_impact: str
    model_type: str
    learning_mode: str
    autonomy_level: str
    supplier: str
    supplier_type: str
    patient_safety_impact: bool = False
    eu_market: bool = False
    regulatory_role: str = RegulatoryRole.DEPLOYER.value
    personal_data: bool = False
    decision_scope: str = ""
    training_data_provenance: str = ""
    controls_in_place: List[str] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialise the intake record.

        :return: Dict of the intake fields.
        :requirement: URS-53.4 - Structured inventory input.
        """
        return asdict(self)


@dataclass
class ControlGap:
    """
    A required control that the system does not yet satisfy.

    :requirement: URS-53.8 - Produce a control gap list with
                  severity and remediation action.
    """

    control_id: str
    control_name: str
    severity: str
    rationale: str
    remediation_action: str
    priority: str
    effort_days: float
    owner: str
    anchors: List[str]

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialise the gap for report rendering.

        :return: Dict of the gap fields.
        :requirement: URS-53.8 - Control gap list.
        """
        return asdict(self)


@dataclass
class SystemAssessment:
    """
    The complete classification of one AI system.

    :requirement: URS-53.1 - Classify AI systems against
                  Annex 22, the EU AI Act and the GAMP AI Guide.
    """

    system_name: str
    intended_use: str
    business_domain: str
    annex22_scope: str
    annex22_flags: List[str]
    ai_act_class: str
    ai_act_basis: str
    ai_act_role: str
    ai_act_deadline: str
    gamp_category: str
    ai_subtype: str
    divergence_note: str
    validation_rigour: str
    rigour_rationale: str
    required_controls: List[str]
    satisfied_controls: List[str]
    gaps: List[Dict[str, Any]]
    readiness_score: float
    risk_weight: int
    remediation_days: float

    def to_dict(self) -> Dict[str, Any]:
        """
        Serialise the assessment.

        :return: Dict of the assessment fields.
        :requirement: URS-53.1 - AI system classification.
        """
        return asdict(self)


# ------------------------------------------------------------------
# Readiness Agent
# ------------------------------------------------------------------


class ReadinessAgent:
    """
    Deterministic classification engine for the AI Validation
    Readiness Sprint.

    Usage::

        agent = ReadinessAgent()
        report = agent.assess_portfolio(
            client_name="Acme Pharma",
            systems=[intake_1, intake_2],
        )

    :requirement: URS-53.1 - Classify AI systems against
                  Annex 22, the EU AI Act and the GAMP AI Guide.
    """

    #: Risk weight applied when aggregating the portfolio score.
    RISK_WEIGHTS: Dict[str, int] = {
        Annex22Scope.CRITICAL.value: 3,
        Annex22Scope.NON_CRITICAL.value: 2,
        Annex22Scope.OUT_OF_SCOPE.value: 1,
    }

    # -- Validation -------------------------------------------

    @staticmethod
    def _coerce(
        value: str,
        enum_cls: Any,
        field_name: str,
        system_name: str,
    ) -> Any:
        """Resolve a string to an enum member or raise."""
        for member in enum_cls:
            if member.value == value or member.name == value:
                return member
        allowed = ", ".join(m.value for m in enum_cls)
        raise InvalidSystemError(
            f"{InvalidSystemError.error_code}: system "
            f"'{system_name}' has invalid {field_name} "
            f"'{value}'. Allowed values: {allowed}"
        )

    def _validate(
        self, intake: AISystemIntake
    ) -> Dict[str, Any]:
        """Validate an intake record and resolve its enums."""
        if not intake.system_name or not intake.system_name.strip():
            raise InvalidSystemError(
                f"{InvalidSystemError.error_code}: "
                "system_name is required."
            )
        if not intake.intended_use or not intake.intended_use.strip():
            raise InvalidSystemError(
                f"{InvalidSystemError.error_code}: system "
                f"'{intake.system_name}' is missing "
                "intended_use. Intended use is the anchor for "
                "every downstream classification."
            )
        name = intake.system_name
        unknown = [
            c
            for c in intake.controls_in_place
            if c not in CONTROL_SET
        ]
        if unknown:
            raise InvalidSystemError(
                f"{InvalidSystemError.error_code}: system "
                f"'{name}' lists unknown control IDs: "
                f"{', '.join(unknown)}"
            )
        return {
            "domain": self._coerce(
                intake.business_domain,
                BusinessDomain,
                "business_domain",
                name,
            ),
            "gxp": self._coerce(
                intake.gxp_impact, GxPImpact, "gxp_impact", name
            ),
            "model": self._coerce(
                intake.model_type, ModelType, "model_type", name
            ),
            "learning": self._coerce(
                intake.learning_mode,
                LearningMode,
                "learning_mode",
                name,
            ),
            "autonomy": self._coerce(
                intake.autonomy_level,
                AutonomyLevel,
                "autonomy_level",
                name,
            ),
            "supplier": self._coerce(
                intake.supplier_type,
                SupplierType,
                "supplier_type",
                name,
            ),
            "role": self._coerce(
                intake.regulatory_role,
                RegulatoryRole,
                "regulatory_role",
                name,
            ),
        }

    # -- Annex 22 ---------------------------------------------

    def classify_annex22(
        self,
        intake: AISystemIntake,
        resolved: Dict[str, Any],
    ) -> Tuple[Annex22Scope, List[str]]:
        """
        Determine EU GMP Annex 22 scope and raise draft flags.

        Annex 22 bites where AI influences a GMP-regulated
        decision. The draft text addresses static models and
        does not permit generative AI in critical applications,
        so both are flagged rather than silently accepted.

        :param intake: The AI system inventory record.
        :param resolved: Enum members resolved from the intake.
        :return: Tuple of (scope, list of flag statements).
        :requirement: URS-53.5 - Determine Annex 22 scope and
                      criticality.
        """
        gxp = resolved["gxp"]
        domain = resolved["domain"]
        model = resolved["model"]
        learning = resolved["learning"]
        autonomy = resolved["autonomy"]
        flags: List[str] = []

        if gxp is GxPImpact.NONE and domain not in _GXP_DOMAINS:
            return Annex22Scope.OUT_OF_SCOPE, flags

        is_critical = (
            gxp is GxPImpact.DIRECT
            or intake.patient_safety_impact
            or domain in _CRITICAL_DOMAINS
        )
        scope = (
            Annex22Scope.CRITICAL
            if is_critical
            else Annex22Scope.NON_CRITICAL
        )

        if is_critical and model in (
            ModelType.GENERATIVE,
            ModelType.AGENTIC,
        ):
            flags.append(
                "Generative or agentic AI used in a critical "
                "GMP application. The draft Annex 22 does not "
                "permit this; the use case needs a documented "
                "alternative, a reclassification of criticality, "
                "or a deterministic guardrail layer that makes "
                "the GMP decision outside the model."
            )
        if is_critical and learning is LearningMode.CONTINUOUS:
            flags.append(
                "Continuously learning model in a critical "
                "application. The draft Annex 22 addresses "
                "static models; a locked-version strategy with "
                "change control is required."
            )
        if learning is LearningMode.PERIODIC_RETRAIN:
            flags.append(
                "Periodic retraining requires a defined "
                "re-validation trigger and acceptance criteria "
                "for each released model version."
            )
        if is_critical and autonomy is AutonomyLevel.AUTONOMOUS:
            flags.append(
                "Autonomous operation in a critical "
                "application. Human oversight proportionate to "
                "risk is expected by both the draft Annex 22 "
                "and the joint FDA/EMA principles."
            )
        return scope, flags

    # -- EU AI Act --------------------------------------------

    def classify_ai_act(
        self,
        intake: AISystemIntake,
        resolved: Dict[str, Any],
    ) -> Tuple[AIActClass, str, str]:
        """
        Classify the system under the EU AI Act.

        :param intake: The AI system inventory record.
        :param resolved: Enum members resolved from the intake.
        :return: Tuple of (class, basis text, applies-from date).
        :requirement: URS-53.6 - Classify systems under the EU
                      AI Act and state the obligation date.
        """
        domain = resolved["domain"]
        model = resolved["model"]

        if not intake.eu_market:
            return (
                AIActClass.OUT_OF_SCOPE,
                "System is not placed on or used in the EU "
                "market. Confirm this with Legal; the Act "
                "reaches non-EU providers whose output is used "
                "in the Union.",
                "n/a",
            )

        if domain in _AI_ACT_ANNEX_I_DOMAINS:
            return (
                AIActClass.HIGH_RISK,
                "AI acting as a safety component of a product "
                "subject to EU conformity assessment "
                "(Annex I). Conformity assessment of the AI "
                "runs with the product route.",
                REG_STATUS["AI_ACT_ANNEX_I"]["applies_from"],
            )

        if domain is BusinessDomain.HR_RECRUITMENT:
            return (
                AIActClass.HIGH_RISK,
                "Employment and worker-management use case "
                "listed in Annex III. Note that emotion "
                "inference in the workplace is a prohibited "
                "practice, not merely high risk.",
                REG_STATUS["AI_ACT_ANNEX_III"]["applies_from"],
            )

        if (
            domain is BusinessDomain.CLINICAL
            and intake.patient_safety_impact
        ):
            return (
                AIActClass.HIGH_RISK,
                "Clinical use case with patient safety impact. "
                "Assess against Annex III and, where the system "
                "is a device component, the Annex I route.",
                REG_STATUS["AI_ACT_ANNEX_III"]["applies_from"],
            )

        if model in (ModelType.GENERATIVE, ModelType.AGENTIC):
            return (
                AIActClass.TRANSPARENCY,
                "Generative system interacting with people or "
                "producing content. Transparency and "
                "AI-disclosure obligations apply even where the "
                "use case is not high risk.",
                REG_STATUS["AI_ACT_TRANSPARENCY"][
                    "applies_from"
                ],
            )

        return (
            AIActClass.MINIMAL,
            "No Annex I or Annex III trigger identified. "
            "Minimal-risk systems carry no mandatory "
            "obligations, but inventory registration remains "
            "good practice.",
            "n/a",
        )

    # -- GAMP -------------------------------------------------

    def classify_gamp(
        self, resolved: Dict[str, Any]
    ) -> Tuple[GAMPCategory, str]:
        """
        Map the system to a GAMP 5 category and AI subtype.

        :param resolved: Enum members resolved from the intake.
        :return: Tuple of (GAMP category, AI subtype label).
        :requirement: URS-53.7 - Assign a GAMP category and AI
                      subtype per the GAMP AI Guide.
        """
        supplier = resolved["supplier"]
        model = resolved["model"]
        learning = resolved["learning"]

        if supplier is SupplierType.IN_HOUSE:
            category = GAMPCategory.CAT_5
        elif supplier is SupplierType.FOUNDATION_API:
            category = GAMPCategory.CAT_5
        elif supplier in (
            SupplierType.COTS_CONFIGURED,
            SupplierType.SAAS,
        ):
            category = GAMPCategory.CAT_4
        else:
            category = GAMPCategory.CAT_3

        if model is ModelType.RULES:
            subtype = "Deterministic, non-learning logic"
        elif model is ModelType.AGENTIC:
            subtype = (
                "Agentic AI: non-deterministic planning with "
                "tool execution"
            )
        elif model is ModelType.GENERATIVE:
            subtype = "Generative AI: non-deterministic output"
        elif learning is LearningMode.CONTINUOUS:
            subtype = "Dynamic machine learning (unlocked)"
        else:
            subtype = "Static machine learning (locked model)"
        return category, subtype

    # -- Framework divergence ---------------------------------

    @staticmethod
    def divergence_note(
        scope: Annex22Scope, ai_act: AIActClass
    ) -> str:
        """
        Explain a mismatch between the two frameworks.

        The frameworks ask different questions, and a system can
        be critical under one and unregulated under the other.
        Stating that up front prevents a client from assuming a
        low AI Act class reduces their GMP obligation, or that a
        high one creates a GMP obligation that does not exist.

        :param scope: Annex 22 scope determination.
        :param ai_act: EU AI Act classification.
        :return: Explanatory text, or an empty string.
        :requirement: URS-53.12 - Explain divergence between
                      Annex 22 and EU AI Act classifications.
        """
        gmp_critical = scope is Annex22Scope.CRITICAL
        act_low = ai_act in (
            AIActClass.MINIMAL,
            AIActClass.TRANSPARENCY,
            AIActClass.OUT_OF_SCOPE,
        )
        if gmp_critical and act_low:
            return (
                "Critical under GMP, low risk under the EU AI "
                "Act. The two frameworks ask different "
                "questions: the AI Act lists specific societal "
                "use cases, while Annex 22 follows product "
                "quality and patient safety. The low AI Act "
                "class does not reduce the GMP validation "
                "obligation, which is the binding one here."
            )
        if (
            scope is Annex22Scope.OUT_OF_SCOPE
            and ai_act is AIActClass.HIGH_RISK
        ):
            return (
                "High risk under the EU AI Act but outside GMP "
                "scope. Obligations here are owned by Legal and "
                "the business function rather than by GMP QA, "
                "though the evidence they require overlaps "
                "heavily with validation practice."
            )
        return ""

    # -- Validation rigour ------------------------------------

    def determine_rigour(
        self,
        scope: Annex22Scope,
        ai_act: AIActClass,
        resolved: Dict[str, Any],
    ) -> Tuple[ValidationRigour, str]:
        """
        Recommend CSA-aligned assurance effort.

        :param scope: Annex 22 scope determination.
        :param ai_act: EU AI Act classification.
        :param resolved: Enum members resolved from the intake.
        :return: Tuple of (rigour, rationale text).
        :requirement: URS-53.9 - Recommend CSA-aligned
                      validation rigour per system.
        """
        model = resolved["model"]
        non_deterministic = model in (
            ModelType.GENERATIVE,
            ModelType.AGENTIC,
            ModelType.DEEP_LEARNING,
        )

        if (
            scope is Annex22Scope.CRITICAL
            or ai_act is AIActClass.HIGH_RISK
        ):
            return (
                ValidationRigour.RIGOROUS,
                "Critical GMP application or high-risk "
                "classification. Rigorous scripted testing with "
                "OQ and UAT, and recorded acceptance criteria "
                "for model performance, not only for functional "
                "behaviour.",
            )
        if scope is Annex22Scope.NON_CRITICAL:
            if non_deterministic:
                return (
                    ValidationRigour.HYBRID,
                    "Non-critical application but "
                    "non-deterministic output. Hybrid approach: "
                    "scripted checks on the guardrails and the "
                    "record trail, unscripted assurance on the "
                    "model output against a fixed evaluation "
                    "set.",
                )
            return (
                ValidationRigour.HYBRID,
                "Non-critical GxP application. Hybrid approach "
                "per FDA CSA: targeted scripted testing of the "
                "GxP-relevant functions, unscripted assurance "
                "elsewhere.",
            )
        return (
            ValidationRigour.UNSCRIPTED,
            "No GxP impact identified. Unscripted assurance or "
            "supplier-provided evidence is proportionate under "
            "FDA CSA.",
        )

    # -- Controls ---------------------------------------------

    def required_controls(
        self,
        intake: AISystemIntake,
        resolved: Dict[str, Any],
        scope: Annex22Scope,
        ai_act: AIActClass,
    ) -> List[str]:
        """
        Determine which controls this system must satisfy.

        :param intake: The AI system inventory record.
        :param resolved: Enum members resolved from the intake.
        :param scope: Annex 22 scope determination.
        :param ai_act: EU AI Act classification.
        :return: Sorted list of required control IDs.
        :requirement: URS-53.10 - Derive the required control
                      set from the system classification.
        """
        if scope is Annex22Scope.OUT_OF_SCOPE and ai_act in (
            AIActClass.MINIMAL,
            AIActClass.OUT_OF_SCOPE,
        ):
            return ["CTL-01", "CTL-16"]

        required = set(_BASELINE_CONTROLS)
        required.update({"CTL-02", "CTL-03", "CTL-10"})

        if scope is Annex22Scope.CRITICAL:
            required.update(
                {"CTL-05", "CTL-07", "CTL-09", "CTL-13"}
            )
        if ai_act is AIActClass.HIGH_RISK:
            required.update(
                {"CTL-05", "CTL-07", "CTL-11", "CTL-13"}
            )
        if resolved["model"] in (
            ModelType.GENERATIVE,
            ModelType.AGENTIC,
            ModelType.DEEP_LEARNING,
        ):
            required.update({"CTL-07", "CTL-11"})
        if resolved["learning"] is not LearningMode.STATIC:
            required.update({"CTL-05", "CTL-06"})
        if resolved["autonomy"] is not AutonomyLevel.HUMAN_IN_LOOP:
            required.update({"CTL-02", "CTL-13"})
        if intake.personal_data:
            required.add("CTL-12")
        if resolved["supplier"] in (
            SupplierType.SAAS,
            SupplierType.FOUNDATION_API,
            SupplierType.COTS,
            SupplierType.COTS_CONFIGURED,
        ):
            required.add("CTL-10")
        return sorted(required)

    @staticmethod
    def _gap_severity(
        scope: Annex22Scope,
        ai_act: AIActClass,
        control: Control,
    ) -> GapSeverity:
        """Grade a missing control by system exposure."""
        high = (
            scope is Annex22Scope.CRITICAL
            or ai_act is AIActClass.HIGH_RISK
        )
        if high and control.weight >= 5:
            return GapSeverity.CRITICAL
        if high or control.weight >= 5:
            return GapSeverity.MAJOR
        return GapSeverity.MINOR

    @staticmethod
    def _priority(severity: GapSeverity) -> Priority:
        """Map gap severity to a remediation band."""
        if severity is GapSeverity.CRITICAL:
            return Priority.P1
        if severity is GapSeverity.MAJOR:
            return Priority.P2
        return Priority.P3

    def _build_gaps(
        self,
        intake: AISystemIntake,
        required: List[str],
        scope: Annex22Scope,
        ai_act: AIActClass,
    ) -> List[ControlGap]:
        """Build the gap list for one system."""
        in_place = set(intake.controls_in_place)
        gaps: List[ControlGap] = []
        for control_id in required:
            if control_id in in_place:
                continue
            control = CONTROL_SET[control_id]
            severity = self._gap_severity(scope, ai_act, control)
            gaps.append(
                ControlGap(
                    control_id=control.control_id,
                    control_name=control.name,
                    severity=severity.value,
                    rationale=(
                        f"Required because the system is "
                        f"classified {scope.value} under "
                        f"Annex 22 and {ai_act.value} under the "
                        f"EU AI Act."
                    ),
                    remediation_action=(
                        f"Establish and document: {control.name}"
                    ),
                    priority=self._priority(severity).value,
                    effort_days=control.effort_days,
                    owner=control.owner,
                    anchors=list(control.anchors),
                )
            )
        return gaps

    # -- Scoring ----------------------------------------------

    @staticmethod
    def _score(
        required: List[str], in_place: List[str]
    ) -> float:
        """Weighted percentage of required controls satisfied."""
        if not required:
            return 100.0
        total = sum(
            CONTROL_SET[c].weight for c in required
        )
        met = sum(
            CONTROL_SET[c].weight
            for c in required
            if c in set(in_place)
        )
        return round(100.0 * met / total, 1) if total else 100.0

    # -- Per-system assessment --------------------------------

    def assess_system(
        self, intake: AISystemIntake
    ) -> SystemAssessment:
        """
        Classify one AI system and build its gap list.

        :param intake: The AI system inventory record.
        :return: The completed SystemAssessment.
        :raises InvalidSystemError: If the record is invalid.
        :requirement: URS-53.1 - Classify AI systems against
                      Annex 22, the EU AI Act and the GAMP AI
                      Guide.
        """
        resolved = self._validate(intake)
        scope, flags = self.classify_annex22(intake, resolved)
        ai_act, basis, deadline = self.classify_ai_act(
            intake, resolved
        )
        category, subtype = self.classify_gamp(resolved)
        rigour, rationale = self.determine_rigour(
            scope, ai_act, resolved
        )
        required = self.required_controls(
            intake, resolved, scope, ai_act
        )
        gaps = self._build_gaps(
            intake, required, scope, ai_act
        )
        satisfied = [
            c for c in required if c in set(intake.controls_in_place)
        ]
        return SystemAssessment(
            system_name=intake.system_name,
            intended_use=intake.intended_use,
            business_domain=intake.business_domain,
            annex22_scope=scope.value,
            annex22_flags=flags,
            ai_act_class=ai_act.value,
            ai_act_basis=basis,
            ai_act_role=resolved["role"].value,
            ai_act_deadline=deadline,
            gamp_category=category.value,
            ai_subtype=subtype,
            divergence_note=self.divergence_note(
                scope, ai_act
            ),
            validation_rigour=rigour.value,
            rigour_rationale=rationale,
            required_controls=required,
            satisfied_controls=satisfied,
            gaps=[g.to_dict() for g in gaps],
            readiness_score=self._score(
                required, intake.controls_in_place
            ),
            risk_weight=self.RISK_WEIGHTS[scope.value],
            remediation_days=round(
                sum(g.effort_days for g in gaps), 1
            ),
        )

    # -- Portfolio assessment ---------------------------------

    def assess_portfolio(
        self,
        client_name: str,
        systems: List[AISystemIntake],
        assessor: str = "SYSTEM",
    ) -> Dict[str, Any]:
        """
        Assess a full AI inventory and build the sprint report.

        This is the single entry point for the AI Validation
        Readiness Sprint deliverable.

        :param client_name: Client or site name for the report.
        :param systems: The AI inventory records to assess.
        :param assessor: User ID recorded in the audit trail.
        :return: The portfolio readiness report dict.
        :raises ReadinessError: If the inventory is empty.
        :requirement: URS-53.11 - Produce a portfolio readiness
                      report with score, findings and roadmap.
        """
        if not systems:
            raise ReadinessError(
                f"{ReadinessError.error_code}: the inventory is "
                "empty. At least one AI system is required."
            )
        try:
            assessments = [
                self.assess_system(s) for s in systems
            ]
        except InvalidSystemError as exc:
            log_audit_event(
                agent_name="ReadinessAgent",
                action="AI_READINESS_ASSESSMENT_FAILED",
                user_id=assessor,
                decision_logic=(
                    f"Readiness assessment for {client_name} "
                    f"failed validation: {exc}"
                ),
            )
            raise

        report = {
            "client_name": client_name,
            "assessment_id": self._assessment_id(client_name),
            "generated_at": datetime.now(
                timezone.utc
            ).isoformat(),
            "systems_assessed": len(assessments),
            "portfolio_score": self._portfolio_score(
                assessments
            ),
            "distribution": self._distribution(assessments),
            "critical_findings": self._critical_findings(
                assessments
            ),
            "roadmap": self._roadmap(assessments),
            "deadline_calendar": self._deadline_calendar(
                assessments
            ),
            "total_remediation_days": round(
                sum(a.remediation_days for a in assessments), 1
            ),
            "regulatory_basis": REG_STATUS,
            "control_set": [
                c.to_dict() for c in CONTROL_SET.values()
            ],
            "assessments": [a.to_dict() for a in assessments],
        }

        log_audit_event(
            agent_name="ReadinessAgent",
            action="AI_READINESS_PORTFOLIO_ASSESSED",
            user_id=assessor,
            decision_logic=(
                f"Assessed {len(assessments)} AI systems for "
                f"{client_name}. Portfolio readiness "
                f"{report['portfolio_score']}%, "
                f"{len(report['critical_findings'])} critical "
                f"findings, "
                f"{report['total_remediation_days']} "
                "remediation days estimated."
            ),
            thought_process={
                "inputs": {
                    "client_name": client_name,
                    "systems": [s.system_name for s in systems],
                },
                "steps": [
                    "Validated intake records against the "
                    "controlled vocabularies",
                    "Determined Annex 22 scope and criticality "
                    "per system",
                    "Classified each system under the EU AI Act "
                    "and resolved its obligation date",
                    "Mapped GAMP category and AI subtype",
                    "Derived the required control set and "
                    "computed weighted gap scores",
                    "Sequenced remediation by priority then "
                    "effort",
                ],
                "outputs": {
                    "portfolio_score": report[
                        "portfolio_score"
                    ],
                    "distribution": report["distribution"],
                    "critical_findings": len(
                        report["critical_findings"]
                    ),
                },
            },
        )
        return report

    # -- Portfolio helpers ------------------------------------

    @staticmethod
    def _assessment_id(client_name: str) -> str:
        """Build a human-readable assessment identifier."""
        slug = "".join(
            ch for ch in client_name.upper() if ch.isalnum()
        )[:8]
        stamp = datetime.now(timezone.utc).strftime(
            "%Y%m%dT%H%M%SZ"
        )
        return f"AIRA-{slug or 'CLIENT'}-{stamp}"

    @staticmethod
    def _portfolio_score(
        assessments: List[SystemAssessment],
    ) -> float:
        """Risk-weighted mean of the per-system scores."""
        total_weight = sum(a.risk_weight for a in assessments)
        if not total_weight:
            return 100.0
        weighted = sum(
            a.readiness_score * a.risk_weight
            for a in assessments
        )
        return round(weighted / total_weight, 1)

    @staticmethod
    def _distribution(
        assessments: List[SystemAssessment],
    ) -> Dict[str, Dict[str, int]]:
        """Count systems by Annex 22 scope and AI Act class."""
        annex: Dict[str, int] = {}
        act: Dict[str, int] = {}
        rigour: Dict[str, int] = {}
        for a in assessments:
            annex[a.annex22_scope] = (
                annex.get(a.annex22_scope, 0) + 1
            )
            act[a.ai_act_class] = act.get(a.ai_act_class, 0) + 1
            rigour[a.validation_rigour] = (
                rigour.get(a.validation_rigour, 0) + 1
            )
        return {
            "annex22_scope": annex,
            "ai_act_class": act,
            "validation_rigour": rigour,
        }

    @staticmethod
    def _critical_findings(
        assessments: List[SystemAssessment],
    ) -> List[Dict[str, str]]:
        """
        Extract the findings that would surface in an
        inspection, ordered so the worst is first.
        """
        findings: List[Dict[str, str]] = []
        for a in assessments:
            for flag in a.annex22_flags:
                findings.append(
                    {
                        "system_name": a.system_name,
                        "type": "Annex 22 (draft) flag",
                        "detail": flag,
                    }
                )
            for gap in a.gaps:
                if gap["severity"] != GapSeverity.CRITICAL.value:
                    continue
                findings.append(
                    {
                        "system_name": a.system_name,
                        "type": (
                            f"Critical control gap "
                            f"{gap['control_id']}"
                        ),
                        "detail": (
                            f"{gap['control_name']} is not "
                            f"established. {gap['rationale']}"
                        ),
                    }
                )
            if a.readiness_score < 50.0 and a.risk_weight == 3:
                findings.append(
                    {
                        "system_name": a.system_name,
                        "type": "Readiness below 50%",
                        "detail": (
                            "A critical-application system at "
                            f"{a.readiness_score}% control "
                            "coverage would not withstand "
                            "inspection of its AI controls."
                        ),
                    }
                )
        return findings

    @staticmethod
    def _roadmap(
        assessments: List[SystemAssessment],
    ) -> List[Dict[str, Any]]:
        """
        Sequence every gap into one remediation roadmap.

        Ordering is priority band, then effort ascending, so the
        quickest wins inside the most urgent band come first.
        """
        order = {
            Priority.P1.value: 0,
            Priority.P2.value: 1,
            Priority.P3.value: 2,
        }
        rows: List[Dict[str, Any]] = []
        for a in assessments:
            for gap in a.gaps:
                rows.append(
                    {
                        "priority": gap["priority"],
                        "system_name": a.system_name,
                        "control_id": gap["control_id"],
                        "action": gap["remediation_action"],
                        "severity": gap["severity"],
                        "owner": gap["owner"],
                        "effort_days": gap["effort_days"],
                        "anchors": gap["anchors"],
                    }
                )
        rows.sort(
            key=lambda r: (
                order.get(r["priority"], 3),
                r["effort_days"],
                r["system_name"],
            )
        )
        cumulative = 0.0
        for idx, row in enumerate(rows, 1):
            cumulative += row["effort_days"]
            row["sequence"] = idx
            row["cumulative_days"] = round(cumulative, 1)
        return rows

    @staticmethod
    def _deadline_calendar(
        assessments: List[SystemAssessment],
    ) -> List[Dict[str, Any]]:
        """Group systems by their AI Act obligation date."""
        buckets: Dict[str, List[str]] = {}
        for a in assessments:
            if a.ai_act_deadline in ("n/a", ""):
                continue
            buckets.setdefault(a.ai_act_deadline, []).append(
                a.system_name
            )
        calendar = [
            {
                "applies_from": date,
                "system_count": len(names),
                "systems": sorted(names),
            }
            for date, names in buckets.items()
        ]
        calendar.sort(key=lambda row: row["applies_from"])
        return calendar
