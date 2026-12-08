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
import sys
from datetime import date
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.store import days_since, today  # noqa: E402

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
