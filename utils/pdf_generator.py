"""
PDF Generators for the EVOLV Engine.

Converts approved URS dictionaries and Validation Reports
into professional PDFs with a Manifestation of Signature
page for 21 CFR Part 11 compliance.

:requirement: URS-7.3 - Output URS as formatted document.
:requirement: URS-18.1 - Generate combined Validation Report.
:requirement: URS-53.13 - Generate signed AI Readiness
              Assessment PDF deliverable.
"""

from datetime import datetime, timezone
from typing import Any, Dict, List, Tuple

from fpdf import FPDF


# ---------------------------------------------------------------
# Colour palette (matches Streamlit theme)
# ---------------------------------------------------------------
NAVY = (27, 42, 74)
ACCENT = (59, 130, 246)
WHITE = (255, 255, 255)
LIGHT_GREY = (245, 245, 250)
DARK_TEXT = (30, 30, 30)
CRIT_COLOURS = {
    "High": (185, 28, 28),
    "Medium": (146, 64, 14),
    "Low": (6, 95, 70),
}


class _URSPDF(FPDF):
    """Custom FPDF subclass with header/footer branding."""

    def __init__(self, urs_id: str) -> None:
        super().__init__(orientation="P", unit="mm", format="A4")
        self._urs_id = urs_id

    # -- Page header ------------------------------------------
    def header(self) -> None:
        self.set_fill_color(*NAVY)
        self.rect(0, 0, 210, 18, "F")
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*WHITE)
        self.set_xy(10, 4)
        self.cell(
            0, 10, "EVOLV  |  The Validation Factory", align="L",
        )
        self.set_font("Helvetica", "", 9)
        self.set_xy(-60, 4)
        self.cell(
            50, 10, self._urs_id, align="R",
        )
        self.ln(16)

    # -- Page footer ------------------------------------------
    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(140, 140, 140)
        self.cell(
            0, 10,
            f"Page {self.page_no()}/{{nb}}  |  "
            f"Generated {datetime.now(timezone.utc):%Y-%m-%d}  |  "
            "Confidential",
            align="C",
        )


def generate_urs_pdf(
    urs: Dict[str, Any],
    signer_name: str,
    meaning: str = "Approval of Requirements",
) -> bytes:
    """
    Generate a two-page PDF from an approved URS dictionary.

    Page 1 contains the formatted URS document.
    Page 2 contains the Manifestation of Signature.

    :param urs: URS dict with keys URS_ID,
        Requirement_Statement, Criticality,
        Regulatory_Rationale, Reg_Versions_Cited.
    :param signer_name: Full name of the approver.
    :param meaning: Meaning of the signature.
    :return: PDF file content as bytes.
    :requirement: URS-7.3 - Output URS as formatted document.
    """
    urs_id: str = urs.get("URS_ID", "URS-UNKNOWN")
    statement: str = urs.get("Requirement_Statement", "")
    criticality: str = urs.get("Criticality", "Medium")
    rationale: str = urs.get("Regulatory_Rationale", "")
    versions: List[str] = urs.get(
        "Reg_Versions_Cited", []
    )
    timestamp = datetime.now(timezone.utc).isoformat(
        timespec="seconds"
    )

    pdf = _URSPDF(urs_id)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)

    # ===========================================================
    # Page 1 — URS Document
    # ===========================================================
    pdf.add_page()
    y_start = pdf.get_y() + 4

    # Title
    pdf.set_xy(10, y_start)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*NAVY)
    pdf.cell(
        0, 12, "User Requirements Specification",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )

    # Subtitle line
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(
        0, 6,
        f"{urs_id}  |  Generated: {timestamp}",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(6)

    # -- Requirement Statement --------------------------------
    _section_heading(pdf, "Requirement Statement")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*DARK_TEXT)
    pdf.multi_cell(0, 6, statement, new_x="LMARGIN",
                   new_y="NEXT")
    pdf.ln(6)

    # -- Criticality ------------------------------------------
    _section_heading(pdf, "Criticality")
    crit_colour = CRIT_COLOURS.get(
        criticality, DARK_TEXT
    )
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*crit_colour)
    pdf.cell(
        0, 7, criticality,
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(6)

    # -- Regulatory Rationale ---------------------------------
    _section_heading(pdf, "Regulatory Rationale")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*DARK_TEXT)
    # Rationale may contain " | " delimiters; render
    # each citation as its own paragraph.
    parts = [
        p.strip() for p in rationale.split(" | ") if p.strip()
    ]
    for part in parts:
        pdf.multi_cell(0, 5, part,
                       new_x="LMARGIN", new_y="NEXT")
        pdf.ln(3)
    if not parts:
        pdf.multi_cell(0, 5, rationale,
                       new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)

    # -- Regulatory Versions Cited ----------------------------
    if versions:
        _section_heading(pdf, "Regulatory Versions Cited")
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*DARK_TEXT)
        pdf.cell(
            0, 6, ", ".join(versions),
            new_x="LMARGIN", new_y="NEXT",
        )

    # ===========================================================
    # Page 2 — Manifestation of Signature
    # ===========================================================
    pdf.add_page()
    y_start = pdf.get_y() + 4

    # Title
    pdf.set_xy(10, y_start)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*NAVY)
    pdf.cell(
        0, 12, "Manifestation of Signature",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(4)

    # Explanatory text
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(80, 80, 80)
    pdf.multi_cell(
        0, 5,
        "This page constitutes the electronic signature "
        "record for the above User Requirements "
        "Specification in accordance with 21 CFR Part 11. "
        "The signature below indicates that the signer has "
        "reviewed the document and confirms the stated "
        "meaning.",
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(8)

    # Signature table
    col_w = [50, 90]
    row_h = 10
    rows = [
        ("Document", urs_id),
        ("Signer Name", signer_name),
        ("Timestamp (UTC)", timestamp),
        ("Meaning", meaning),
    ]

    for label, value in rows:
        # Label cell
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(*LIGHT_GREY)
        pdf.set_text_color(*NAVY)
        pdf.cell(col_w[0], row_h, f"  {label}",
                 border=1, fill=True)
        # Value cell
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*DARK_TEXT)
        pdf.cell(col_w[1], row_h, f"  {value}",
                 border=1,
                 new_x="LMARGIN", new_y="NEXT")

    pdf.ln(14)

    # Signature line
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*DARK_TEXT)
    pdf.cell(0, 6, "Signature: "
             + "_" * 50,
             new_x="LMARGIN", new_y="NEXT")
    pdf.ln(4)
    pdf.cell(0, 6, "Date: "
             + "_" * 55,
             new_x="LMARGIN", new_y="NEXT")

    pdf.ln(16)

    # Compliance note
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(120, 120, 120)
    pdf.multi_cell(
        0, 4,
        "This document was generated by the EVOLV "
        "Engine. Per 21 CFR Part 11, electronic "
        "signatures are the legally binding equivalent of "
        "handwritten signatures. The integrity of this "
        "record is maintained via the system audit trail.",
        new_x="LMARGIN", new_y="NEXT",
    )

    return bytes(pdf.output())


def _section_heading(pdf: FPDF, title: str) -> None:
    """Render a coloured section heading with underline."""
    pdf.set_font("Helvetica", "B", 11)
    pdf.set_text_color(*ACCENT)
    pdf.cell(
        0, 8, title,
        new_x="LMARGIN", new_y="NEXT",
    )
    # Thin accent underline
    x = pdf.get_x()
    y = pdf.get_y()
    pdf.set_draw_color(*ACCENT)
    pdf.set_line_width(0.4)
    pdf.line(x, y, x + 60, y)
    pdf.ln(3)


# ---------------------------------------------------------------
# Validation Report PDF
# ---------------------------------------------------------------

class _ValidationReportPDF(FPDF):
    """FPDF subclass supporting mixed portrait/landscape pages.

    Uses ``self.w`` instead of hard-coded 210 so that headers
    and footers render correctly on both orientations.
    """

    def __init__(self, doc_id: str) -> None:
        super().__init__(
            orientation="P", unit="mm", format="A4",
        )
        self._doc_id = doc_id

    # -- Page header -------------------------------------------
    def header(self) -> None:
        self.set_fill_color(*NAVY)
        self.rect(0, 0, self.w, 18, "F")
        self.set_font("Helvetica", "B", 11)
        self.set_text_color(*WHITE)
        self.set_xy(10, 4)
        self.cell(
            0, 10, "EVOLV  |  The Validation Factory",
            align="L",
        )
        self.set_font("Helvetica", "", 9)
        self.set_xy(self.w - 70, 4)
        self.cell(50, 10, self._doc_id, align="R")
        self.ln(16)

    # -- Page footer -------------------------------------------
    def footer(self) -> None:
        self.set_y(-15)
        self.set_font("Helvetica", "I", 7)
        self.set_text_color(140, 140, 140)
        self.cell(
            0, 10,
            f"Page {self.page_no()}/{{nb}}  |  "
            f"Generated "
            f"{datetime.now(timezone.utc):%Y-%m-%d}"
            "  |  Confidential",
            align="C",
        )


def _kv_row(
    pdf: FPDF,
    label: str,
    value: str,
    label_w: float = 55,
) -> None:
    """Render a key-value row in a summary table."""
    row_h = 8
    pdf.set_font("Helvetica", "B", 9)
    pdf.set_fill_color(*LIGHT_GREY)
    pdf.set_text_color(*NAVY)
    pdf.cell(
        label_w, row_h, f"  {label}",
        border=1, fill=True,
    )
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*DARK_TEXT)
    val_w = pdf.w - pdf.l_margin - pdf.r_margin - label_w
    pdf.cell(
        val_w, row_h, f"  {value}",
        border=1, new_x="LMARGIN", new_y="NEXT",
    )


def _table_page(
    pdf: _ValidationReportPDF,
    heading: str,
    columns: List[str],
    col_widths: List[float],
    rows: List[Tuple[str, ...]],
    meta_line: str = "",
) -> None:
    """Render a landscape table page with header row.

    :requirement: URS-18.3 - Tabular UR/FR and test steps.
    """
    pdf.add_page(orientation="L")
    y = pdf.get_y() + 2

    # Section heading
    pdf.set_xy(10, y)
    _section_heading(pdf, heading)

    if meta_line:
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(
            0, 5, meta_line,
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.ln(2)

    page_w = pdf.w - pdf.l_margin - pdf.r_margin

    # Table header
    pdf.set_fill_color(*NAVY)
    pdf.set_text_color(*WHITE)
    pdf.set_font("Helvetica", "B", 7)
    for i, hdr in enumerate(columns):
        pdf.cell(
            col_widths[i], 7, f" {hdr}",
            border=1, fill=True,
        )
    pdf.ln()

    # Table rows
    pdf.set_text_color(*DARK_TEXT)
    pdf.set_font("Helvetica", "", 7)
    for row in rows:
        # Estimate row height
        max_lines = 1
        cell_texts: List[str] = []
        for idx, val in enumerate(row):
            txt = str(val) if val else ""
            w = col_widths[idx] - 2
            lines = max(
                1,
                int(pdf.get_string_width(txt) / w) + 1
                if w > 0 else 1,
            )
            max_lines = max(max_lines, lines)
            cell_texts.append(txt)
        row_h = max(6, max_lines * 5)
        x_start = pdf.get_x()
        y_start = pdf.get_y()
        if y_start + row_h > pdf.h - 15:
            pdf.add_page(orientation="L")
            # Re-draw column headers on new page
            pdf.set_fill_color(*NAVY)
            pdf.set_text_color(*WHITE)
            pdf.set_font("Helvetica", "B", 7)
            for i, hdr in enumerate(columns):
                pdf.cell(
                    col_widths[i], 7, f" {hdr}",
                    border=1, fill=True,
                )
            pdf.ln()
            pdf.set_text_color(*DARK_TEXT)
            pdf.set_font("Helvetica", "", 7)
            x_start = pdf.get_x()
            y_start = pdf.get_y()
        for ci, txt in enumerate(cell_texts):
            pdf.set_xy(
                x_start + sum(col_widths[:ci]),
                y_start,
            )
            pdf.multi_cell(
                col_widths[ci], 5, txt, border=1,
            )
        pdf.set_xy(
            x_start,
            max(pdf.get_y(), y_start + row_h),
        )


def generate_validation_report_pdf(
    ur_fr: Dict[str, Any],
    test_script: Dict[str, Any],
    signer_name: str,
    meaning: str = "Approval of Validation Report",
) -> bytes:
    """Generate a combined Validation Report PDF.

    Merges the UR/FR document and CSA test script into a
    single professional PDF with portrait cover/signature
    pages and landscape table pages.

    :param ur_fr: UR/FR dict from RequirementArchitect.
    :param test_script: Test script dict from DeltaAgent.
    :param signer_name: Full name of the approver.
    :param meaning: Meaning of the electronic signature.
    :return: PDF file content as bytes.
    :requirement: URS-18.1 - Generate combined Validation
        Report PDF.
    """
    urs_id = ur_fr.get("urs_id", "URS-UNKNOWN")
    ur = ur_fr.get("user_requirement", {})
    frs = ur_fr.get("functional_requirements", [])
    timestamp = datetime.now(timezone.utc).isoformat(
        timespec="seconds",
    )

    doc_id = f"VR-{urs_id}"
    pdf = _ValidationReportPDF(doc_id)
    pdf.alias_nb_pages()
    pdf.set_auto_page_break(auto=True, margin=20)

    # =========================================================
    # Page 1 — Cover (Portrait)
    # =========================================================
    pdf.add_page(orientation="P")
    y = pdf.get_y() + 4

    # Title
    pdf.set_xy(10, y)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*NAVY)
    pdf.cell(
        0, 14, "Validation Report",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )

    # Subtitle
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(100, 100, 100)
    pdf.cell(
        0, 6,
        f"{doc_id}  |  {urs_id}  |  "
        f"Generated: {timestamp}",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(8)

    # Summary table
    _section_heading(pdf, "Summary")
    _kv_row(pdf, "URS ID", urs_id)
    _kv_row(
        pdf, "Category",
        ur_fr.get("category", "-"),
    )
    _kv_row(
        pdf, "Risk Assessment",
        ur.get("risk_assessment", "-"),
    )
    _kv_row(
        pdf, "Implementation",
        ur.get("implementation_method", "-"),
    )

    # Risk level with colour
    risk_lvl = ur.get("risk_level", "-")
    _kv_row(pdf, "Risk Level", risk_lvl)

    _kv_row(
        pdf, "Test Strategy",
        ur.get("test_strategy", "-"),
    )
    _kv_row(
        pdf, "Script ID",
        test_script.get("script_id", "-"),
    )
    _kv_row(
        pdf, "Test Type",
        test_script.get("test_type", "-"),
    )
    pdf.ln(6)

    # Requirement summary
    _section_heading(pdf, "Requirement Summary")
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*DARK_TEXT)
    pdf.multi_cell(
        0, 5,
        ur_fr.get("requirement_summary", ""),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(6)

    # Assumptions & Dependencies
    assumptions = ur_fr.get(
        "assumptions_and_dependencies", [],
    )
    if assumptions:
        _section_heading(
            pdf, "Assumptions & Dependencies",
        )
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*DARK_TEXT)
        for a in assumptions:
            pdf.multi_cell(
                0, 5, f"  - {a}",
                new_x="LMARGIN", new_y="NEXT",
            )
        pdf.ln(4)

    # Compliance notes
    notes = ur_fr.get("compliance_notes", [])
    if notes:
        _section_heading(pdf, "Compliance Notes")
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*DARK_TEXT)
        for n in notes:
            pdf.multi_cell(
                0, 5, f"  - {n}",
                new_x="LMARGIN", new_y="NEXT",
            )
        pdf.ln(4)

    # Reg versions
    reg_vers = ur_fr.get("reg_versions_cited", [])
    if reg_vers:
        _section_heading(
            pdf, "Regulatory Versions Cited",
        )
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*DARK_TEXT)
        pdf.cell(
            0, 6, ", ".join(reg_vers),
            new_x="LMARGIN", new_y="NEXT",
        )

    # =========================================================
    # Page 2 — UR/FR Table (Landscape)
    # =========================================================
    ur_cols = [
        "FR ID", "Parent UR", "Statement",
        "Acceptance Criteria",
    ]
    # Landscape usable ~277mm
    ur_col_w = [22, 22, 115, 118]

    ur_rows: List[Tuple[str, ...]] = []
    for fr in frs:
        ac = fr.get("acceptance_criteria", [])
        ur_rows.append((
            fr.get("fr_id", ""),
            fr.get("parent_ur_id", ""),
            fr.get("statement", ""),
            "; ".join(ac) if isinstance(ac, list) else
            str(ac),
        ))

    ur_meta = (
        f"UR: {ur.get('ur_id', '-')}  |  "
        f"Statement: {ur.get('statement', '-')[:80]}...  |  "
        f"Risk: {risk_lvl}  |  "
        f"Strategy: {ur.get('test_strategy', '-')}"
    )
    _table_page(
        pdf, "User & Functional Requirements",
        ur_cols, ur_col_w, ur_rows, ur_meta,
    )

    # =========================================================
    # Page 3 — Test Script Table (Landscape)
    # =========================================================
    ts_cols = [
        "Type", "#", "Title", "Instruction",
        "Expected Result", "Case", "Ref",
    ]
    ts_col_w = [22, 10, 45, 75, 65, 30, 30]

    steps = test_script.get("steps", [])
    ts_rows: List[Tuple[str, ...]] = []
    for s in steps:
        ts_rows.append((
            s.get("step_type", ""),
            str(s.get("step_number", "")),
            s.get("step_title", ""),
            s.get("step_instruction", ""),
            s.get("expected_result", ""),
            s.get("test_case_type", ""),
            s.get("requirement_reference", ""),
        ))

    ts_meta = (
        f"Script: "
        f"{test_script.get('script_id', '-')}  |  "
        f"Risk: "
        f"{test_script.get('risk_level', '-')}  |  "
        f"Type: "
        f"{test_script.get('test_type', '-')}"
    )
    _table_page(
        pdf, "CSA Test Script",
        ts_cols, ts_col_w, ts_rows, ts_meta,
    )

    # =========================================================
    # Page 4 — Regulatory Justification (Portrait)
    # =========================================================
    just_text = test_script.get(
        "regulatory_justification", "",
    )
    if just_text:
        pdf.add_page(orientation="P")
        y = pdf.get_y() + 4
        pdf.set_xy(10, y)
        _section_heading(
            pdf, "Regulatory Justification",
        )
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*DARK_TEXT)
        pdf.multi_cell(
            0, 5, just_text,
            new_x="LMARGIN", new_y="NEXT",
        )

    # =========================================================
    # Page 5 — Manifestation of Signature (Portrait)
    # =========================================================
    pdf.add_page(orientation="P")
    y = pdf.get_y() + 4

    pdf.set_xy(10, y)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*NAVY)
    pdf.cell(
        0, 12, "Manifestation of Signature",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(4)

    # Explanatory text
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(80, 80, 80)
    pdf.multi_cell(
        0, 5,
        "This page constitutes the electronic signature "
        "record for the above Validation Report in "
        "accordance with 21 CFR Part 11. The signature "
        "below indicates that the signer has reviewed "
        "the document and confirms the stated meaning.",
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(8)

    # Signature table
    col_w = [50, 90]
    row_h = 10
    sig_rows = [
        ("Document", doc_id),
        ("Signer Name", signer_name),
        ("Timestamp (UTC)", timestamp),
        ("Meaning", meaning),
    ]
    for label, value in sig_rows:
        pdf.set_font("Helvetica", "B", 10)
        pdf.set_fill_color(*LIGHT_GREY)
        pdf.set_text_color(*NAVY)
        pdf.cell(
            col_w[0], row_h, f"  {label}",
            border=1, fill=True,
        )
        pdf.set_font("Helvetica", "", 10)
        pdf.set_text_color(*DARK_TEXT)
        pdf.cell(
            col_w[1], row_h, f"  {value}",
            border=1,
            new_x="LMARGIN", new_y="NEXT",
        )
    pdf.ln(14)

    # Signature line
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*DARK_TEXT)
    pdf.cell(
        0, 6,
        "Signature: " + "_" * 50,
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(4)
    pdf.cell(
        0, 6,
        "Date: " + "_" * 55,
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(16)

    # Compliance note
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(120, 120, 120)
    pdf.multi_cell(
        0, 4,
        "This document was generated by the EVOLV "
        "Engine. Per 21 CFR Part 11, electronic "
        "signatures are the legally binding equivalent "
        "of handwritten signatures. The integrity of "
        "this record is maintained via the system "
        "audit trail.",
        new_x="LMARGIN", new_y="NEXT",
    )

    return bytes(pdf.output())


# ---------------------------------------------------------------
# AI Validation Readiness Assessment PDF
# ---------------------------------------------------------------

SCORE_COLOURS = {
    "good": (6, 95, 70),
    "warn": (146, 64, 14),
    "bad": (185, 28, 28),
}


def _latin1(text: Any) -> str:
    """Make text safe for the fpdf2 core fonts."""
    cleaned = (
        str(text)
        .replace("—", "-")
        .replace("–", "-")
        .replace("’", "'")
        .replace("“", '"')
        .replace("”", '"')
        .replace("…", "...")
        .replace(" ", " ")
    )
    return cleaned.encode("latin-1", "replace").decode(
        "latin-1"
    )


def _score_band(score: float) -> Tuple[int, int, int]:
    """Map a readiness score to its display colour."""
    if score >= 80.0:
        return SCORE_COLOURS["good"]
    if score >= 50.0:
        return SCORE_COLOURS["warn"]
    return SCORE_COLOURS["bad"]


def _truncate(text: str, limit: int) -> str:
    """Shorten text for a fixed-width table cell."""
    value = _latin1(text)
    if len(value) <= limit:
        return value
    return value[: limit - 3].rstrip() + "..."


def generate_readiness_report_pdf(
    report: Dict[str, Any],
    signer_name: str,
    meaning: str = "Approval of AI Readiness Assessment",
) -> bytes:
    """Generate the AI Validation Readiness Assessment PDF.

    Renders the portfolio report produced by
    ``Agents.readiness_agent.ReadinessAgent.assess_portfolio``
    into the signed client deliverable for an AI Validation
    Readiness Sprint.

    Structure:

    * Page 1 - Cover, portfolio score and distribution
    * Page 2 - Critical findings
    * Page 3 - System classification table (landscape)
    * Page 4 - Remediation roadmap (landscape)
    * Page 5 - Regulatory basis and status register
    * Page 6 - Manifestation of Signature

    :param report: Portfolio report dict from ReadinessAgent.
    :param signer_name: Full name of the approver.
    :param meaning: Meaning of the electronic signature.
    :return: The PDF file as bytes.
    :requirement: URS-53.13 - Generate a signed AI Readiness
                  Assessment PDF deliverable.
    """
    doc_id = str(report.get("assessment_id", "AIRA"))
    pdf = _ValidationReportPDF(doc_id)
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.set_title("AI Validation Readiness Assessment")
    pdf.alias_nb_pages()

    client = _latin1(report.get("client_name", "Client"))
    score = float(report.get("portfolio_score", 0.0))

    # ===========================================================
    # Page 1 - Cover
    # ===========================================================
    pdf.add_page(orientation="P")
    pdf.ln(2)
    pdf.set_font("Helvetica", "B", 20)
    pdf.set_text_color(*NAVY)
    pdf.multi_cell(
        0, 10,
        "AI Validation Readiness Assessment",
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.set_font("Helvetica", "", 12)
    pdf.set_text_color(*DARK_TEXT)
    pdf.cell(
        0, 8, client,
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(4)

    # Headline score block
    band = _score_band(score)
    pdf.set_fill_color(*band)
    pdf.set_draw_color(*band)
    pdf.rect(10, pdf.get_y(), 60, 26, "F")
    y_box = pdf.get_y()
    pdf.set_xy(10, y_box + 3)
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(*WHITE)
    pdf.cell(60, 11, f"{score}%", align="C")
    pdf.set_xy(10, y_box + 15)
    pdf.set_font("Helvetica", "", 8)
    pdf.cell(60, 6, "PORTFOLIO READINESS", align="C")

    pdf.set_xy(76, y_box + 2)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*DARK_TEXT)
    pdf.multi_cell(
        pdf.w - 86, 5,
        _latin1(
            "Weighted percentage of the required GxP AI "
            "controls that are established across the assessed "
            "inventory. Systems in critical GMP applications "
            "carry the heaviest weight, so the figure reflects "
            "regulatory exposure rather than a simple average."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.set_y(y_box + 30)

    _section_heading(pdf, "Assessment Summary")
    generated = str(report.get("generated_at", ""))[:19]
    _kv_row(pdf, "Assessment ID", doc_id)
    _kv_row(pdf, "Generated (UTC)", generated)
    _kv_row(
        pdf, "Systems assessed",
        str(report.get("systems_assessed", 0)),
    )
    _kv_row(
        pdf, "Critical findings",
        str(len(report.get("critical_findings", []))),
    )
    _kv_row(
        pdf, "Remediation effort",
        f"{report.get('total_remediation_days', 0)} days "
        "(planning estimate)",
    )
    pdf.ln(5)

    # Distribution tables
    dist = report.get("distribution", {}) or {}
    for label, key in (
        ("Annex 22 scope", "annex22_scope"),
        ("EU AI Act classification", "ai_act_class"),
        ("Recommended validation rigour", "validation_rigour"),
    ):
        buckets = dist.get(key, {}) or {}
        if not buckets:
            continue
        _section_heading(pdf, label)
        for name, count in sorted(
            buckets.items(), key=lambda kv: -kv[1]
        ):
            _kv_row(
                pdf, _truncate(name, 48), str(count),
                label_w=110,
            )
        pdf.ln(4)

    # Draft-status caution
    pdf.set_font("Helvetica", "I", 8)
    pdf.set_text_color(146, 64, 14)
    pdf.multi_cell(
        0, 4,
        _latin1(
            "Caution: this assessment references EU GMP "
            "Annex 22, which was still in draft at the time of "
            "issue, and EU AI Act application dates that were "
            "amended by the Digital Omnibus. Classifications "
            "that depend on either are marked in the "
            "Regulatory Basis section and must be confirmed "
            "against the published text before being relied on "
            "for a regulatory submission or a capital decision."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )

    # ===========================================================
    # Page 2 - Critical findings
    # ===========================================================
    findings = report.get("critical_findings", []) or []
    pdf.add_page(orientation="P")
    _section_heading(pdf, "Critical Findings")
    if not findings:
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(*DARK_TEXT)
        pdf.multi_cell(
            0, 5,
            "No critical findings were identified across the "
            "assessed inventory.",
            new_x="LMARGIN", new_y="NEXT",
        )
    else:
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(
            0, 4,
            _latin1(
                "Findings a regulatory inspection of AI "
                "controls would be most likely to raise, "
                "listed by system."
            ),
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.ln(3)
        for idx, finding in enumerate(findings, 1):
            if pdf.get_y() > pdf.h - 45:
                pdf.add_page(orientation="P")
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(*NAVY)
            pdf.multi_cell(
                0, 5,
                _latin1(
                    f"{idx}. "
                    f"{finding.get('system_name', '')} - "
                    f"{finding.get('type', '')}"
                ),
                new_x="LMARGIN", new_y="NEXT",
            )
            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(*DARK_TEXT)
            pdf.multi_cell(
                0, 4,
                _latin1(finding.get("detail", "")),
                new_x="LMARGIN", new_y="NEXT",
            )
            pdf.ln(2)

    # ===========================================================
    # Framework divergence notes
    # ===========================================================
    assessments = report.get("assessments", []) or []
    diverging = [
        item
        for item in assessments
        if item.get("divergence_note")
    ]
    if diverging:
        if pdf.get_y() > pdf.h - 70:
            pdf.add_page(orientation="P")
        else:
            pdf.ln(4)
        _section_heading(pdf, "Where the Frameworks Diverge")
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(100, 100, 100)
        pdf.multi_cell(
            0, 4,
            _latin1(
                "Annex 22 and the EU AI Act ask different "
                "questions, so a system can be critical under "
                "one and barely regulated under the other. "
                "These are the systems where that applies."
            ),
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.ln(3)
        for item in diverging:
            if pdf.get_y() > pdf.h - 42:
                pdf.add_page(orientation="P")
            pdf.set_font("Helvetica", "B", 9)
            pdf.set_text_color(*NAVY)
            pdf.multi_cell(
                0, 5,
                _latin1(item.get("system_name", "")),
                new_x="LMARGIN", new_y="NEXT",
            )
            pdf.set_font("Helvetica", "", 8)
            pdf.set_text_color(*DARK_TEXT)
            pdf.multi_cell(
                0, 4,
                _latin1(item.get("divergence_note", "")),
                new_x="LMARGIN", new_y="NEXT",
            )
            pdf.ln(2)

    # ===========================================================
    # Page 3 - System classification (landscape)
    # ===========================================================
    rows: List[Tuple[str, ...]] = []
    for item in assessments:
        rows.append(
            (
                _truncate(item.get("system_name", ""), 26),
                _truncate(item.get("business_domain", ""), 24),
                _truncate(item.get("annex22_scope", ""), 26),
                _truncate(item.get("ai_act_class", ""), 24),
                _latin1(item.get("ai_act_deadline", "")),
                _truncate(item.get("gamp_category", ""), 20),
                _truncate(item.get("validation_rigour", ""), 26),
                f"{item.get('readiness_score', 0)}%",
            )
        )
    _table_page(
        pdf,
        "System Classification",
        [
            "System",
            "Domain",
            "Annex 22 (draft)",
            "EU AI Act",
            "Applies from",
            "GAMP",
            "Validation rigour",
            "Ready",
        ],
        [44, 38, 44, 38, 24, 32, 44, 16],
        rows,
        meta_line=(
            "Annex 22 scope drives the GMP validation "
            "obligation. The EU AI Act column is a separate "
            "legal track and a low class there does not reduce "
            "the GMP obligation."
        ),
    )

    # ===========================================================
    # Page 4 - Remediation roadmap (landscape)
    # ===========================================================
    roadmap = report.get("roadmap", []) or []
    road_rows: List[Tuple[str, ...]] = []
    for row in roadmap:
        road_rows.append(
            (
                str(row.get("sequence", "")),
                _truncate(row.get("priority", ""), 28),
                _truncate(row.get("system_name", ""), 24),
                _latin1(row.get("control_id", "")),
                _truncate(row.get("action", ""), 64),
                _truncate(row.get("owner", ""), 20),
                str(row.get("effort_days", "")),
                str(row.get("cumulative_days", "")),
            )
        )
    _table_page(
        pdf,
        "Remediation Roadmap",
        [
            "#",
            "Priority",
            "System",
            "Control",
            "Action",
            "Owner",
            "Days",
            "Cum.",
        ],
        [10, 42, 38, 18, 92, 32, 16, 16],
        road_rows,
        meta_line=(
            "Sequenced by priority band, then by effort "
            "ascending, so the quickest closures inside the "
            "most urgent band come first. Effort figures are "
            "planning estimates for a competent owner, not "
            "quoted work."
        ),
    )

    # ===========================================================
    # Page 5 - Regulatory basis
    # ===========================================================
    pdf.add_page(orientation="P")
    _section_heading(pdf, "Regulatory Basis and Status")
    pdf.set_font("Helvetica", "", 8)
    pdf.set_text_color(100, 100, 100)
    pdf.multi_cell(
        0, 4,
        _latin1(
            "The frameworks this assessment applies, with the "
            "status of each at the time of issue. Items marked "
            "Draft are not law and are presented as planning "
            "input only."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(3)
    basis = report.get("regulatory_basis", {}) or {}
    for _key, entry in basis.items():
        if pdf.get_y() > pdf.h - 50:
            pdf.add_page(orientation="P")
        pdf.set_font("Helvetica", "B", 9)
        pdf.set_text_color(*NAVY)
        pdf.multi_cell(
            0, 5,
            _latin1(entry.get("title", "")),
            new_x="LMARGIN", new_y="NEXT",
        )
        status = _latin1(entry.get("status", ""))
        applies = _latin1(entry.get("applies_from", "n/a"))
        pdf.set_font("Helvetica", "B", 8)
        is_draft = "draft" in status.lower()
        pdf.set_text_color(
            *(
                SCORE_COLOURS["warn"]
                if is_draft
                else SCORE_COLOURS["good"]
            )
        )
        pdf.multi_cell(
            0, 4,
            f"Status: {status}   |   Applies from: {applies}",
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.set_font("Helvetica", "", 8)
        pdf.set_text_color(*DARK_TEXT)
        pdf.multi_cell(
            0, 4,
            _latin1(entry.get("note", "")),
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.set_font("Helvetica", "I", 7)
        pdf.set_text_color(130, 130, 130)
        pdf.multi_cell(
            0, 4,
            _latin1(
                "Verify at: "
                + str(entry.get("verify_at", ""))
            ),
            new_x="LMARGIN", new_y="NEXT",
        )
        pdf.ln(3)

    # Deadline calendar
    calendar = report.get("deadline_calendar", []) or []
    if calendar:
        if pdf.get_y() > pdf.h - 60:
            pdf.add_page(orientation="P")
        _section_heading(pdf, "Obligation Date Calendar")
        for entry in calendar:
            _kv_row(
                pdf,
                _latin1(entry.get("applies_from", "")),
                _truncate(
                    f"{entry.get('system_count', 0)} system(s): "
                    + ", ".join(entry.get("systems", [])),
                    90,
                ),
                label_w=34,
            )
        pdf.ln(3)

    # ===========================================================
    # Page 6 - Manifestation of Signature
    # ===========================================================
    pdf.add_page(orientation="P")
    y = pdf.get_y() + 4
    pdf.set_xy(10, y)
    pdf.set_font("Helvetica", "B", 18)
    pdf.set_text_color(*NAVY)
    pdf.cell(
        0, 12, "Manifestation of Signature",
        align="L", new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(4)
    pdf.set_font("Helvetica", "", 9)
    pdf.set_text_color(*DARK_TEXT)
    pdf.multi_cell(
        0, 5,
        _latin1(
            "The signature below records review and approval "
            "of this AI Validation Readiness Assessment, "
            "including its classifications, findings and "
            "remediation roadmap."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(6)
    _kv_row(pdf, "Document", doc_id)
    _kv_row(pdf, "Client", client)
    _kv_row(pdf, "Signer Name", _latin1(signer_name))
    _kv_row(
        pdf, "Timestamp (UTC)",
        f"{datetime.now(timezone.utc):%Y-%m-%d %H:%M:%S}",
    )
    _kv_row(pdf, "Meaning", _latin1(meaning))
    _kv_row(pdf, "Portfolio Readiness", f"{score}%")
    pdf.ln(14)
    pdf.set_font("Helvetica", "", 10)
    pdf.cell(
        0, 6, "Signature: " + "_" * 50,
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(4)
    pdf.cell(
        0, 6, "Date: " + "_" * 55,
        new_x="LMARGIN", new_y="NEXT",
    )
    pdf.ln(16)
    pdf.set_font("Helvetica", "I", 7)
    pdf.set_text_color(120, 120, 120)
    pdf.multi_cell(
        0, 4,
        _latin1(
            "This assessment was generated by the EVOLV "
            "Engine from a deterministic classification of the "
            "submitted AI inventory; the same inventory will "
            "always produce the same result. Per 21 CFR "
            "Part 11, electronic signatures are the legally "
            "binding equivalent of handwritten signatures. "
            "The integrity of this record is maintained via "
            "the system audit trail."
        ),
        new_x="LMARGIN", new_y="NEXT",
    )

    return bytes(pdf.output())
