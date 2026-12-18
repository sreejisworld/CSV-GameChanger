"""Build the three free AI-in-GxP gift PDFs (HTML -> PDF via headless Chrome).

Usage:  python giveaways/build_pdfs.py
Output: website/free/*.pdf   (sources stay in giveaways/html/)

Every gift ends with a "Make it your own" page: the content is an example,
not a rulebook, and each reader must adapt it to their own SOPs, risk
method and company size.
"""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HTML = ROOT / "html"
OUT = ROOT.parent / "website" / "free"
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"

CSS = """
@page { size: Letter; margin: 0; }
* { box-sizing: border-box; margin: 0; padding: 0; }
body { font-family: 'Inter', Arial, sans-serif; color: #161618;
  font-size: 10.6pt; line-height: 1.45; -webkit-print-color-adjust: exact;
  print-color-adjust: exact; }
.page { width: 8.5in; height: 11in; padding: .62in .7in .55in;
  position: relative; page-break-after: always; overflow: hidden; }
.page:last-child { page-break-after: auto; }
.top { display: flex; justify-content: space-between; align-items: baseline;
  border-bottom: 1.5px solid #161618; padding-bottom: 7px; margin-bottom: 20px; }
.top b { font-family: 'Space Grotesk', Arial; font-size: 12pt; letter-spacing: .02em; }
.top span { font-family: 'IBM Plex Mono', monospace; font-size: 7.5pt;
  letter-spacing: .14em; text-transform: uppercase; color: #6E6E68; }
.kick { font-family: 'IBM Plex Mono', monospace; font-size: 8pt;
  letter-spacing: .16em; text-transform: uppercase; color: #0E9F6E; margin-bottom: 6px; }
h1 { font-family: 'Space Grotesk', Arial; font-size: 25pt; line-height: 1.08;
  letter-spacing: -.02em; margin-bottom: 8px; }
h2 { font-family: 'Space Grotesk', Arial; font-size: 14pt; margin: 18px 0 8px;
  letter-spacing: -.01em; }
h3 { font-family: 'Space Grotesk', Arial; font-size: 11pt; margin: 12px 0 4px; }
.lede { font-size: 11.2pt; color: #3C3C40; max-width: 6.4in; margin-bottom: 14px; }
p { margin-bottom: 7px; }
.muted { color: #6E6E68; }
table { width: 100%; border-collapse: collapse; font-size: 9.4pt; }
th { text-align: left; font-family: 'IBM Plex Mono', monospace; font-size: 7.5pt;
  letter-spacing: .12em; text-transform: uppercase; color: #6E6E68;
  border-bottom: 1px solid #161618; padding: 5px 6px; }
td { border-bottom: 1px solid #E4E4DE; padding: 5px 6px; vertical-align: top; }
td.n { font-family: 'IBM Plex Mono', monospace; color: #94948C; width: 22px; }
.chip { display: inline-block; font-family: 'IBM Plex Mono', monospace;
  font-size: 7.5pt; font-weight: 600; letter-spacing: .08em; padding: 2px 7px;
  border-radius: 20px; color: #fff; }
.g { background: #16A34A; } .a { background: #D97706; } .r { background: #DC2626; }
.rules { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin: 6px 0 14px; }
.rule { border: 1px solid #E4E4DE; border-top: 4px solid; border-radius: 6px;
  padding: 10px 11px; font-size: 9.4pt; }
.rule b { display: block; font-family: 'Space Grotesk', Arial; font-size: 11pt; margin-bottom: 3px; }
.rule.g { border-top-color: #16A34A; background: #F3FBF5; color: #161618; }
.rule.a { border-top-color: #D97706; background: #FFF8EE; color: #161618; }
.rule.r { border-top-color: #DC2626; background: #FEF3F2; color: #161618; }
.note { border: 1.5px solid #0E9F6E; background: #F1FAF6; border-radius: 8px;
  padding: 12px 15px; margin: 4px 0 14px; font-size: 10pt; }
.note b { font-family: 'Space Grotesk', Arial; }
.ink { background: #161618; color: #EDEDE9; border-radius: 8px; padding: 12px 15px;
  margin: 8px 0 14px; font-size: 9.8pt; }
.ink b { color: #fff; }
ol.steps { list-style: none; counter-reset: s; }
ol.steps li { counter-increment: s; position: relative; padding: 0 0 9px 34px; }
ol.steps li::before { content: counter(s); position: absolute; left: 0; top: 0;
  width: 22px; height: 22px; border-radius: 50%; background: #161618; color: #fff;
  font: 600 9pt 'Space Grotesk', Arial; display: flex; align-items: center;
  justify-content: center; }
ol.steps li b { font-family: 'Space Grotesk', Arial; font-size: 10.6pt; }
ol.steps li span { display: block; color: #3C3C40; font-size: 9.7pt; }
ul.chk { list-style: none; }
ul.chk li { position: relative; padding: 0 0 5px 22px; font-size: 9.7pt; }
ul.chk li::before { content: ""; position: absolute; left: 0; top: 2px; width: 11px;
  height: 11px; border: 1.4px solid #0E9F6E; border-radius: 2px; }
.cols { display: grid; grid-template-columns: 1fr 1fr; gap: 6px 22px; }
.tpl { font-family: 'IBM Plex Mono', monospace; font-size: 7.6pt; line-height: 1.4;
  background: #FBFBF9; border: 1px solid #E4E4DE; border-radius: 6px;
  padding: 10px 12px; white-space: pre-wrap; }
.tpl em { font-style: normal; color: #0A7D57; font-weight: 600; }
.blank td { height: 27px; }
.follow { margin-top: .5in; border: 1.5px solid #161618; border-radius: 12px;
  padding: 30px 34px; }
.follow h1 { font-size: 24pt; }
.follow .lede { margin: 6px 0 18px; }
.btn { display: inline-block; background: #0A66C2; color: #fff; text-decoration: none;
  font: 600 12pt 'Space Grotesk', Arial; padding: 12px 22px; border-radius: 30px; }
.url { font-family: 'IBM Plex Mono', monospace; font-size: 9pt; color: #0A66C2;
  margin-top: 10px; display: block; text-decoration: none; }
.sig { margin-top: 26px; padding-top: 16px; border-top: 1px solid #E4E4DE; }
.sig b { font-family: 'Space Grotesk', Arial; font-size: 14pt; display: block; }
.sig span { color: #6E6E68; font-size: 10pt; }
.foot a { color: #0A66C2; text-decoration: none; }
.foot span { white-space: nowrap; }
.foot { position: absolute; left: .7in; right: .7in; bottom: .32in;
  display: flex; justify-content: space-between; font-size: 7.6pt; color: #94948C;
  border-top: 1px solid #E4E4DE; padding-top: 6px; }
"""

HEAD = """<!DOCTYPE html><html><head><meta charset="utf-8"><title>{title}</title>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=IBM+Plex+Mono:wght@400;600&display=swap" rel="stylesheet">
<style>{css}</style></head><body>"""


LINKEDIN = ("https://www.linkedin.com/in/"
            "sreejith-kanhirangadan-csv-advisor/")

FOLLOW = f"""<div class="kick">Want more like this?</div>
<div class="follow">
<h1>Follow me on LinkedIn</h1>
<p class="lede">To get more tools like this one, plus updated material and
what I am learning about AI in GxP, CSV and CSA as it happens, follow me on
LinkedIn. A new one-page tool comes out with each weekly video.</p>
<a class="btn" href="{LINKEDIN}">Follow on LinkedIn &rarr;</a>
<a class="url" href="{LINKEDIN}">linkedin.com/in/sreejith-kanhirangadan-csv-advisor</a>
<div class="sig"><b>Sreejith Kanhirangadan</b>
<span>CSV / CSA advisor &middot; evolifeval.com &middot;
More free tools: evolifeval.com/free</span></div>
</div>"""


def page(n, total, gift, body):
    """Wrap one Letter page with the shared header and footer."""
    return f"""<section class="page">
<div class="top"><b>EVOLV</b><span>{gift} &middot; free tool</span></div>
{body}
<div class="foot"><span><a href="{LINKEDIN}">Follow on LinkedIn</a> &middot; evolifeval.com/free &middot; Example, not regulatory advice</span>
<span>Powered by EVOLV | A WingstarTech Inc. Product &middot; {n}/{total}</span></div>
</section>"""


EXAMPLE_NOTE = """<div class="note"><b>This is my example, not your rulebook.</b>
In GxP there is no one size that fits all. {what} comes from the teams I have
worked with. Your SOPs, your risk approach, your company size and your
approved tools decide what yours looks like. Use this structure, then build
your own with the steps below.</div>"""

# ---------------------------------------------------------------- gift 1
SORT_TASKS = [
    ("g", "Drafting routine emails and meeting invites", "No GxP content"),
    ("g", "Summarising internal meeting notes", "No GxP data or decisions"),
    ("g", "Writing training quiz questions on public regulations",
     "Trainer checks answers"),
    ("g", "Explaining a public regulation or guidance in plain language",
     "Check against the source text"),
    ("g", "Rewording slides for an internal, non-GxP presentation", ""),
    ("g", "Brainstorming an agenda for a team workshop", ""),
    ("a", "First draft of a test script from approved requirements",
     "Author revises, peer reviews"),
    ("a", "First draft of an SOP or work instruction",
     "Normal document review and approval"),
    ("a", "Drafting deviation description text",
     "Facts come from the investigation, not the AI"),
    ("a", "Wording a CAPA plan", "Owner decides the actions"),
    ("a", "Summarising a change request for the impact assessment",
     "Assessor checks every affected item"),
    ("a", "Drafting requirement statements (URS)", "SME and QA review"),
    ("a", "First pass of a risk assessment",
     "A person sets the final risk scores"),
    ("a", "Translating a controlled document",
     "Verified by a fluent reviewer"),
    ("a", "Checking a test script against your SOP format",
     "The reviewer still does the review"),
    ("r", "Approving or signing any GxP record", "Always a person"),
    ("r", "Deciding batch disposition or release", "Quality unit only"),
    ("r", "AI making the final GxP impact or risk decision", ""),
    ("r", "Closing a deviation or CAPA on an AI conclusion", ""),
    ("r", "Pasting company or patient data into a tool IT has not approved",
     "Applies to every colour"),
]


def gift_sort():
    """AI Use Sort: worksheet, 20 sorted tasks, make-it-your-own, blank."""
    lab = {"g": "GREEN", "a": "AMBER", "r": "RED"}
    rows = "".join(
        f"<tr><td class='n'>{i:02d}</td><td>{t}</td>"
        f"<td><span class='chip {c}'>{lab[c]}</span></td>"
        f"<td class='muted'>{cond}</td></tr>"
        for i, (c, t, cond) in enumerate(SORT_TASKS, 1))
    p1 = f"""<div class="kick">15-minute team exercise</div>
<h1>AI Use Sort</h1>
<p class="lede">List every task your team does in a week. Sort each one into
three colours. Your team gets rules they will actually follow, and you get a
one-page answer when your VP or an inspector asks how you control AI.</p>
<div class="rules">
<div class="rule g"><b>Green: use freely</b>No GxP decision and no GxP record.
Use AI in an IT-approved tool.</div>
<div class="rule a"><b>Amber: draft only</b>AI may draft. The author revises,
someone reviews, and you record that AI helped.</div>
<div class="rule r"><b>Red: not allowed</b>AI makes a GxP decision, or company
documents go into a tool IT has not approved.</div></div>
<h2>How to run it at your next team meeting</h2>
<ol class="steps">
<li><b>5 minutes: list.</b><span>Everyone writes the tasks they did last week, one per sticky note or row.</span></li>
<li><b>7 minutes: sort.</b><span>Place each task green, amber or red. Disagreement is useful: it shows where the rule is unclear.</span></li>
<li><b>3 minutes: agree.</b><span>Read the amber list aloud and agree who reviews and how "AI helped" is recorded.</span></li>
</ol>
<p class="muted">Page 2 is my sorted example of 20 common quality and validation tasks.</p>"""
    p2 = f"""<div class="kick">Example</div>
<h1 style="font-size:20pt">20 quality and validation tasks, sorted</h1>
<table><tr><th></th><th>Task</th><th>Colour</th><th>Condition</th></tr>{rows}</table>"""
    p3 = f"""<div class="kick">Make it your own</div>
<h1 style="font-size:20pt">Build your team's sort</h1>
{EXAMPLE_NOTE.format(what="My sort")}
<ol class="steps">
<li><b>Review your procedures first.</b><span>Pull your SOPs on document control, computerized systems and data integrity, plus any IT acceptable-use or AI policy. Note what they already say about tools, review and records. Your sort must not contradict them.</span></li>
<li><b>List your real tasks.</b><span>Use what your team actually did last week, not my list. Aim for 20 to 40 tasks across every role in the team.</span></li>
<li><b>Apply your own risk categorization.</b><span>Use the method you already have: ICH Q9 impact, GAMP 5 categories or your CSA risk levels. Any task that touches a record with product quality, patient safety or data integrity impact cannot be green.</span></li>
<li><b>Write your do's and don'ts.</b><span>For each colour, one line on what is allowed and one on what is not, in the words your SOPs use.</span></li>
<li><b>Decide how "AI helped" is recorded.</b><span>A field in the document, a line in the change history or a short log. Pick what fits your document system so it actually gets done.</span></li>
<li><b>Size it to your company.</b><span>A small team can run it as a QA-approved team agreement. A larger company routes it through AI governance and IT approval, and updates the SOP.</span></li>
<li><b>Approve, train and review.</b><span>QA approves it, the team is trained and the training is recorded. Review it every quarter and whenever a new AI tool arrives.</span></li>
</ol>"""
    blank = "".join(
        "<tr><td class='n'></td><td></td><td></td><td></td></tr>"
        for _ in range(17))
    p4 = f"""<div class="kick">Your worksheet</div>
<h1 style="font-size:20pt">Our team's AI Use Sort</h1>
<p class="muted">Team: ____________________ &nbsp; Approved by (QA): ____________________ &nbsp; Date: __________</p>
<table class="blank"><tr><th></th><th style="width:44%">Task</th>
<th style="width:14%">G / A / R</th><th>Condition / who reviews</th></tr>{blank}</table>"""
    pages = [p1, p2, p3, p4]
    return "AI Use Sort", pages


# ---------------------------------------------------------------- gift 2
TEMPLATE = """<em>ROLE</em>
You are a test script drafting assistant for a GxP-regulated team. You draft;
you never approve. A human author revises every draft and a peer reviews it.

<em>INPUTS YOU ACCEPT</em>
- Approved requirement(s): [paste UR / FR IDs and text]
- Risk level of each requirement: [High / Medium / Low, from your risk assessment]
- System and environment: [system name, version, test environment]

<em>RULES FROM OUR SOP</em>  (replace with your own)
- Script structure: [header fields, pre-requisites, steps, expected results, sign-off]
- Every execution step has one action and one observable expected result.
- Every step traces to a requirement ID.
- Use only these terms: [your glossary, e.g. "verify", never "check that"]

<em>DO</em>
- [the 5 to 10 comments your QA reviewers write most often, turned into rules]
- Separate setup steps from execution steps.
- Write expected results a tester can see on screen or in a report.

<em>DON'T</em>
- Invent requirements, screens, fields or acceptance criteria.
- Combine several verifications in one step.
- Cite a regulation or SOP section unless I provided it.

<em>TEST DEPTH BY RISK</em>  (GAMP 5 / CSA thinking: effort follows risk)
- High: scripted, positive + negative + boundary cases.
- Medium: scripted positive cases, or a structured exploratory charter.
- Low: unscripted / exploratory charter, record the outcome.

<em>OUTPUT</em>
A table: Step # | Type (Setup / Execution) | Instruction | Expected result |
Requirement ref. Then a list of anything you were unsure about, for the author.

<em>WHEN UNSURE</em>
Say what is missing and ask. Never fill a gap with an assumption."""


def gift_script():
    """Test Script Assistant: instruction template + make-it-your-own."""
    p1 = f"""<div class="kick">Instruction template</div>
<h1>Test Script Assistant</h1>
<p class="lede">One set of instructions that holds your SOP rules, your
reviewers' expectations and risk-based test depth. Paste it into an
IT-approved AI tool (a custom GPT, a Claude project or your company's
assistant). Testers get a strong first draft; they still own the script.</p>
<div class="ink"><b>The rule that keeps it compliant:</b> the AI draft is never
final. The author revises it, a peer reviews it, and the script records that
AI produced the first draft.</div>
<h2 style="margin-top:10px">The template</h2>
<p class="muted">Text in [brackets] is yours to fill. Everything else is a starting point.</p>
<div class="tpl">{TEMPLATE}</div>"""
    p2 = f"""<div class="kick">Make it your own</div>
<h1 style="font-size:20pt">Build your own assistant</h1>
{EXAMPLE_NOTE.format(what="This template")}
<ol class="steps">
<li><b>Review your test script SOP and template.</b><span>Copy its required structure, header fields, terms and sign-off rules into "Rules from our SOP". Where your SOP and my template differ, your SOP wins.</span></li>
<li><b>Identify the do's and don'ts.</b><span>Collect the last 10 to 20 QA review comments on test scripts. The comments that repeat become your Do and Don't lines. This is where most of the time saving comes from.</span></li>
<li><b>Look at your risk categorization.</b><span>Map your own risk levels to test depth. Your validation plan or CSA procedure may already define what High, Medium and Low require. Use that, not my three lines.</span></li>
<li><b>Fill the placeholders and test it.</b><span>Run it on 3 requirements whose scripts already passed QA. Compare the drafts with the approved scripts and tighten the rules where they differ.</span></li>
<li><b>Get the tool and the instructions approved.</b><span>Use only an IT-approved tool. Depending on your company, the instruction file itself may need to be a controlled document with an owner and a version.</span></li>
<li><b>Decide the record.</b><span>Agree where the script notes that AI drafted the first version, and keep the peer review evidence as you do today.</span></li>
<li><b>Size it to your company.</b><span>A small team can share one assistant owned by the test lead. A large company may need AI governance sign-off and an assessment of the tool for its intended use.</span></li>
<li><b>Maintain it.</b><span>Update the instructions whenever the SOP or template changes, and re-test on a passed script.</span></li>
</ol>"""
    return "Test Script Assistant", [p1, p2]


# ---------------------------------------------------------------- gift 3
def gift_review():
    """AI Draft Review Checklist: checklist + make-it-your-own."""
    p1 = f"""<div class="kick">One-page checklist</div>
<h1>AI Draft Review Checklist</h1>
<p class="lede">Run it on any AI-drafted GxP document before it goes for
approval: specifications, SOPs, master records, test scripts, protocols.</p>
<div class="ink"><b>Why it matters:</b> on April 2, 2026, FDA issued a warning
letter to a firm that used AI agents to write specifications, SOPs and master
production records that quality did not properly review. FDA cited
21 CFR 211.22(c): the quality unit is responsible for approving procedures and
specifications. If AI helps create a document, it must be reviewed for
accuracy and CGMP compliance.</div>
<div class="rules">
<div class="rule g"><b>Rule 1</b>The AI draft is never used as-is. The author revises it.</div>
<div class="rule a"><b>Rule 2</b>A peer reviews it, so nobody treats AI output as final.</div>
<div class="rule r"><b>Rule 3</b>Keep a short record of where AI helped.</div></div>
<div class="cols">
<div><h3>1. Tool and inputs</h3><ul class="chk">
<li>The AI tool is approved by IT for this kind of content.</li>
<li>Only permitted data went into it (no patient data, no confidential data outside approved tools).</li>
<li>The source documents the AI used are named and current.</li></ul>
<h3>2. Accuracy</h3><ul class="chk">
<li>Every number, limit, unit and range checked against the source.</li>
<li>No invented requirements, steps, fields or references.</li>
<li>Every regulation or SOP citation exists and says what the draft claims.</li>
<li>Nothing important from the source was left out.</li></ul></div>
<div><h3>3. Compliance</h3><ul class="chk">
<li>Follows your document template and terminology.</li>
<li>Consistent with approved specifications and current procedures.</li>
<li>Responsibilities and approvals match your SOPs.</li></ul>
<h3>4. Ownership and record</h3><ul class="chk">
<li>The author revised it and can explain every line.</li>
<li>A peer other than the author reviewed it.</li>
<li>Quality unit approval obtained where required.</li>
<li>AI use is recorded in the document or its history.</li>
<li>Review evidence is retained with the record.</li></ul></div></div>
<p class="muted" style="margin-top:8px">Letter: fda.gov, warning letters, dated April 2, 2026 (cites 21 CFR 211.22(c)).</p>"""
    p2 = f"""<div class="kick">Make it your own</div>
<h1 style="font-size:20pt">Build your own review checklist</h1>
{EXAMPLE_NOTE.format(what="This checklist")}
<ol class="steps">
<li><b>Review your SOPs.</b><span>Start with document control, review and approval, and data integrity. Note who must review which document type today. AI does not change those responsibilities; your checklist adds to them.</span></li>
<li><b>Set the scope with your risk categorization.</b><span>Decide which document types it applies to, using your own risk method. High-impact documents (specifications, master records, release-related procedures) may need every item; low-impact ones fewer.</span></li>
<li><b>Identify your do's and don'ts.</b><span>Add the errors your reviewers actually find in AI drafts, such as invented references or changed units. Remove items that never apply to your documents.</span></li>
<li><b>Decide where it lives.</b><span>A form attached to the review, a section in the document, or fields in your eDMS workflow. The best place is the one your reviewers already open.</span></li>
<li><b>Size it to your company.</b><span>A small company may keep one page for all documents. A larger one may need a version per document type and an SOP update through change control.</span></li>
<li><b>Pilot, approve and train.</b><span>Try it on 5 recent AI-assisted documents, adjust, get QA approval, train reviewers and record the training.</span></li>
<li><b>Review it regularly.</b><span>Revisit it after inspections, audit findings or a new AI tool, and when regulators publish new guidance.</span></li>
</ol>"""
    return "AI Draft Review Checklist", [p1, p2]


# ---------------------------------------------------------------- gift 4
RISK_EXAMPLE = [
    ("Electronic signature on CAPA closure", "Yes", "H",
     "Positive + negative + edge", "Approves a GxP record (21 CFR Part 11)"),
    ("Audit trail captures every change to a deviation", "Yes", "H",
     "Positive + negative + edge", "Data integrity of the investigation"),
    ("Only QA role can approve controlled documents", "Yes", "H",
     "Positive + negative + edge", "Wrong approver = invalid procedure"),
    ("Effective date controls when an SOP is visible", "Yes", "H",
     "Positive + negative + edge", "Users could work to the wrong version"),
    ("Deviation risk score calculation", "Yes", "H",
     "Positive + negative + edge", "Drives investigation priority"),
    ("Training record links to the SOP version", "Indirect", "M",
     "One positive test", "Training review catches a wrong link"),
    ("Open deviations dashboard by site", "Indirect", "M",
     "One positive test", "Reporting only; source records are tested"),
    ("CAPA due-date reminder email", "No", "L",
     "Unscripted check", "Convenience; overdue CAPAs show in the list"),
    ("Export a report to PDF", "No", "L",
     "Unscripted check", "Copy of data already verified at source"),
    ("User changes display language", "No", "L",
     "Vendor evidence", "Out-of-the-box, no GxP impact"),
]


def gift_risk():
    """Risk Sorting Sheet: method, worked example, worksheet, own it."""
    lab = {"H": "r", "M": "a", "L": "g"}
    name = {"H": "HIGH", "M": "MEDIUM", "L": "LOW"}
    rows = "".join(
        f"<tr><td class='n'>{i:02d}</td><td>{r}</td><td>{q}</td>"
        f"<td><span class='chip {lab[k]}'>{name[k]}</span></td>"
        f"<td>{t}</td><td class='muted'>{why}</td></tr>"
        for i, (r, q, k, t, why) in enumerate(RISK_EXAMPLE, 1))
    p1 = """<div class="kick">15-minute exercise</div>
<h1>Risk Sorting Sheet</h1>
<p class="lede">Sort your requirements by impact before you write a single
test. One question per requirement, one line of rationale, and you can
explain to any auditor why you tested what you tested.</p>
<div class="ink"><b>The one question:</b> if this requirement failed, could
it affect product quality, patient safety or data integrity?</div>
<div class="rules">
<div class="rule r"><b>High: yes, directly</b>Scripted test: positive,
negative and edge cases.</div>
<div class="rule a"><b>Medium: indirectly</b>Another control would catch it.
One positive scripted test.</div>
<div class="rule g"><b>Low: no</b>Unscripted check or the vendor's
evidence. Record the outcome.</div></div>
<h2>The 3 steps</h2>
<ol class="steps">
<li><b>Sort by impact first.</b><span>Ask the one question for every
requirement. Answer yes, indirect or no. Do not think about tests yet.</span></li>
<li><b>Match the test to the risk.</b><span>This is where most teams go
wrong: they sort by risk, then script everything anyway. Only High gets the
full set.</span></li>
<li><b>Write down why.</b><span>One line per requirement: the risk, the test
type and the reason. That line is what an auditor asks for.</span></li>
</ol>
<div class="note"><b>From a real project.</b> In phase one, 100 requirements
became 400 scripts: two positive and two negative for every requirement,
whatever the risk. In phase two, only high risk got the full set; medium and
low got a positive test. Round two found over 50% more issues than round
one.</div>"""
    p2 = f"""<div class="kick">Example</div>
<h1 style="font-size:20pt">A quality management system, 10 requirements sorted</h1>
<p class="muted">Illustrative requirements, not from any real system.</p>
<table><tr><th></th><th>Requirement</th><th>Affects quality, safety or data
integrity?</th><th>Risk</th><th>Test</th><th>Why (one line)</th></tr>{rows}</table>
<p class="muted" style="margin-top:10px">On a full set of 100, expect roughly
a quarter to land High. Your number will differ; the point is that most
requirements do not need the full scripted set.</p>"""
    blank = "".join(
        "<tr><td class='n'>" + f"{i:02d}" + "</td><td></td><td></td><td></td>"
        "<td></td><td></td></tr>" for i in range(1, 11))
    p3 = f"""<div class="kick">Your worksheet</div>
<h1 style="font-size:20pt">This week: your first 10 requirements</h1>
<p class="muted">Module: ____________________ &nbsp; Sorted by: ____________ &nbsp; Reviewed by (QA): ____________ &nbsp; Date: ________</p>
<table class="blank" style="margin-top:8px"><tr><th></th>
<th style="width:30%">Requirement</th><th style="width:13%">Impact? Y / I / N</th>
<th style="width:10%">Risk H/M/L</th><th style="width:15%">Test</th>
<th>Why (one line)</th></tr>{blank}</table>
<p class="muted" style="margin-top:10px">Tip: if two people sort the same
requirement differently, that is the requirement to discuss with QA first.</p>"""
    p4 = f"""<div class="kick">Make it your own</div>
<h1 style="font-size:20pt">Build your team's risk sort</h1>
{EXAMPLE_NOTE.format(what="My sort")}
<ol class="steps">
<li><b>Start from the method you already have.</b><span>Your validation plan
or CSA procedure may already define risk levels (ICH Q9 thinking, GAMP 5
categories, your own matrix). Use those names and levels, not mine.</span></li>
<li><b>Define test depth per level, in writing.</b><span>Put the High / Medium
/ Low test rules in the validation plan so the sort is not argued again on
every requirement.</span></li>
<li><b>Agree it with QA up front.</b><span>Sort a sample together before
scripting starts. Agreement before testing is cheaper than a debate after
it.</span></li>
<li><b>Use the vendor's evidence where it is valid.</b><span>For
out-of-the-box, low-risk functions, assess the vendor's testing instead of
repeating it, as your supplier assessment allows.</span></li>
<li><b>Keep the "why" where auditors look.</b><span>One column in the
traceability matrix or the risk assessment is enough. It must exist before
execution, not be written afterwards.</span></li>
<li><b>Size it to your company.</b><span>A small team can sort in one
meeting. A large program may need a facilitated risk workshop per
module.</span></li>
<li><b>Re-sort on change.</b><span>When a requirement changes, ask the
question again. A Low can become a High.</span></li>
</ol>"""
    return "Risk Sorting Sheet", [p1, p2, p3, p4]


# ---------------------------------------------------------------- gift 5
EVIDENCE_TPL = TEMPLATE.replace("""<em>OUTPUT</em>""", """<em>EVIDENCE RULES</em>  (agree these with QA before execution)
- Ask for evidence only where an expected result must be proven.
  No screenshots of navigation steps.
- Evidence = a full-screen capture showing date, time and time zone.
- Name files [script ID]_[step #]_[date].
- On a failed step: capture the failure and record a defect reference.

<em>OUTPUT</em>""")


def gift_evidence():
    """Test Script Assistant with evidence rules: template, rules, own it."""
    p1 = f"""<div class="kick">Instruction template, evidence edition</div>
<h1 style="font-size:22pt">Test Script Assistant + Evidence Rules</h1>
<p class="lede" style="margin-bottom:8px">Paste it into an IT-approved AI
tool. It drafts scripts that already say what evidence to capture, so QA
does not send them back for a missing timestamp.</p>
<div class="ink" style="margin:4px 0 8px"><b>The rule that keeps it
compliant:</b> the AI draft is never final. The author revises it, a peer
reviews it, and the script records that AI produced the first draft.</div>
<div class="tpl" style="font-size:7.1pt">{EVIDENCE_TPL}</div>"""
    p2 = """<div class="kick">One-page evidence rules</div>
<h1 style="font-size:20pt">Set this up before step one</h1>
<div class="note"><b>Why it matters.</b> A tester in one country and a QA
reviewer in another. The screenshots show no clock, or a clock in a time zone
nobody wrote down. QA raises a discrepancy and the test gets re-run. Good
evidence is decided before execution, not argued about after it.</div>
<h2>Before execution</h2>
<ul class="chk">
<li>The screenshot tool captures the full screen, every time.</li>
<li>Every capture shows date, time and time zone. Agree with IT how: a clock
setting, a screen overlay or the application's own timestamp.</li>
<li>Write the time zone on the script header, for example 9:30 AM IST.</li>
<li>Agree with QA which steps need evidence and which do not.</li></ul>
<h2>During execution</h2>
<ul class="chk">
<li>Capture evidence where the expected result must be proven, mostly in high
risk steps.</li>
<li>Skip screenshots of navigation and routine clicks.</li>
<li>Found a defect? Capture more, not less: the failure and the steps that
led to it.</li>
<li>Name and store files the same way every time.</li></ul>
<h2>If a timestamp is still missing</h2>
<ul class="chk">
<li>Do not re-run by default. In many systems the audit trail and the file's
properties can show when the step happened.</li>
<li>Record the justification the way your QA agreed up front.</li></ul>"""
    p3 = f"""<div class="kick">Make it your own</div>
<h1 style="font-size:20pt">Build your own evidence rules</h1>
{EXAMPLE_NOTE.format(what="This template")}
<ol class="steps">
<li><b>Read your test execution SOP.</b><span>Copy its evidence, naming and
good documentation rules into the template. Where your SOP and mine differ,
your SOP wins.</span></li>
<li><b>Tie evidence to your risk levels.</b><span>Decide which risk levels
need captured evidence and which need only a pass or fail record. Effort
should follow risk.</span></li>
<li><b>Agree the timestamp method with IT and QA.</b><span>Pick one way
every tester shows date, time and time zone, and test it on the real test
environment before execution.</span></li>
<li><b>Agree the fallback.</b><span>Write down what counts as acceptable
proof when a capture is incomplete, such as audit trail entries, so nobody
improvises during a review.</span></li>
<li><b>Pilot it.</b><span>Run it on one script with a tester and a reviewer
in different locations. Fix anything they read differently.</span></li>
<li><b>Approve and train.</b><span>Use an IT-approved tool, get QA approval
for the rules and train testers before the next execution cycle.</span></li>
</ol>"""
    return "Test Script Assistant + Evidence Rules", [p1, p2, p3]


GIFTS = {
    "AI-Use-Sort.pdf": gift_sort,
    "Test-Script-Assistant-Template.pdf": gift_script,
    "AI-Draft-Review-Checklist.pdf": gift_review,
    "Risk-Sorting-Sheet.pdf": gift_risk,
    "Test-Script-Evidence-Rules.pdf": gift_evidence,
}


def main():
    """Render gifts to HTML, then print to PDF.

    python build_pdfs.py                -> all gifts into website/free
    python build_pdfs.py --draft A.pdf  -> named gifts into giveaways/drafts
    """
    import sys
    args = sys.argv[1:]
    out_dir = OUT
    if "--draft" in args:
        out_dir = ROOT / "drafts"
        out_dir.mkdir(exist_ok=True)
    names = [a for a in args if a.endswith(".pdf")] or list(GIFTS)
    HTML.mkdir(exist_ok=True)
    for name in names:
        fn = GIFTS[name]
        title, pages = fn()
        pages = pages + [FOLLOW]
        body = "".join(page(i, len(pages), title, p)
                       for i, p in enumerate(pages, 1))
        src = HTML / name.replace(".pdf", ".html")
        src.write_text(HEAD.format(title=title, css=CSS) + body
                       + "</body></html>", encoding="utf-8")
        out = out_dir / name
        subprocess.run([CHROME, "--headless=new", "--disable-gpu",
                        "--no-pdf-header-footer",
                        "--virtual-time-budget=8000",
                        f"--print-to-pdf={out}", src.as_uri()],
                       check=True, capture_output=True)
        print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
