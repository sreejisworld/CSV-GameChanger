# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

CSV-GameChanger is a GAMP 5 and CSA (Computer Software Assurance) compliant CSV (Computer System Validation) Engine.

## Branding Convention (IMPORTANT — follow exactly)

This project uses **dual branding**. Getting this wrong causes rework.

| Concept | Name | Where to use |
|---------|------|-------------|
| **Product / tool brand** | **EVOLV** (all caps) | "Powered by" lines, tool-name contexts, sidebar logo text, legal/signature text |
| **Functional label** | **Validation Factory** | Page headers / hero sections, navigation menu, about text, process descriptions, requirement-generation logic |
| **Combined form** | **EVOLV: The Validation Factory** or **EVOLV \| The Validation Factory** | Browser tab title, PDF headers, CLI banners |
| **Company** | **WingstarTech Inc.** | Footer attribution |

**Rules:**
1. The main page header (hero) for Tab 6 must say **"Validation Factory"**, NOT "EVOLV".
2. The sidebar nav label for Tab 6 must say **"6. Validation Factory"**.
3. Footer stays: `"Powered by EVOLV | A WingstarTech Inc. Product"`.
4. PDF headers use: `"EVOLV | The Validation Factory"`.
5. Sidebar logo: "EVOLV" with subtitle "THE VALIDATION FACTORY".
6. **Never** replace "Validation Factory" with just "EVOLV" in user-facing text — "Validation Factory" is the core business identity.
7. Old names ("Trustme AI", "CSV Engine") are retired. Internal class names like `CSVEngineError` are kept to avoid breaking imports.

## Build and Development Commands

```bash
# Install dependencies
pip install fastapi uvicorn pydantic pinecone openai langchain-community langchain-text-splitters fpdf2

# Run the API server
uvicorn API.main:app --reload

# Run from project root
cd C:\Users\sreej\OneDrive\Desktop\CSV-GameChanger
uvicorn API.main:app --reload --host 0.0.0.0 --port 8000

# Generate URS document (interactive mode)
python scripts/draft_urs.py

# Generate URS from file
python scripts/draft_urs.py -f requirements.txt -n "Project Name"
```

## Architecture

```
CSV-GameChanger/
├── Agents/
│   ├── __init__.py
│   ├── risk_strategist.py       # GAMP 5 risk assessment logic
│   ├── requirement_architect.py # URS generation from natural language
│   ├── verification_agent.py    # URS verification against GAMP 5 text
│   ├── readiness_agent.py       # AI Readiness Sprint classification engine
│   └── integrity_manager.py     # Central audit trail + logic archives
├── API/
│   ├── __init__.py
│   └── main.py                  # FastAPI app with ServiceNow webhook
├── scripts/
│   ├── setup_pinecone_index.py  # Creates Pinecone index
│   ├── ingest_docs.py           # Ingests GAMP 5 PDFs to Pinecone
│   ├── draft_urs.py             # Generate URS documents from requirements
│   ├── run_readiness_sprint.py  # AI Readiness Sprint CLI + intake template
│   └── smoke_test_readiness.py  # Readiness engine regression checks
├── utils/
│   ├── __init__.py
│   └── pdf_generator.py         # URS / Validation Report / Readiness PDFs
├── output/
│   ├── urs/                     # Generated URS Markdown/PDF files
│   ├── readiness/               # Readiness assessments (JSON + signed PDF)
│   └── logic_archives/          # Hidden JSON logic-archive files (generated)
├── audit_trail.log              # 21 CFR Part 11 compliant audit log (generated)
└── CLAUDE.md
```

## Current Implementation State

### API/main.py

**Endpoint:** `POST /webhook/sn-change`

Receives ServiceNow Change Requests and triggers automated risk assessment.

**Request Model (`ServiceNowChangeRequest`):**
```python
{
    "cr_id": str,              # Change Request ID
    "description": str,         # Change description
    "system_criticality": str,  # "high", "medium", "low", "critical", "minor"
    "change_type": str          # "emergency", "normal", "standard", "routine"
}
```

**Response Model (`ChangeRequestResponse`):**
```python
{
    "status": "assessed",
    "cr_id": str,
    "message": str,
    "timestamp": str,
    "risk_assessment": {
        "severity": str,           # HIGH, MEDIUM, LOW
        "occurrence": str,         # FREQUENT, OCCASIONAL, RARE
        "detectability": str,      # HIGH, MEDIUM, LOW
        "rpn": int,                # Risk Priority Number (1-27)
        "risk_level": str,         # "High", "Medium", "Low"
        "testing_strategy": str,   # CSA recommendation
        "patient_safety_override": bool
    }
}
```

**Audit Events Logged:**
1. `CHANGE_REQUEST_RECEIVED` - When CR arrives
2. `RISK_ASSESSMENT_COMPLETED` - After risk calculation
3. `CHANGE_REQUEST_FAILED` - On any error

**Exception Classes:**
- `CSVEngineError` - Base exception
- `ValidationError` (CSV-001) - Input validation failed
- `AuditLogError` (CSV-002) - Audit logging failed
- `ProcessingError` (CSV-003) - Processing failed

### Agents/risk_strategist.py

**Risk Strategist Agent** - Implements GAMP 5 risk-based approach.

**Enums:**
- `RiskLevel`: LOW, MEDIUM, HIGH
- `Severity`: LOW (1), MEDIUM (2), HIGH (3)
- `Occurrence`: RARE (1), OCCASIONAL (2), FREQUENT (3)
- `Detectability`: HIGH (1), MEDIUM (2), LOW (3)
- `TestingStrategy`: UNSCRIPTED, HYBRID, RIGOROUS_SCRIPTED

**Core Functions:**

| Function | Input | Output | Purpose |
|----------|-------|--------|---------|
| `calculate_risk_score()` | Severity, Occurrence, Detectability | (RPN, RiskLevel) | Calculates Risk Priority Number |
| `get_csa_testing_strategy()` | RiskLevel | TestingStrategy | Returns CSA testing recommendation |
| `assess_change_request()` | system_criticality, change_type | dict | Full assessment from ServiceNow fields |
| `map_criticality_to_severity()` | str | Severity | Maps ServiceNow criticality to GAMP 5 |
| `map_change_type_to_occurrence()` | str | Occurrence | Maps change type to occurrence |

**GAMP 5 Risk Logic:**
1. **Patient Safety Override:** If Severity = HIGH → Risk = HIGH (regardless of other factors)
2. **RPN Calculation:** Severity × Occurrence × Detectability (scale 1-27)
3. **Risk Thresholds:**
   - RPN ≤ 4 → LOW risk
   - RPN 5-12 → MEDIUM risk
   - RPN > 12 → HIGH risk

**CSA Testing Strategy:**
- LOW risk → Unscripted Testing
- MEDIUM risk → Hybrid Testing (Scripted + Unscripted)
- HIGH risk → Rigorous Scripted Testing

**ServiceNow Field Mappings:**

| system_criticality | → Severity |
|--------------------|------------|
| high, critical | HIGH |
| medium, moderate | MEDIUM |
| low, minor | LOW |

| change_type | → Occurrence |
|-------------|--------------|
| emergency, expedited | FREQUENT |
| normal | OCCASIONAL |
| standard, routine | RARE |

### Agents/requirement_architect.py

**Requirement Architect Agent** - Generates URS documents from natural language using GAMP 5 context.

**Class: `RequirementArchitect`**

Generates User Requirements Specifications by querying Pinecone for relevant GAMP 5 guidance.

**Enums:**
- `Criticality`: HIGH, MEDIUM, LOW
- `RiskAssessmentCategory`: GXP_DIRECT, GXP_INDIRECT, GXP_NONE
- `ImplementationMethod`: OUT_OF_THE_BOX, CONFIGURED, CUSTOM
- `URFRRiskLevel`: HIGH, MEDIUM, LOW
- `URFRTestStrategy`: OQ_UAT, INFORMAL, SUPPLIER_PROVIDED

**Data Classes:**
- `URSDocument`: Structured URS with urs_id, requirement_statement, criticality, regulatory_rationale

**Exception Classes:**
- `RegulatoryContextNotFoundError` (CSV-004) - No matching GAMP 5/CSA context found

**Data Classes:**
- `SearchResult`: chunk_id, text, source_document, page_number, similarity_score, reg_version
- `SearchResponse`: query, results, total_results

**Core Methods:**

| Method | Input | Output | Purpose |
|--------|-------|--------|---------|
| `search()` | query: str, top_k: int, min_score: float | SearchResponse | Queries Pinecone for GAMP 5/CSA chunks |
| `generate_urs()` | requirement: str, min_score: float | dict | Generates structured URS from natural language |
| `transform_urs_to_ur_fr()` | urs: dict, role, category, risk_assessment, implementation_method, additional_context | dict | Transforms URS into UR/FR document (deterministic) |

**`additional_context` Parameter (Optional):**

Passed from the Validation Factory UI to enrich the UR/FR output with project-specific context. All keys are optional; the parameter itself defaults to `None`.

| Key | Source (UI) | Incorporated Into |
|-----|-------------|-------------------|
| `system_description` | System Description text area | `assumptions_and_dependencies` |
| `workshop_notes` | Workshop Notes text area | `assumptions_and_dependencies` |
| `roles_and_permissions` | User Roles & Permissions text area | `compliance_notes` |
| `lucidchart_url` | Lucidchart / Diagram Link text input | `implementation_notes` |
| `lucidchart_content` | Diagram file uploader (decoded UTF-8) | `implementation_notes` |
| `lucidchart_filename` | Diagram file uploader (binary fallback) | `implementation_notes` |

When any context is provided, the raw dict is also stored in the output under the `additional_context` key for downstream consumers (e.g. PDF generator, test scripts).

**UR/FR Risk Matrix (RiskAssessmentCategory x ImplementationMethod → Risk Level):**

| IM \ RA | GxP Direct | GxP Indirect | GxP None |
|---------|-----------|-------------|---------|
| Custom | HIGH | MEDIUM | LOW |
| Configured | HIGH | HIGH | LOW |
| Out of the Box | MEDIUM | LOW | LOW |

**UR/FR Test Strategy Matrix (Risk Level x ImplementationMethod → Test Strategy):**

| Risk \ IM | Out of the Box | Configured | Custom |
|-----------|---------------|-----------|--------|
| HIGH | OQ and/or UAT | OQ and/or UAT | OQ and/or UAT |
| MEDIUM | Supplier Provided | Informal | Informal |
| LOW | Supplier Provided | Informal | Informal |

**URS Output Format:**
```python
{
    "URS_ID": "URS-7.1",
    "Requirement_Statement": "The system shall track warehouse temp.",
    "Criticality": "Medium",
    "Regulatory_Rationale": "Per GAMP5_Guide.pdf [GAMP5_Rev2] (p.42): ...",
    "Reg_Versions_Cited": ["GAMP5_Rev2"]
}
```

**Search Output Format:**
```python
{
    "query": "temperature monitoring",
    "total_results": 3,
    "results": [
        {
            "chunk_id": "abc123",
            "text": "Temperature monitoring is critical...",
            "source_document": "GAMP5_Guide.pdf",
            "page_number": 42,
            "similarity_score": 0.87,
            "reg_version": "GAMP5_Guide"
        }
    ]
}
```

**Criticality Classification Logic:**

| Criticality | Indicators |
|-------------|------------|
| HIGH | patient, safety, critical, gxp, compliance, validation, sterile, batch, release, adverse, pharmacovigilance, clinical, regulatory, fda, ema |
| MEDIUM | quality, audit, traceability, calibration, deviation, capa, change control, training, document, sop, warehouse, inventory, temperature |
| LOW | Administrative functions, non-GxP systems, convenience features |

**Dependencies:**
- Pinecone (csv-knowledge-base index)
- OpenAI (text-embedding-3-small)

**Usage Example:**
```python
from Agents.requirement_architect import (
    RequirementArchitect,
    RegulatoryContextNotFoundError
)

architect = RequirementArchitect()

# Search for relevant GAMP 5/CSA content
results = architect.search("temperature monitoring requirements")
for r in results.results:
    print(f"{r.source_document} (p.{r.page_number}): {r.text[:100]}...")

# Generate URS (requires at least one matching chunk)
try:
    urs = architect.generate_urs("I want to track warehouse temp")
    print(urs)
except RegulatoryContextNotFoundError as e:
    print(f"Error: {e}")

# Transform URS to UR/FR (deterministic, no LLM calls)
ur_fr = architect.transform_urs_to_ur_fr(
    urs=urs,
    role="Lab Technician",
    category="General",
    risk_assessment="GxP Indirect",
    implementation_method="Configured",
    additional_context={
        "system_description": "LabCore LIMS v4.2 — cloud-hosted",
        "workshop_notes": "Chain-of-custody is safety-critical",
        "roles_and_permissions": "Technician: receipt/transfer\nSupervisor: disposal",
        "lucidchart_url": "https://lucid.app/example",
    },
)
print(ur_fr["user_requirement"]["risk_level"])   # "High"
print(ur_fr["user_requirement"]["test_strategy"]) # "OQ and/or UAT"
```

**UR/FR Output Format:**
```python
{
    "urs_id": "URS-7.1",
    "requirement_summary": "The system shall track warehouse temperature.",
    "category": "General",
    "user_requirement": {
        "ur_id": "UR-1",
        "statement": "As a User, there will be track warehouse temperature so that the requirement is fulfilled.",
        "risk_assessment": "GxP Indirect",
        "implementation_method": "Configured",
        "risk_level": "High",
        "test_strategy": "OQ and/or UAT",
        "risk_note": "Final Risk Profiling will be decided with stakeholders..."
    },
    "functional_requirements": [
        {
            "fr_id": "FR-1",
            "parent_ur_id": "UR-1",
            "statement": "The system shall track warehouse temperature",
            "acceptance_criteria": ["Given/When/Then..."]
        }
    ],
    "assumptions_and_dependencies": ["...", "System Description: ...", "Workshop Notes: ..."],
    "compliance_notes": ["Cross-reference SOP-436231...", "...", "User Roles & Permissions: ..."],
    "implementation_notes": ["...", "Diagram Reference: https://...", "Diagram content provided inline."],
    "reg_versions_cited": ["GAMP5_Rev2"],
    "additional_context": {
        "system_description": "...",
        "workshop_notes": "...",
        "roles_and_permissions": "...",
        "lucidchart_url": "...",
        "lucidchart_content": "..."
    }
}
```

### Agents/verification_agent.py

**Verification Agent** - Reviews URS output from the RequirementArchitect against GAMP 5 regulatory text in Pinecone. Rejects non-compliant drafts and logs Compliance Exceptions.

**Class: `VerificationAgent`**

Runs three independent checks on each URS document:

1. **Criticality Alignment** - Detects under-classification by scanning GAMP 5 chunks for high-risk indicators when criticality is Low or Medium.
2. **Rationale Relevance** - Verifies the best Pinecone match score meets the relevance threshold (0.45).
3. **Contradiction Scan** - Matches known contradiction phrase pairs (e.g. "skip validation" vs. GAMP 5 "validation is required") across validation, testing, audit trail, and change control domains.

**Enums:**
- `Verdict`: APPROVED, REJECTED
- `CheckStatus`: PASS, FAIL

**Data Classes:**
- `VerificationFinding`: check_name, status, detail, gamp5_reference
- `VerificationResult`: urs_id, verdict, findings

**Exception Classes:**
- `VerificationError` (CSV-010) - Base verification error
- `InvalidURSError` (CSV-011) - URS missing required fields

**Core Methods:**

| Method | Input | Output | Purpose |
|--------|-------|--------|---------|
| `verify_urs()` | urs: dict, min_score: float | VerificationResult | Verify a single URS against GAMP 5 text |
| `verify_batch()` | urs_list: List[dict], min_score: float | List[VerificationResult] | Verify multiple URS documents |

**Configuration Constants:**

| Constant | Value | Purpose |
|----------|-------|---------|
| `VERIFICATION_TOP_K` | 5 | Max Pinecone results per query |
| `VERIFICATION_MIN_SCORE` | 0.35 | Minimum similarity score for retrieved chunks |
| `RATIONALE_RELEVANCE_THRESHOLD` | 0.45 | Minimum score for rationale to be considered relevant |

**High-Risk Indicators:**
patient, safety, critical, gxp, sterile, batch release, adverse event, pharmacovigilance, clinical, life-sustaining, life-supporting, validated, 21 cfr part 11

**Contradiction Pairs:**

| Requirement Phrase | Opposing GAMP 5 Keyword |
|--------------------|------------------------|
| skip validation, no validation required | validation, shall be validated |
| skip testing, no testing required | testing, shall be tested, test plan |
| no audit trail, disable audit | audit trail, traceability, 21 cfr part 11 |
| no change control, bypass change control | change control, change management |

**Audit Events Logged:**
1. `URS_VERIFIED` - URS passed all three checks (Compliance Impact: Regulatory Compliance)
2. `COMPLIANCE_EXCEPTION` - URS rejected due to check failure (Compliance Impact: Compliance Exception)
3. `URS_BATCH_VERIFIED` - Batch verification completed (Compliance Impact: Regulatory Compliance)

**Verification Result Output Format:**
```python
{
    "URS_ID": "URS-7.1",
    "Verdict": "Approved",  # or "Rejected"
    "Findings": [
        {
            "check_name": "Criticality Alignment",
            "status": "Pass",
            "detail": "Criticality Medium is consistent with ...",
            "gamp5_reference": "Per GAMP5_Guide.pdf [GAMP5_Guide] (p.42): ..."
        },
        {
            "check_name": "Rationale Relevance",
            "status": "Pass",
            "detail": "Best GAMP 5 match score is 0.87, above ...",
            "gamp5_reference": "Per GAMP5_Guide.pdf [GAMP5_Guide] (p.42): ..."
        },
        {
            "check_name": "Contradiction Scan",
            "status": "Pass",
            "detail": "No contradictions detected ...",
            "gamp5_reference": "Per GAMP5_Guide.pdf [GAMP5_Guide] (p.42): ..."
        }
    ]
}
```

**Dependencies:**
- Pinecone (csv-knowledge-base index)
- OpenAI (text-embedding-3-small)

**Usage Example:**
```python
from Agents.verification_agent import (
    VerificationAgent,
    InvalidURSError
)

agent = VerificationAgent()

# Verify a single URS from RequirementArchitect
urs = {
    "URS_ID": "URS-7.1",
    "Requirement_Statement": "The system shall track warehouse temperature.",
    "Criticality": "Medium",
    "Regulatory_Rationale": "Per GAMP 5 Guide (p.42): ..."
}

result = agent.verify_urs(urs)
print(result.verdict)       # "Approved" or "Rejected"
print(result.is_rejected)   # True/False

for finding in result.findings:
    print(f"{finding.check_name}: {finding.status} - {finding.detail}")

# Batch verification
results = agent.verify_batch([urs1, urs2, urs3])
rejected = [r for r in results if r.is_rejected]
```

### Agents/integrity_manager.py

**Integrity Manager Module** - Provides a central, append-only CSV audit trail and optional logic archives for AI reasoning transparency.

**Constants:**

| Constant | Value | Purpose |
|----------|-------|---------|
| `AUDIT_TRAIL_PATH` | `output/audit_trail.csv` | Central CSV audit trail |
| `LOGIC_ARCHIVE_DIR` | `output/logic_archives/` | Directory for JSON logic-archive files |
| `_ARCHIVE_SCHEMA_VERSION` | `"1.0.0"` | Schema version embedded in each archive |

**Core Functions:**

| Function | Input | Output | Purpose |
|----------|-------|--------|---------|
| `log_audit_event()` | agent_name, action, user_id, decision_logic, compliance_impact, audit_path, thought_process | str (SHA-256 hash) | Append audit record to CSV; optionally write logic archive |
| `_compute_reasoning_hash()` | timestamp, user_id, agent_name, action, decision_logic, compliance_impact | str (SHA-256 hex) | Tamper-evident hash over audit row fields |
| `_validate_thought_process()` | thought_process: Dict | None | Validates dict has `inputs`, `steps` (list), `outputs` keys |
| `_write_logic_archive()` | timestamp, agent_name, action, user_id, compliance_impact, decision_logic, audit_trail_hash, thought_process | Path | Write hidden JSON archive cross-referenced to CSV row |
| `_ensure_csv_header()` | path: Path | None | Write CSV header if file is new or empty |

**Logic Archive Feature:**

When `thought_process` is passed to `log_audit_event()`, a hidden dot-prefixed JSON file is written to `output/logic_archives/` containing the full AI reasoning chain (inputs, intermediate steps, outputs). The archive is cross-referenced to the CSV audit trail row via the SHA-256 reasoning hash and includes its own tamper-evident integrity hash.

**`thought_process` Required Shape:**
```python
{
    "inputs": { ... },   # Dict - agent inputs
    "steps": [ ... ],    # List - intermediate reasoning steps
    "outputs": { ... },  # Dict - agent outputs
}
```

**Logic Archive JSON Schema:**
```json
{
    "$schema_version": "1.0.0",
    "archive_type": "logic_archive",
    "audit_trail_hash": "<SHA-256 from CSV row>",
    "timestamp": "<ISO-8601>",
    "agent_name": "...",
    "action": "...",
    "user_id": "...",
    "compliance_impact": "...",
    "decision_logic_summary": "...",
    "inputs": { },
    "steps": [ ],
    "outputs": { },
    "integrity": {
        "archive_hash": "<SHA-256 of JSON content>",
        "algorithm": "sha256"
    }
}
```

**Archive Filename Convention:** `.{ACTION}_{YYYYMMDDTHHMMSSZ}_{hash[:8]}.json`

**Backward Compatibility:** The `thought_process` parameter defaults to `None`. All existing callers of `log_audit_event()` are unaffected.

**Thread Safety:** Archive writes occur inside the same `_write_lock` as CSV writes, ensuring the CSV row and JSON file are atomically paired.

**Audit Events Logged:**
All agent actions across the system are logged through this module. See `_IMPACT_MAP` for the full action-to-compliance-impact mapping.

**Usage Example:**
```python
from Agents.integrity_manager import log_audit_event

# Without logic archive (existing behavior)
reasoning_hash = log_audit_event(
    agent_name="RiskStrategist",
    action="RISK_ASSESSMENT_COMPLETED",
    decision_logic="RPN=6, Medium risk",
)

# With logic archive
reasoning_hash = log_audit_event(
    agent_name="RequirementArchitect",
    action="URS_GENERATED",
    decision_logic="Generated URS-7.1 from warehouse temp requirement",
    thought_process={
        "inputs": {"requirement": "Track warehouse temperature"},
        "steps": [
            "Queried Pinecone for GAMP 5 context",
            "Classified criticality as Medium",
            "Built regulatory rationale from page 42",
        ],
        "outputs": {"urs_id": "URS-7.1", "criticality": "Medium"},
    },
)
```

### scripts/draft_urs.py

**URS Drafting Script** - Generates complete URS documents from project descriptions.

**Features:**
- Interactive mode for entering requirements
- File input mode for batch processing
- Command-line arguments for automation
- Outputs Markdown files to `output/urs/`

**Core Functions:**

| Function | Input | Output | Purpose |
|----------|-------|--------|---------|
| `draft_urs()` | project_name, project_description | dict | Main entry point for URS generation |
| `parse_requirements()` | project_description | List[str] | Parses bullets/numbered lists into requirements |
| `generate_urs_table()` | requirements, project_name | str | Generates Markdown table format |
| `save_urs_document()` | content, project_name | Path | Saves to output/urs/ directory |

**Usage:**
```bash
# Interactive mode
python scripts/draft_urs.py

# From file
python scripts/draft_urs.py -f requirements.txt -n "My Project"

# Direct input
python scripts/draft_urs.py -n "Warehouse System" -r "Track temperature" "Monitor humidity"

# With custom similarity threshold
python scripts/draft_urs.py -n "Project" -r "requirement" --min-score 0.4
```

**Output Format:**
Generates a Markdown file with:
- Header with project name and timestamp
- Requirements table (URS ID, Statement, Criticality, Rationale)
- Detailed requirements section with full regulatory rationale
- List of failed requirements (if any)

**Example Output File:** `output/urs/URS_Warehouse_System_20240115_143022.md`

### utils/pdf_generator.py

**PDF Generators** - Converts approved URS dictionaries and combined Validation Reports into professional PDFs with a Manifestation of Signature page for 21 CFR Part 11 compliance.

**Core Functions:**

| Function | Input | Output | Purpose |
|----------|-------|--------|---------|
| `generate_urs_pdf()` | urs: dict, signer_name: str, meaning: str | bytes | Generate a two-page PDF from an approved URS |
| `generate_validation_report_pdf()` | ur_fr: dict, test_script: dict, signer_name: str, meaning: str | bytes | Generate combined Validation Report PDF |

**Parameters:**

| Parameter | Type | Default | Purpose |
|-----------|------|---------|---------|
| `urs` | Dict[str, Any] | required | URS dict with URS_ID, Requirement_Statement, Criticality, Regulatory_Rationale, Reg_Versions_Cited |
| `signer_name` | str | required | Full name of the approver |
| `meaning` | str | "Approval of Requirements" | Meaning of the electronic signature |

**PDF Structure:**

- **Page 1 — URS Document:**
  - Branded header (EVOLV | The Validation Factory)
  - URS ID and generation timestamp
  - Requirement Statement
  - Criticality (color-coded: High=red, Medium=amber, Low=green)
  - Regulatory Rationale (split by citation)
  - Regulatory Versions Cited
  - Page footer with page number and date

- **Page 2 — Manifestation of Signature:**
  - Title: "Manifestation of Signature"
  - Signature table with Document, Signer Name, Timestamp (UTC), Meaning
  - Signature and date lines
  - 21 CFR Part 11 compliance note

**Dependencies:**
- fpdf2

**Usage Example:**
```python
from utils.pdf_generator import generate_urs_pdf

urs = {
    "URS_ID": "URS-7.1",
    "Requirement_Statement": "The system shall track warehouse temperature.",
    "Criticality": "Medium",
    "Regulatory_Rationale": "Per GAMP5_Guide.pdf [GAMP5_Rev2] (p.42): ...",
    "Reg_Versions_Cited": ["GAMP5_Rev2"],
}

pdf_bytes = generate_urs_pdf(
    urs=urs,
    signer_name="Jane Smith",
    meaning="Approval of Requirements",
)

# Write to file
with open("URS-7.1.pdf", "wb") as f:
    f.write(pdf_bytes)

# Or use with Streamlit
st.download_button("Download PDF", data=pdf_bytes, file_name="URS-7.1.pdf", mime="application/pdf")
```

**Validation Report PDF Structure:**

- **Page 1 — Cover (Portrait):** Title, doc ID, key-value summary (category, risk, strategy, script ID), requirement summary, assumptions, compliance notes, reg versions
- **Page 2 — UR/FR Table (Landscape):** UR summary metadata, FR table (FR ID, Parent UR, Statement, Acceptance Criteria)
- **Page 3 — Test Script Table (Landscape):** Script metadata, steps table (Type, #, Title, Instruction, Expected Result, Case, Ref)
- **Page 4 — Regulatory Justification (Portrait):** Full justification text (if present)
- **Page 5 — Manifestation of Signature (Portrait):** 21 CFR Part 11 signature page

**Validation Report Usage Example:**
```python
from utils.pdf_generator import generate_validation_report_pdf

# ur_fr from RequirementArchitect, test_script from DeltaAgent
pdf_bytes = generate_validation_report_pdf(
    ur_fr=ur_fr,
    test_script=test_script,
    signer_name="Jane Smith",
    meaning="Approval of Validation Report",
)

st.download_button("Download Validation Report", data=pdf_bytes, file_name="report.pdf", mime="application/pdf")
```

### Agents/delta_agent.py

**Delta Agent** - Facade for CSA testing strategy determination, test script generation, and deterministic CSA test script generation from UR/FR documents.

**Enums:**
- `CSATestType`: `INFORMAL`, `FORMAL_OQ`, `FORMAL_UAT`
- `StepType`: `SETUP`, `EXECUTION`
- `TestCaseType`: `POSITIVE`, `NEGATIVE`, `EDGE_CASE`

**Data Classes:**
- `CSATestStep`: step_type, step_number, step_title, step_instruction, expected_result, test_case_type, requirement_reference
  - `to_dict()` → serializes to dict matching Excel column structure

**Exception Classes:**
- `DeltaAgentError` (CSV-012) - Delta agent processing failed

**Core Methods:**

| Method | Input | Output | Purpose |
|--------|-------|--------|---------|
| `determine_testing_strategy()` | risk_level: RiskLevel | TestingStrategy | CSA strategy from risk level |
| `generate_test_script()` | urs: dict | dict | Generate test script from URS (LLM-based) |
| `generate_test_batch()` | urs_list: List[dict] | List[dict] | Batch test script generation |
| `generate_csa_test_from_ur_fr()` | ur_fr: dict, test_type: str | dict | Generate CSA test from UR/FR (deterministic) |
| `generate_csa_test_batch()` | ur_fr_list: List[dict], test_type: str | List[dict] | Batch CSA test generation from UR/FR |

**Static Helper Methods:**

| Method | Purpose |
|--------|---------|
| `_build_setup_steps()` | Common setup steps (login, navigate, prepare data) |
| `_build_positive_steps()` | Positive execution steps per FR |
| `_build_negative_steps()` | Negative execution steps per FR |
| `_build_edge_case_steps()` | Edge-case execution steps per FR |
| `_build_uat_steps()` | UAT business-process steps (end-to-end) |
| `_build_charter_steps()` | Unscripted exploratory charter steps |
| `_build_quality_checklist()` | Self-check quality dict |

**Routing Logic (``generate_csa_test_from_ur_fr()``):**

| Risk Level | Test Type | Steps Generated |
|------------|-----------|-----------------|
| High | Informal | Setup + positive + negative + edge per FR |
| High | Formal OQ | Setup + positive per FR |
| High | Formal UAT | Setup + UAT business-process per FR |
| Medium/Low | Any | Charter (exploratory) steps |

**Scripted Output (High risk):**
```python
{
    "script_id": "TS-URS-7.1",
    "urs_id": "URS-7.1",
    "ur_id": "UR-1",
    "test_type": "Informal",
    "risk_level": "High",
    "test_strategy": "OQ and/or UAT",
    "generated_at": "2024-...",
    "steps": [
        {
            "step_type": "Setup",
            "step_number": 1,
            "step_title": "Login as System Owner",
            "step_instruction": "Log into the application...",
            "expected_result": "",
            "test_case_type": "",
            "requirement_reference": ""
        },
        {
            "step_type": "Execution",
            "step_number": 1,
            "step_title": "Verify FR-1 - Positive",
            "step_instruction": "...",
            "expected_result": "System records temperature...",
            "test_case_type": "Positive",
            "requirement_reference": "UR-1 / FR-1"
        }
    ],
    "quality_checklist": {
        "steps_clear_and_sequential": true,
        "expected_results_observable": true,
        "execution_steps_have_references": true,
        "test_types_assigned": true,
        "no_redundant_steps": true
    }
}
```

**Charter Output (Medium/Low risk):**
```python
{
    "script_id": "TC-URS-7.1",
    "urs_id": "URS-7.1",
    "ur_id": "UR-1",
    "test_type": "Informal",
    "risk_level": "Medium",
    "test_strategy": "Informal",
    "generated_at": "...",
    "steps": [
        {
            "step_type": "Setup",
            "step_number": 1,
            "step_title": "Establish test environment",
            "step_instruction": "Confirm system access...",
            "expected_result": "",
            "test_case_type": "",
            "requirement_reference": ""
        },
        {
            "step_type": "Execution",
            "step_number": 1,
            "step_title": "Exploratory: Verify FR-1 core functionality",
            "step_instruction": "Using tester expertise, exercise...",
            "expected_result": "Feature operates as intended...",
            "test_case_type": "Positive",
            "requirement_reference": "UR-1 / FR-1"
        }
    ],
    "quality_checklist": { ... }
}
```

**Audit Events Logged:**
1. `CSA_TEST_SCRIPT_GENERATED` - High risk scripted test generated (Compliance Impact: Validation Evidence)
2. `CSA_TEST_CHARTER_GENERATED` - Medium/Low risk charter generated (Compliance Impact: Validation Evidence)
3. `CSA_TEST_BATCH_GENERATED` - Batch CSA test generation completed (Compliance Impact: Validation Evidence)

**Dependencies:**
- None (fully deterministic, no LLM or Pinecone calls)

**Usage Example:**
```python
from Agents.delta_agent import DeltaAgent

agent = DeltaAgent()

# Assume ur_fr from RequirementArchitect.transform_urs_to_ur_fr()
ur_fr = {
    "urs_id": "URS-7.1",
    "requirement_summary": "The system shall track warehouse temperature.",
    "category": "General",
    "user_requirement": {
        "ur_id": "UR-1",
        "statement": "As a User, there will be track warehouse temperature...",
        "risk_assessment": "GxP Indirect",
        "implementation_method": "Configured",
        "risk_level": "High",
        "test_strategy": "OQ and/or UAT",
    },
    "functional_requirements": [
        {
            "fr_id": "FR-1",
            "parent_ur_id": "UR-1",
            "statement": "The system shall track warehouse temperature",
            "acceptance_criteria": ["Given/When/Then..."],
        }
    ],
}

# Generate informal scripted test (High risk)
script = agent.generate_csa_test_from_ur_fr(ur_fr, "Informal")
print(script["script_id"])  # "TS-URS-7.1"
print(len(script["steps"]))  # Setup + positive + negative + edge

# Generate OQ test (High risk, positive only)
oq = agent.generate_csa_test_from_ur_fr(ur_fr, "Formal OQ")

# Generate UAT test (High risk, business-process)
uat = agent.generate_csa_test_from_ur_fr(ur_fr, "Formal UAT")

# Batch generation
results = agent.generate_csa_test_batch([ur_fr], "Informal")
```

### Agents/readiness_agent.py

**AI Readiness Agent** - Deterministic classification engine behind the **AI Validation Readiness Sprint**. Takes a client AI inventory and produces the full sprint deliverable set: Annex 22 scope, EU AI Act class and obligation date, GAMP category, CSA rigour, control gaps, a sequenced remediation roadmap and a portfolio readiness score.

**No LLM, embedding or Pinecone call is made.** The same inventory always yields the same classification, which is what makes an assessment sold as regulatory evidence defensible.

**Class: `ReadinessAgent`**

**Enums:** `GxPImpact`, `ModelType`, `LearningMode`, `AutonomyLevel`, `SupplierType`, `BusinessDomain`, `RegulatoryRole`, `Annex22Scope`, `AIActClass`, `GAMPCategory`, `ValidationRigour`, `GapSeverity`, `Priority`

**Data Classes:** `Control`, `AISystemIntake`, `ControlGap`, `SystemAssessment`

**Exception Classes:**
- `ReadinessError` (CSV-070) - Readiness assessment failed
- `InvalidSystemError` (CSV-071) - AI system intake record invalid

**Core Methods:**

| Method | Input | Output | Purpose |
|--------|-------|--------|---------|
| `assess_portfolio()` | client_name, systems, assessor | dict | Full sprint report (single entry point) |
| `assess_system()` | intake: AISystemIntake | SystemAssessment | Classify one AI system |
| `classify_annex22()` | intake, resolved | (Annex22Scope, flags) | EU GMP Annex 22 scope + draft flags |
| `classify_ai_act()` | intake, resolved | (AIActClass, basis, date) | EU AI Act class and obligation date |
| `classify_gamp()` | resolved | (GAMPCategory, subtype) | GAMP 5 category + AI subtype |
| `determine_rigour()` | scope, ai_act, resolved | (ValidationRigour, text) | CSA-aligned assurance effort |
| `required_controls()` | intake, resolved, scope, ai_act | List[str] | Required control IDs |
| `divergence_note()` | scope, ai_act | str | Explain framework mismatches |

**`REG_STATUS` register:** every regulatory date and scope statement the engine relies on lives in one dict with `status`, `applies_from`, `note` and `verify_at`. **Review it before each engagement.** At time of writing EU GMP Annex 22 was still a **draft** and the EU AI Act Annex III date had been deferred by the Digital Omnibus. The PDF surfaces this as an explicit caution; never strip it.

**Control set (`CONTROL_SET`):** 16 weighted controls (CTL-01 to CTL-16) spanning intended use, human oversight, data governance, acceptance criteria, drift monitoring, change control, explainability, Part 11 audit trail, e-signature, supplier evidence, bias testing, privacy, fallback, RBAC, periodic review and inventory registration. Each carries `weight` (drives the score) and `effort_days` (sizes the roadmap).

**Audit Events Logged:**
1. `AI_READINESS_PORTFOLIO_ASSESSED` - Assessment completed, with a logic archive of the reasoning chain (Compliance Impact: Regulatory Compliance)
2. `AI_READINESS_ASSESSMENT_FAILED` - Intake validation failed (Compliance Impact: Regulatory Compliance)

**Usage:**
```bash
# Day 1: hand the client a blank intake sheet + vocabulary guide
python scripts/run_readiness_sprint.py --template output/readiness/intake_template.csv

# Day 8: classify the completed inventory
python scripts/run_readiness_sprint.py -f inventory.csv -n "Acme Pharma" -s "A. Assessor"

# Worked example
python scripts/run_readiness_sprint.py --demo

# Regression check
python scripts/smoke_test_readiness.py
```

Outputs land in `output/readiness/` as `AIRA-<CLIENT>-<timestamp>.json` and `.pdf`. The UI equivalent is **Page 17 (AI Readiness)**.

**Readiness PDF:** `utils/pdf_generator.py:generate_readiness_report_pdf()` renders cover + score, critical findings, framework divergence, system classification table (landscape), remediation roadmap (landscape), regulatory basis register, and a Manifestation of Signature page.

## URS Traceability Index

| URS ID | Requirement | Implemented In |
|--------|-------------|----------------|
| URS-1.1 | Accept change requests from ServiceNow | `API/main.py:receive_servicenow_change()` |
| URS-1.2 | Acknowledge receipt of change requests | `API/main.py:ChangeRequestResponse` |
| URS-2.1 | Maintain 21 CFR Part 11 compliant audit trail | `API/main.py:log_audit_event()` |
| URS-3.1 | Classify risk as Low, Medium, or High | `Agents/risk_strategist.py:RiskLevel` |
| URS-3.2 | Assess severity based on patient impact | `Agents/risk_strategist.py:Severity` |
| URS-3.3 | Assess occurrence likelihood | `Agents/risk_strategist.py:Occurrence` |
| URS-3.4 | Assess detectability of failures | `Agents/risk_strategist.py:Detectability` |
| URS-4.1 | Recommend testing strategy per CSA | `Agents/risk_strategist.py:TestingStrategy` |
| URS-4.2 | Calculate risk using GAMP 5 methodology | `Agents/risk_strategist.py:calculate_risk_score()` |
| URS-4.3 | Classify RPN into risk categories | `Agents/risk_strategist.py:_determine_risk_level()` |
| URS-4.4 | Recommend CSA testing strategy | `Agents/risk_strategist.py:get_csa_testing_strategy()` |
| URS-4.5 | Map external criticality to severity | `Agents/risk_strategist.py:map_criticality_to_severity()` |
| URS-4.6 | Map change type to occurrence | `Agents/risk_strategist.py:map_change_type_to_occurrence()` |
| URS-4.7 | Assess risk for all change requests | `Agents/risk_strategist.py:assess_change_request()` |
| URS-6.1 | Generate URS from natural language input | `Agents/requirement_architect.py:generate_urs()` |
| URS-6.2 | Classify requirements as High/Med/Low | `Agents/requirement_architect.py:Criticality` |
| URS-6.3 | Output structured URS documents | `Agents/requirement_architect.py:URSDocument` |
| URS-6.4 | Provide JSON output format | `Agents/requirement_architect.py:URSDocument.to_dict()` |
| URS-6.5 | Connect to Pinecone knowledge base | `Agents/requirement_architect.py:RequirementArchitect.__init__()` |
| URS-6.6 | Validate environment before processing | `Agents/requirement_architect.py:_validate_dependencies()` |
| URS-6.7 | Embed user input for similarity search | `Agents/requirement_architect.py:_get_embedding()` |
| URS-6.8 | Retrieve relevant GAMP 5 sections | `Agents/requirement_architect.py:_query_pinecone()` |
| URS-6.9 | Assess requirement criticality | `Agents/requirement_architect.py:_determine_criticality()` |
| URS-6.10 | Assign unique URS identifiers | `Agents/requirement_architect.py:_generate_urs_id()` |
| URS-6.11 | Provide regulatory justification | `Agents/requirement_architect.py:_build_regulatory_rationale()` |
| URS-6.12 | Format requirements per standards | `Agents/requirement_architect.py:_format_requirement_statement()` |
| URS-6.13 | Require regulatory context for URS | `Agents/requirement_architect.py:RegulatoryContextNotFoundError` |
| URS-6.14 | Return structured search results | `Agents/requirement_architect.py:SearchResult` |
| URS-6.15 | Search knowledge base for context | `Agents/requirement_architect.py:search()` |
| URS-7.1 | Generate URS documents from project input | `scripts/draft_urs.py:draft_urs()` |
| URS-7.2 | Parse requirements from description | `scripts/draft_urs.py:parse_requirements()` |
| URS-7.3 | Output URS as Markdown table | `scripts/draft_urs.py:generate_urs_table()` |
| URS-7.4 | Save URS to output/urs directory | `scripts/draft_urs.py:save_urs_document()` |
| URS-7.5 | Accept interactive user input | `scripts/draft_urs.py:interactive_input()` |
| URS-12.1 | Verify generated URS against GAMP 5 text | `Agents/verification_agent.py:VerificationAgent.verify_urs()` |
| URS-12.2 | Reject URS drafts that contradict regulatory guidance | `Agents/verification_agent.py:VerificationAgent.verify_urs()` |
| URS-12.3 | Report verification errors | `Agents/verification_agent.py:VerificationError` |
| URS-12.4 | Produce structured verification findings | `Agents/verification_agent.py:VerificationFinding` |
| URS-12.5 | Connect to Pinecone for verification queries | `Agents/verification_agent.py:VerificationAgent.__init__()` |
| URS-12.6 | Validate environment before verification | `Agents/verification_agent.py:VerificationAgent._validate_dependencies()` |
| URS-12.7 | Embed text for verification queries | `Agents/verification_agent.py:VerificationAgent._get_embedding()` |
| URS-12.8 | Retrieve GAMP 5 text for verification | `Agents/verification_agent.py:VerificationAgent._query_pinecone()` |
| URS-12.9 | Validate URS input before verification | `Agents/verification_agent.py:VerificationAgent._validate_urs()` |
| URS-12.10 | Detect criticality misclassification | `Agents/verification_agent.py:VerificationAgent._check_criticality_alignment()` |
| URS-12.11 | Verify rationale relevance | `Agents/verification_agent.py:VerificationAgent._check_rationale_relevance()` |
| URS-12.12 | Detect contradictions between URS and GAMP 5 | `Agents/verification_agent.py:VerificationAgent._check_contradictions()` |
| URS-12.13 | Support batch verification | `Agents/verification_agent.py:VerificationAgent.verify_batch()` |
| URS-13.1 | Archive AI reasoning alongside audit records | `Agents/integrity_manager.py:log_audit_event()` |
| URS-13.2 | Validate thought-process payload shape | `Agents/integrity_manager.py:_validate_thought_process()` |
| URS-13.3 | Write tamper-evident logic-archive JSON | `Agents/integrity_manager.py:_write_logic_archive()` |
| URS-13.4 | Cross-reference archive to CSV audit row | `Agents/integrity_manager.py:_write_logic_archive()` |
| URS-13.5 | Compute integrity hash for archive file | `Agents/integrity_manager.py:_write_logic_archive()` |
| URS-15.1 | Generate URS as professional PDF | `utils/pdf_generator.py:generate_urs_pdf()` |
| URS-15.2 | Append Manifestation of Signature page | `utils/pdf_generator.py:generate_urs_pdf()` |
| URS-15.3 | Include signer name, timestamp, and meaning | `utils/pdf_generator.py:generate_urs_pdf()` |
| URS-15.4 | Provide PDF download from Streamlit UI | `frontend/app.py` (Page 2) |
| URS-14.1 | Derive reg version from PDF filename at ingestion | `scripts/ingest_docs.py:_derive_reg_version()` |
| URS-14.2 | Store reg_version in Pinecone chunk metadata | `scripts/ingest_docs.py:DocumentChunk.to_metadata()` |
| URS-14.3 | Propagate reg_version through search results | `Agents/requirement_architect.py:SearchResult` |
| URS-14.4 | Include reg version in verification citations | `Agents/verification_agent.py:_format_gamp5_ref()` |
| URS-14.5 | Include reg version in URS rationale citations | `Agents/requirement_architect.py:_build_regulatory_rationale()` |
| URS-14.6 | Collect Reg_Versions_Cited per URS | `Agents/requirement_architect.py:generate_urs()` |
| URS-14.7 | Include regulatory version footer in URS document | `scripts/draft_urs.py:generate_urs_table()` |
| URS-14.8 | Detect new regulatory versions at ingestion | `scripts/ingest_docs.py:ingest_documents()` |
| URS-14.9 | Detect new regulatory versions at query time | `Agents/requirement_architect.py:search()` |
| URS-14.10 | Detect new regulatory versions during verification | `Agents/verification_agent.py:verify_urs()` |
| URS-14.11 | Include reg version in gap analysis citations | `Agents/ingestor_agent.py:analyze_gaps()` |
| URS-16.1 | Classify UR risk assessment and implementation method | `Agents/requirement_architect.py:RiskAssessmentCategory, ImplementationMethod` |
| URS-16.2 | Determine UR/FR risk level from matrix | `Agents/requirement_architect.py:_determine_ur_fr_risk_level()` |
| URS-16.3 | Determine UR/FR test strategy from matrix | `Agents/requirement_architect.py:_determine_ur_fr_test_strategy()` |
| URS-16.4 | Decompose URS into functional requirements | `Agents/requirement_architect.py:_split_requirement_to_frs()` |
| URS-16.5 | Generate acceptance criteria for FRs | `Agents/requirement_architect.py:_generate_acceptance_criteria()` |
| URS-16.6 | Transform URS to UR/FR document | `Agents/requirement_architect.py:transform_urs_to_ur_fr()` |
| URS-16.7 | Log UR/FR transformation to audit trail | `Agents/requirement_architect.py:transform_urs_to_ur_fr()` |
| URS-17.1 | Generate CSA test scripts from UR/FR documents | `Agents/delta_agent.py:generate_csa_test_from_ur_fr()` |
| URS-17.2 | Support informal, OQ, and UAT test types | `Agents/delta_agent.py:CSATestType` |
| URS-17.3 | Separate setup from execution steps | `Agents/delta_agent.py:_build_setup_steps()` |
| URS-17.4 | Classify steps as positive, negative, or edge case | `Agents/delta_agent.py:TestCaseType` |
| URS-17.5 | Produce tabular test steps with standard columns | `Agents/delta_agent.py:CSATestStep` |
| URS-17.6 | Generate UAT business-process test steps | `Agents/delta_agent.py:_build_uat_steps()` |
| URS-17.7 | Generate unscripted test charters for medium/low risk | `Agents/delta_agent.py:_build_charter_steps()` |
| URS-17.8 | Support batch CSA test generation | `Agents/delta_agent.py:generate_csa_test_batch()` |
| URS-18.1 | Generate combined Validation Report PDF | `utils/pdf_generator.py:generate_validation_report_pdf()` |
| URS-18.2 | Include cover page with summary metadata | `utils/pdf_generator.py:generate_validation_report_pdf()` |
| URS-18.3 | Include landscape UR/FR and test script tables | `utils/pdf_generator.py:_table_page()` |
| URS-18.4 | Include regulatory justification page | `utils/pdf_generator.py:generate_validation_report_pdf()` |
| URS-18.5 | Include Manifestation of Signature page | `utils/pdf_generator.py:generate_validation_report_pdf()` |
| URS-18.6 | Provide Validation Report download from Streamlit UI | `frontend/app.py` (Page 6) |
| URS-19.1 | Detect ambiguous language in human-written requirements | `utils/demo_comparison.py:detect_ambiguities()` |
| URS-19.2 | Detect missing regulatory controls | `utils/demo_comparison.py:detect_regulatory_gaps()` |
| URS-19.3 | Rewrite requirements to audit-ready format | `utils/demo_comparison.py:rewrite_requirement()` |
| URS-19.4 | Evaluate and score requirement quality | `utils/demo_comparison.py:evaluate_requirements()` |
| URS-19.5 | Inject AI output into .docx templates | `utils/demo_comparison.py:inject_into_docx()` |
| URS-19.6 | Display side-by-side comparison with cost analysis | `frontend/app.py` (Page 8) |
| URS-19.7 | Provide CSV, PDF, and Word Factory exports | `frontend/app.py` (Page 8) |
| URS-20.1 | Generate intelligence from requirements context | `Agents/intelligence_engine.py:IntelligenceEngine.generate_intelligence()` |
| URS-20.2 | Validate LLM dependencies for Intelligence Engine | `Agents/intelligence_engine.py:IntelligenceEngine.__init__()` |
| URS-20.3 | Produce structured intelligence package | `Agents/intelligence_engine.py:IntelligenceResult` |
| URS-20.4 | Generate Mermaid.js workflow diagram | `Agents/intelligence_engine.py:IntelligenceEngine._generate_mermaid_diagram()` |
| URS-20.5 | Categorise requirements and generate acceptance criteria | `Agents/intelligence_engine.py:IntelligenceEngine._analyse_requirements()` |
| URS-20.6 | Find security gaps in workflow vs. security matrix | `Agents/intelligence_engine.py:IntelligenceEngine._find_security_gaps()` |
| URS-20.7 | Display split-screen Intelligence Dashboard in UI | `frontend/app.py` (Page 2) |
| URS-20.8 | Provide editable Risk Rank toggle in Smart Table | `frontend/app.py` (Page 2, `p2_smart_table` data_editor) |
| URS-21.1 | Accept multi-section GxP requirement input | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine.refine_to_smart()` |
| URS-21.2 | Detect FDA/EMA 2026 AI Guidance triggers | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._detect_fda_ema_flags()` |
| URS-21.3 | Rewrite vague requirements to SMART format | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._deterministic_refine()` |
| URS-21.4 | Generate Negative Test Scenarios for high-risk requirements | `Agents/smart_requirements_engine.py:_NEGATIVE_TEST_TEMPLATES` |
| URS-21.5 | Support LLM and deterministic refinement modes | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._llm_refine()` |
| URS-21.6 | Produce structured SMART requirement output | `Agents/smart_requirements_engine.py:SMARTRequirement` |
| URS-21.7 | Return aggregate summary statistics | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._compute_stats()` |
| URS-21.8 | Raise typed errors for engine failures | `Agents/smart_requirements_engine.py:SMARTEngineError` |
| URS-21.9 | Classify requirement risk level by keyword | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._keyword_risk()` |
| URS-21.10 | Generate template acceptance criteria | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._build_template_ac()` |
| URS-21.11 | Apply vague-word substitution to requirement text | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._apply_vague_substitutions()` |
| URS-21.12 | Ensure 'The system shall' prefix on all SMART requirements | `Agents/smart_requirements_engine.py:SMARTRequirementsEngine._ensure_shall_prefix()` |
| URS-21.13 | Display SMART Requirements Engine UI on Page 12 | `frontend/app.py` (Page 12) |
| URS-21.14 | Provide section tabs with SMART guidance help text | `frontend/app.py` (Page 12, `SMART_HELP_TEXT`) |
| URS-21.15 | Export SMART requirements to Generate Reqs page | `frontend/app.py` (Page 12, `sre_export_to_p2`) |
| URS-53.1 | Classify AI systems against Annex 22, EU AI Act and GAMP AI Guide | `Agents/readiness_agent.py:ReadinessAgent.assess_system()` |
| URS-53.2 | Produce a deterministic, reproducible readiness assessment | `Agents/readiness_agent.py` (module, no LLM calls) |
| URS-53.3 | Maintain a weighted GxP AI control set with regulatory anchors | `Agents/readiness_agent.py:CONTROL_SET` |
| URS-53.4 | Accept a structured AI system inventory as input | `Agents/readiness_agent.py:AISystemIntake` |
| URS-53.5 | Determine Annex 22 scope and criticality | `Agents/readiness_agent.py:ReadinessAgent.classify_annex22()` |
| URS-53.6 | Classify under the EU AI Act and state the obligation date | `Agents/readiness_agent.py:ReadinessAgent.classify_ai_act()` |
| URS-53.7 | Assign a GAMP category and AI subtype | `Agents/readiness_agent.py:ReadinessAgent.classify_gamp()` |
| URS-53.8 | Produce a control gap list with severity and remediation | `Agents/readiness_agent.py:ControlGap` |
| URS-53.9 | Recommend CSA-aligned validation rigour per system | `Agents/readiness_agent.py:ReadinessAgent.determine_rigour()` |
| URS-53.10 | Derive the required control set from the classification | `Agents/readiness_agent.py:ReadinessAgent.required_controls()` |
| URS-53.11 | Produce a portfolio report with score, findings and roadmap | `Agents/readiness_agent.py:ReadinessAgent.assess_portfolio()` |
| URS-53.12 | Explain divergence between Annex 22 and EU AI Act outcomes | `Agents/readiness_agent.py:ReadinessAgent.divergence_note()` |
| URS-53.13 | Generate a signed AI Readiness Assessment PDF | `utils/pdf_generator.py:generate_readiness_report_pdf()` |
| URS-53.14 | Provide a command-line runner for the sprint | `scripts/run_readiness_sprint.py:main()` |
| URS-53.15 | Emit a blank inventory intake template | `scripts/run_readiness_sprint.py:write_template()` |
| URS-53.16 | Display the AI Readiness Sprint UI on Page 17 | `frontend/app.py` (Page 17) |

## Coding Standards (GAMP 5 / CSA / 21 CFR Part 11)

### 1. Type Safety
Use Python type hints for every function. This prevents data integrity errors before they happen.

```python
# Correct
def calculate_risk(score: int, category: str) -> RiskLevel:
    ...

# Incorrect
def calculate_risk(score, category):
    ...
```

### 2. Documentation (The Traceability Rule)
Every function must have a docstring that includes a `:requirement:` tag linking it back to User Requirements (URS).

```python
def assess_change_risk(change_request: ServiceNowChangeRequest) -> RiskAssessment:
    """
    Evaluate the risk level of a ServiceNow change request.

    :param change_request: The incoming change request to assess.
    :return: RiskAssessment with level and justification.
    :requirement: URS-4.2 - System shall assess risk for all change requests.
    """
    ...
```

### 3. Audit Readiness
All API endpoints must log `user_id`, `timestamp`, and `action` to an immutable audit trail. No operation should occur without a traceable record.

```python
audit_logger.info(
    "API_CALL",
    user_id=user_id,
    timestamp=datetime.utcnow().isoformat(),
    action="CHANGE_REQUEST_RECEIVED",
    details={"cr_id": change_request.cr_id}
)
```

### 4. Error Handling
Use graceful exception handling with specific error codes. Silent failures are prohibited in a validated system.

```python
class CSVEngineError(Exception):
    """Base exception for CSV Engine errors."""
    pass

class ValidationError(CSVEngineError):
    """Error code: CSV-001 - Input validation failed."""
    error_code = "CSV-001"

class AuditLogError(CSVEngineError):
    """Error code: CSV-002 - Audit logging failed."""
    error_code = "CSV-002"
```

### 5. Style
Follow PEP 8 strictly. Readable code is auditable code.

- 4 spaces for indentation
- Maximum line length: 79 characters
- Two blank lines between top-level definitions
- One blank line between method definitions
- Use snake_case for functions and variables
- Use PascalCase for classes
