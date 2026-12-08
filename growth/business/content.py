"""LinkedIn content planner for Evolv Business 2027.

This module decides *what* ten posts should cover today: which
pillar, which buyer, which call to action, and which hooks to
avoid because they ran recently. The copy itself is written by the
evolv-content-os skill, which owns Sree's voice rules.

Every post is logged, so the plan never repeats a pillar-and-buyer
pair inside the rotation window.
"""

from __future__ import annotations

import hashlib
import re
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.store import (  # noqa: E402
    BRIEF_DIR,
    days_since,
    today,
)

# Do not reuse a pillar/buyer pair inside this many days.
ROTATION_DAYS = 21

PILLARS: List[Dict[str, str]] = [
    {
        "id": "csa_shift",
        "name": "The CSA shift",
        "angle": "What actually changes when you stop scripting "
                 "every test and start assuring by risk.",
    },
    {
        "id": "ai_in_gxp",
        "name": "Validating AI in GxP",
        "angle": "How you qualify a system that gives a different "
                 "answer twice, and what regulators expect.",
    },
    {
        "id": "data_integrity",
        "name": "Data integrity and Part 11",
        "angle": "Audit trails, attribution and the findings that "
                 "keep showing up in warning letters.",
    },
    {
        "id": "inspection_ready",
        "name": "Inspection readiness",
        "angle": "What an investigator asks for, and the gap "
                 "between your SOP and what your team does.",
    },
    {
        "id": "right_sizing",
        "name": "Right-sizing validation",
        "angle": "Where the effort and the money actually go, and "
                 "the documentation nobody reads.",
    },
    {
        "id": "supplier_assurance",
        "name": "Supplier and cloud assurance",
        "angle": "Shared responsibility with SaaS vendors, and now "
                 "with model vendors who change the model underneath.",
    },
    {
        "id": "first_gxp_system",
        "name": "The first GxP system",
        "angle": "What an emerging biotech gets wrong standing up "
                 "its first validated system, and the 6-month path.",
    },
    {
        "id": "team_capability",
        "name": "Building the team",
        "angle": "Why CSA fails without retraining, and what a QA "
                 "team needs to learn before the tools arrive.",
    },
    {
        "id": "reg_watch",
        "name": "Regulatory watch",
        "angle": "Annex 22, the EU AI Act, FDA AI guidance, and "
                 "what is still draft versus binding.",
    },
    {
        "id": "build_in_public",
        "name": "Building EVOLV in public",
        "angle": "A proof point from the platform: a control, a "
                 "test result, a refusal the system made.",
    },
]

BUYERS: List[Dict[str, str]] = [
    {
        "id": "emerging_first_gxp",
        "name": "Emerging biotech standing up its first GxP system",
        "who": "VP Biostatistics, COO, CEO, first QA hire",
        "pain": "No validation lead, a vendor quoting a huge "
                "document set, and a trial date that will not move.",
    },
    {
        "id": "midsize_qa_leader",
        "name": "Mid-size biotech QA leader",
        "who": "VP QA, Head of CSV, Director of Quality Systems",
        "pain": "Told to do more with the same team while a Veeva "
                "or LIMS programme lands on top of them.",
    },
    {
        "id": "it_quality_director",
        "name": "IT Quality / Digital Quality director",
        "who": "Director IT Quality, Head of Digital Quality, CIO",
        "pain": "Business wants AI in production yesterday and "
                "nobody can say what good evidence looks like.",
    },
    {
        "id": "csv_head_large",
        "name": "CSV head in large pharma",
        "who": "Head of CSV, Senior Director Validation",
        "pain": "A CSA mandate from above, an auditor below, and "
                "an organisation that still scripts everything.",
    },
    {
        "id": "qa_practitioner",
        "name": "QA and validation practitioner",
        "who": "Validation engineer, CSV analyst, QA specialist",
        "pain": "Wants to stay employable as AI changes the work.",
    },
]

CTAS: List[Dict[str, str]] = [
    {"id": "comment_prompt", "text": "Ask one sharp question and "
     "invite the specific disagreement.", "weight": 3},
    {"id": "none", "text": "No ask. Pure value, build authority.",
     "weight": 2},
    {"id": "webinar", "text": "Point to the monthly AI-in-GxP "
     "webinar.", "weight": 2},
    {"id": "dm_prompt", "text": "Invite a DM for the one-page "
     "version of the asset described.", "weight": 1},
    {"id": "udemy", "text": "Point to the Udemy course for people "
     "who want the full walkthrough.", "weight": 1},
    {"id": "book_call", "text": "One clear ask: a 20 minute call.",
     "weight": 1},
]

FORMATS = [
    "short story from the field, 120-160 words",
    "contrarian take, 90-130 words",
    "numbered teardown, 5 points",
    "before and after, two short columns",
    "one question plus your own answer",
    "plain-language explainer of a regulation",
    "mini case study, problem to result",
    "carousel outline, 6 slides",
    "60 second video script",
    "checklist people will save",
]

# Words that make a post read like a machine wrote it.
BANNED_WORDS = [
    "delve", "unlock", "unleash", "leverage", "elevate", "harness",
    "game-changer", "empower", "seamless", "robust", "foster",
    "resonate", "navigate", "tapestry", "testament", "realm",
    "dive in",
]

VOICE_RULES = [
    "No em dashes anywhere. Plain hyphens only.",
    "No emojis.",
    "No 'it is not X, it is Y' constructions.",
    "No 'here is what nobody tells you' openers.",
    "No fake urgency and no invented statistics.",
    "Sound like a sharp practitioner talking to one person.",
    "Never name a current or former client's confidential work. "
    "Public standards and your own judgment only.",
    "Claims about EVOLV must match what the platform actually "
    "does. No rounded-up numbers.",
]


def _seed(day: str, index: int) -> int:
    """Stable pseudo-random index so a given day is reproducible."""
    digest = hashlib.sha256(f"{day}:{index}".encode()).hexdigest()
    return int(digest[:8], 16)


def _weighted_cta(day: str, index: int) -> Dict[str, str]:
    pool: List[Dict[str, str]] = []
    for cta in CTAS:
        pool.extend([cta] * int(cta["weight"]))
    return pool[_seed(day, index) % len(pool)]


def recent_pairs(store, window: int = ROTATION_DAYS) -> set:
    """Pillar/buyer pairs used inside the rotation window."""
    used = set()
    for post in store.log("content"):
        age = days_since(post.get("date"))
        if age is not None and age <= window:
            used.add((post.get("pillar"), post.get("buyer")))
    return used


def recent_hooks(store, window: int = 45, limit: int = 40) -> List[str]:
    """Hooks already published, so the agent does not reuse them."""
    hooks = []
    for post in reversed(store.log("content")):
        age = days_since(post.get("date"))
        if age is not None and age <= window and post.get("hook"):
            hooks.append(post["hook"])
        if len(hooks) >= limit:
            break
    return hooks


def plan_posts(
    store,
    count: int = 10,
    hot_accounts: Optional[List[Dict[str, Any]]] = None,
    reuse: bool = True,
) -> Dict[str, Any]:
    """Build today's content plan: ten briefed slots, no repeats.

    Slots are tilted toward the buyers behind the accounts that are
    hot today, so the posts and the outreach pull the same way.

    The first call of the day builds the plan and stores it; every
    later call returns that same stored plan. The morning run writes
    the ten drafts against this plan, so if the dashboard rebuilt it
    an hour later the captions would no longer describe the drafts
    sitting under them. One plan per day, fixed once written.

    :param store: The business store.
    :param count: How many slots to plan.
    :param hot_accounts: Today's hot accounts, to tilt buyer order.
    :param reuse: False forces a rebuild, replacing today's plan.
    :return: The content plan for today.
    :requirement: URS-54.5 - One content plan per day.
    """
    day = today()
    plans = store.table("content_plans")
    if reuse and day in plans:
        return plans[day]

    used = recent_pairs(store)
    hot_accounts = hot_accounts or []

    # Buyers implied by today's hot accounts come first.
    priority_buyers: List[str] = []
    for account in hot_accounts[:5]:
        size = (account.get("size") or "").lower()
        stage = (account.get("stage") or "").lower()
        if size in ("startup", "small") or stage in (
            "pre_commercial", "clinical"
        ):
            priority_buyers.append("emerging_first_gxp")
        elif size == "midsize":
            priority_buyers.append("midsize_qa_leader")
        elif size == "large":
            priority_buyers.append("csv_head_large")
    ordered_buyers = []
    for bid in priority_buyers + [b["id"] for b in BUYERS]:
        if bid not in ordered_buyers:
            ordered_buyers.append(bid)
    by_id = {b["id"]: b for b in BUYERS}

    slots: List[Dict[str, Any]] = []
    attempt = 0
    pillar_i = _seed(day, 0) % len(PILLARS)
    while len(slots) < count and attempt < count * 8:
        pillar = PILLARS[pillar_i % len(PILLARS)]
        buyer_id = ordered_buyers[len(slots) % len(ordered_buyers)]
        pair = (pillar["id"], buyer_id)
        pillar_i += 1
        attempt += 1
        if pair in used and attempt < count * 5:
            continue
        used.add(pair)
        index = len(slots)
        cta = _weighted_cta(day, index)
        buyer = by_id[buyer_id]
        slots.append({
            "slot": index + 1,
            "pillar": pillar["id"],
            "pillar_name": pillar["name"],
            "angle": pillar["angle"],
            "buyer": buyer_id,
            "buyer_name": buyer["name"],
            "buyer_who": buyer["who"],
            "buyer_pain": buyer["pain"],
            "format": FORMATS[_seed(day, index + 50) % len(FORMATS)],
            "cta": cta["id"],
            "cta_text": cta["text"],
        })

    plan = {
        "date": day,
        "count": len(slots),
        "slots": slots,
        "avoid_hooks": recent_hooks(store),
        "banned_words": BANNED_WORDS,
        "voice_rules": VOICE_RULES,
        "note": "Write the copy with the evolv-content-os skill. "
                "These slots are the brief, not the post.",
    }
    plans[day] = plan
    store.save()
    return plan


def log_post(
    store,
    pillar: str,
    buyer: str,
    hook: str,
    cta: str = "",
    status: str = "drafted",
    url: str = "",
) -> Dict[str, Any]:
    """Record a drafted or published post so it is never repeated."""
    entry = {
        "date": today(),
        "pillar": pillar,
        "buyer": buyer,
        "hook": hook[:200],
        "cta": cta,
        "status": status,
        "url": url,
        "engagement": {},
    }
    store.log("content").append(entry)
    return entry


# Matches "### Post 4 - Data integrity and Part 11 (CSV head, ...)"
# and captures the pillar name, dropping the bracketed buyer and ask.
_POST_HEADING = r"^### Post \d+ - ([^(\n]+?)\s*(?:\([^)]*\))?\s*$"


def drafts_from_brief(day: Optional[str] = None) -> Dict[str, str]:
    """Pull the written LinkedIn drafts out of a morning brief.

    Drafts are keyed by PILLAR NAME, lowercased, not by slot number.
    The planner tilts slot order toward whichever accounts are hot,
    so by the afternoon slot 3 may hold a different pillar than it
    did at 06:07. Keying by number would pair a draft with the wrong
    pillar.

    :param day: ISO date of the brief. Defaults to today.
    :return: Lowercased pillar name to draft text. Empty if no brief.
    :requirement: URS-54.4 - Surface the written post, not just the
                  plan.
    """
    path = BRIEF_DIR / f"{day or today()}.md"
    if not path.exists():
        return {}
    text = path.read_text(encoding="utf-8")
    found: Dict[str, str] = {}
    parts = re.split(_POST_HEADING, text, flags=re.M)
    # parts = [preamble, pillar, body, pillar, body, ...]
    for i in range(1, len(parts) - 1, 2):
        pillar = parts[i].strip().lower()
        body = parts[i + 1].split("\n## ")[0].strip()
        if pillar and body:
            found[pillar] = body
    return found


# Openers of the format lines the brief restates above a draft,
# e.g. "Carousel outline, 6 slides." over a slide-by-slide post.
# Built from FORMATS so a new format needs no change here.
def _opener(text: str) -> str:
    """The first two words of a line, lowercased, punctuation off."""
    words = text.lower().replace(",", " ").replace(":", " ").split()
    return " ".join(words[:2]).strip(".")


# The brief restates the slot's format verbatim above a draft, so
# an exact match is enough and cannot swallow a real sentence.
_FORMAT_LINES = {f.lower().strip(" .") for f in FORMATS}

# Short declarations the brief writes instead of the exact format.
# Kept to a 40-character line so a real hook opening with these
# words is never mistaken for scaffolding.
_SCAFFOLD_OPENERS = {
    "carousel outline", "carousel", "video script", "script",
    "post copy", "text post", "image post",
}

# "Slide 1:", "Scene 2:", "Frame 3:", "Panel 1:", "Hook:" - the
# label on a section, not part of the sentence.
_SECTION_LABEL = re.compile(
    r"^(slide|scene|frame|panel|step|part|hook|opening)"
    r"\s*\d*\s*[:.–-]\s*",
    re.I,
)

# A note written to Sree, not copy: "[Check this is true for you.]"
_EDITORIAL_NOTE = re.compile(r"^\[.*\]$")


def draft_hook(body: str) -> str:
    """The opening line of a draft, as the rotation rule records it.

    A draft in the brief is not always prose from its first line. It
    may open with a note to Sree in square brackets, or restate the
    format ("Carousel outline, 6 slides.") before the copy starts,
    and a carousel labels its sections ("Slide 1: ..."). Taking the
    literal first line logs the scaffolding instead of the post.

    So: skip bracketed notes and format restatements, strip a
    section label, and return the first real sentence.

    :param body: The draft text from the brief.
    :return: The hook, or an empty string if the draft has no prose.
    :requirement: URS-54.6 - Log what the morning run drafted.
    """
    for line in body.splitlines():
        text = line.strip().lstrip("*_>-# ").strip()
        if not text or text.startswith(("|", "```")):
            continue
        if _EDITORIAL_NOTE.match(text):
            continue
        if text.lower().startswith(("format:", "ask:", "buyer:",
                                    "angle:", "pillar:")):
            continue
        # A restated format line, e.g. "Carousel outline, 6 slides."
        bare = text.lower().strip(" .")
        if bare in _FORMAT_LINES:
            continue
        if len(text) <= 40 and _opener(text) in _SCAFFOLD_OPENERS:
            continue
        text = _SECTION_LABEL.sub("", text).strip()
        if text:
            return text
    return ""


def _entry_for(store, day: str, pillar: str, buyer: str) -> Optional[
        Dict[str, Any]]:
    """Find an existing log entry for one pillar/buyer pair on a day."""
    for post in store.log("content"):
        if (post.get("date") == day
                and post.get("pillar") == pillar
                and post.get("buyer") == buyer):
            return post
    return None


def log_drafted_posts(
    store,
    day: Optional[str] = None,
) -> Dict[str, Any]:
    """Log the posts the morning run wrote into today's brief.

    The run writes ten drafts into the brief but used to log none of
    them, so the 21-day no-repeat rule only counted the posts Sree
    logged by hand. A pillar the agent drafted on Monday could come
    back on Tuesday.

    Idempotent: a pair already logged for that day is left alone, so
    running this twice, or after Sree has marked a post published,
    changes nothing. Drafts whose heading matches no planned slot are
    reported as unmatched rather than guessed at.

    :param store: The business store.
    :param day: ISO date to log. Defaults to today.
    :return: Counts plus the pillars logged, skipped and unmatched.
    :requirement: URS-54.6 - Log what the morning run drafted.
    """
    day = day or today()
    drafts = drafts_from_brief(day)
    plan = store.table("content_plans").get(day)
    if not drafts or not plan:
        return {
            "date": day,
            "logged": 0,
            "skipped": 0,
            "drafts_found": len(drafts),
            "reason": "no drafts in the brief" if not drafts
                      else "no stored plan for that day",
            "pillars_logged": [],
            "unmatched": sorted(drafts),
        }

    by_name = {
        s["pillar_name"].strip().lower(): s for s in plan["slots"]
    }
    logged: List[str] = []
    skipped: List[str] = []
    unmatched: List[str] = []

    for name, body in drafts.items():
        slot = by_name.get(name)
        if slot is None:
            unmatched.append(name)
            continue
        if _entry_for(store, day, slot["pillar"], slot["buyer"]):
            skipped.append(slot["pillar_name"])
            continue
        entry = log_post(
            store,
            slot["pillar"],
            slot["buyer"],
            draft_hook(body),
            slot["cta"],
            status="drafted",
        )
        entry["date"] = day
        logged.append(slot["pillar_name"])

    if logged:
        store.save()
    return {
        "date": day,
        "logged": len(logged),
        "skipped": len(skipped),
        "drafts_found": len(drafts),
        "pillars_logged": sorted(logged),
        "pillars_skipped": sorted(skipped),
        "unmatched": sorted(unmatched),
    }


def mark_posted(
    store,
    pillar: str,
    buyer: str,
    hook: str,
    cta: str = "",
    url: str = "",
) -> Dict[str, Any]:
    """Record that a post went out, promoting today's draft entry.

    The morning run logs each slot as "drafted". When Sree publishes
    one, that same entry becomes "posted" and takes the hook he
    actually used. Appending a second entry instead would double the
    day's count and leave two hooks for one post.

    :param store: The business store.
    :param pillar: Pillar id from the plan slot.
    :param buyer: Buyer id from the plan slot.
    :param hook: The opening line as published.
    :param cta: Call-to-action id from the plan slot.
    :param url: Link to the published post, when known.
    :return: The entry as it now stands.
    :requirement: URS-54.7 - One log entry per post, drafted to
                  published.
    """
    day = today()
    existing = _entry_for(store, day, pillar, buyer)
    if existing is not None:
        existing["status"] = "posted"
        if hook:
            existing["hook"] = hook[:200]
        if url:
            existing["url"] = url
        return existing
    return log_post(store, pillar, buyer, hook, cta, "posted", url)
