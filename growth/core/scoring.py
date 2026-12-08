"""Deterministic scoring shared by both growth agents.

Scores are intentionally boring arithmetic, not model output, so
that two runs on the same state always rank the same work in the
same order. The agent's judgment goes into *choosing* signals and
writing the outreach, not into the ranking.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .store import days_since, days_until

# How much a fresh buying signal is worth, before decay.
SIGNAL_WEIGHTS: Dict[str, int] = {
    "fda_483": 30,
    "fda_warning_letter": 34,
    "data_integrity_finding": 32,
    "erp_lims_mes_qms_project": 26,
    "first_commercial_launch": 24,
    "ind_nda_bla_filing": 21,
    "ai_initiative_announced": 21,
    "csv_qa_job_posting": 19,
    "cloud_migration": 16,
    "inspection_upcoming": 17,
    "funding_round": 15,
    "exec_change_quality_it": 15,
    "acquisition_or_merger": 14,
    "new_facility": 12,
    "conference_appearance": 8,
    "content_engagement": 7,
    "referral": 28,
    "inbound_enquiry": 40,
}

# A signal is worth full value for a fortnight, then fades to
# nothing over a quarter. Stale news is not a reason to call.
SIGNAL_FULL_DAYS = 14
SIGNAL_DEAD_DAYS = 90

REGION_FIT = {
    "san diego": 25,
    "los angeles / ventura / orange county": 25,
    "orange county": 23,
    "los angeles": 25,
    "ventura": 20,
    "inland empire": 14,
    "bay area": 10,
    "california": 12,
    "usa": 6,
    "india": 3,
    "europe": 3,
}

SIZE_FIT = {
    "startup": 20,
    "small": 24,
    "midsize": 25,
    "large": 10,
    "cro_cdmo": 18,
    "unknown": 8,
}

STAGE_FIT = {
    "pre_commercial": 22,
    "clinical": 20,
    "first_launch": 25,
    "commercial": 18,
    "device": 16,
    "cdmo": 17,
    "unknown": 8,
}

# Words in a job title that say this person can sign or sponsor.
AUTHORITY_WORDS = [
    ("chief", 20), ("c-level", 20), ("cqo", 20), ("cio", 20),
    ("vice president", 18), ("vp ", 18), ("head of", 16),
    ("head-", 16), ("executive director", 16), ("senior director", 15),
    ("director", 13), ("associate director", 11), ("principal", 9),
    ("senior manager", 8), ("manager", 6), ("lead", 5),
]

# Words that say this person owns the problem we solve.
DOMAIN_WORDS = [
    ("computer system validation", 18), ("csv", 16), ("csa", 16),
    ("data integrity", 14), ("it quality", 15), ("quality assurance", 12),
    ("qa", 10), ("compliance", 11), ("validation", 14),
    ("quality", 9), ("regulatory", 8), ("it gxp", 16),
    ("gxp", 12), ("digital quality", 14), ("information technology", 8),
]


def signal_value(signal: Dict[str, Any]) -> float:
    """Current worth of one signal, after time decay."""
    base = SIGNAL_WEIGHTS.get(signal.get("type", ""), 8)
    age = days_since(signal.get("date")) or 0
    if age <= SIGNAL_FULL_DAYS:
        return float(base)
    if age >= SIGNAL_DEAD_DAYS:
        return 0.0
    span = SIGNAL_DEAD_DAYS - SIGNAL_FULL_DAYS
    return base * (1 - (age - SIGNAL_FULL_DAYS) / span)


def title_score(title: Optional[str]) -> Dict[str, int]:
    """Split a job title into authority and domain points."""
    text = (title or "").lower()
    authority = max(
        (pts for word, pts in AUTHORITY_WORDS if word in text),
        default=0,
    )
    domain = max(
        (pts for word, pts in DOMAIN_WORDS if word in text),
        default=0,
    )
    return {"authority": authority, "domain": domain}


def contact_score(contact: Dict[str, Any]) -> int:
    """Rank one person: can they buy, and do they own the pain?"""
    parts = title_score(contact.get("title"))
    score = parts["authority"] + parts["domain"]
    if contact.get("connected_on"):
        score += 8  # an existing connection is a warm door
    return score


def account_fit(account: Dict[str, Any]) -> int:
    """Static fit: right place, right size, right stage, right people."""
    region = (account.get("region") or "unknown").lower()
    fit = REGION_FIT.get(region, 5)
    fit += SIZE_FIT.get(account.get("size", "unknown"), 8)
    fit += STAGE_FIT.get(account.get("stage", "unknown"), 8)
    best = max(
        (c.get("score", 0) for c in account.get("contact_records", [])),
        default=0,
    )
    return int(fit + min(best, 38))


def account_priority(account: Dict[str, Any]) -> Dict[str, Any]:
    """Today's ranking for one account: fit, live signals, timing.

    Accounts touched in the last fortnight are pushed down so the
    agent does not nag the same person every morning.
    """
    fit = account_fit(account)
    signals = account.get("signals", [])
    live = sorted(
        ({"signal": s, "value": signal_value(s)} for s in signals),
        key=lambda row: row["value"],
        reverse=True,
    )
    signal_total = sum(row["value"] for row in live[:3])
    since = days_since(account.get("last_touch"))
    cooldown = 0
    if since is not None:
        if since < 4:
            cooldown = -40
        elif since < 10:
            cooldown = -20
        elif since < 18:
            cooldown = -8
    elif account.get("pipeline", {}).get("stage", "none") != "none":
        cooldown = 0
    stage_boost = {
        "none": 0, "identified": 2, "engaged": 10, "conversation": 18,
        "scoped": 26, "proposal": 34, "verbal": 40,
        "won": -100, "lost": -60,
    }.get(account.get("pipeline", {}).get("stage", "none"), 0)
    overdue = 0
    due = account.get("pipeline", {}).get("next_step_due")
    gap = days_until(due)
    if gap is not None:
        overdue = 30 if gap <= 0 else max(0, 18 - gap * 2)
    total = fit + signal_total + cooldown + stage_boost + overdue
    return {
        "priority": round(total, 1),
        "fit": fit,
        "signal_total": round(signal_total, 1),
        "top_signals": [row["signal"] for row in live[:3]
                        if row["value"] > 0],
        "cooldown": cooldown,
        "stage_boost": stage_boost,
        "overdue": overdue,
        "days_since_touch": since,
    }


def rank_accounts(
    accounts: List[Dict[str, Any]], limit: Optional[int] = None
) -> List[Dict[str, Any]]:
    """Attach today's priority to each account and sort, best first."""
    ranked = []
    for account in accounts:
        scored = dict(account)
        scored["_rank"] = account_priority(account)
        ranked.append(scored)
    ranked.sort(key=lambda a: a["_rank"]["priority"], reverse=True)
    return ranked[:limit] if limit else ranked


def deadline_urgency(days: Optional[int]) -> str:
    """Plain-language urgency band for a festival or proposal date."""
    if days is None:
        return "undated"
    if days < 0:
        return "closed"
    if days <= 3:
        return "critical"
    if days <= 10:
        return "urgent"
    if days <= 30:
        return "soon"
    if days <= 75:
        return "planning"
    return "later"
