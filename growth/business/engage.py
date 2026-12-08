"""Comment engine: five creators a day, with an angle for each.

Sree's own LinkedIn analytics say his posts reach 1 to 13 percent of
his followers, and that QA and CSV leaders read without liking.
Commenting borrows an audience somebody else already built.

LinkedIn authwalls every automated browser (it answers HTTP 999), so
this module does NOT read anybody's posts. It picks who to go to
today, says how to comment on that particular person, and supplies
dated regulatory hooks. Sree opens the post and brings the specifics.
Pretending to have read the post would produce confident comments
about things that were never said.

Usage:
    python growth/business/engage.py plan
    python growth/business/engage.py log nuno --url ... --note "..."
    python growth/business/engage.py creators

:requirement: URS-55.1 - Plan daily engagement on named creators.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from core.store import Store, days_since, today  # noqa: E402

CREATORS_PATH = ROOT / "creators.yaml"
STATE_PATH = ROOT.parent / "state" / "business.json"

# Days before the same creator may be commented on again. Commenting
# on one person daily reads as following them around.
CREATOR_COOLDOWN_DAYS = 3

# How many creators to brief each day.
DAILY_COMMENTS = 5

TIER_WEIGHT = {"a": 40, "b": 25, "c": 12}

# How to comment, by relationship. The wrong register is worse than
# no comment: teaching a Merck quality head loses the room.
DOCTRINE = {
    "in_house_leader": (
        "They are the buyer. Comment as a peer who has run the same "
        "problem, never as a teacher. One concrete thing you saw "
        "happen, then stop."
    ),
    "standard_setter": (
        "They write or chair the guidance. Defer to the text, then "
        "add one observation from the floor they cannot have, "
        "because they are not inside a 40-person biotech. A precise "
        "question beats a claim."
    ),
    "peer_expert": (
        "A competitor whose audience is full of your buyers. Add a "
        "complementary angle. Never undercut them - buyers read a "
        "swipe as insecurity, and the community is small."
    ),
    "partner_channel": (
        "A route to large pharma, which the guardrails keep out of "
        "direct reach. Comment to be known and placeable, not to "
        "sell. Never approach their clients."
    ),
}

# Dated regulatory hooks. A comment that lands carries a date or a
# clause somebody else has not looked up. `verified` false means the
# date came from our own register and should be re-read before it is
# stated publicly as fact.
HOOKS: List[Dict[str, Any]] = [
    {
        "id": "annex22_draft",
        "topics": ["ai_in_gxp", "ai_trust", "ai_governance",
                   "ai_validation", "trustworthy_ai", "genai"],
        "line": "EU GMP Annex 22 is still a DRAFT. Consultation "
                "closed October 2025 and the text was expected to "
                "pass to the Commission in Q4 2026.",
        "use": "Most posts treat Annex 22 as settled law. Saying "
               "plainly that it is not, and that the generative-AI "
               "restriction may still change, is the single "
               "highest-value correction available in this space.",
        "verified": False,
        "verify_at": "EudraLex Volume 4 / EMA GMDP inspectors",
    },
    {
        "id": "ai_act_deferral",
        "topics": ["ai_governance", "ai_in_gxp", "ai_audit",
                   "trustworthy_ai", "ai_validation"],
        "line": "The EU AI Act Annex III high-risk obligations were "
                "deferred by the Digital Omnibus. Our register has "
                "2027-12-02; Annex I product-embedded AI is "
                "2027-08-02.",
        "use": "Teams are still planning against the original "
               "dates. Naming the deferral, and saying to confirm "
               "on EUR-Lex rather than taking your word, reads as "
               "someone who tracks primary sources.",
        "verified": False,
        "verify_at": "EUR-Lex / European Commission AI Act page",
    },
    {
        "id": "csa_guidance",
        "topics": ["csa_transition", "csv", "qms", "gxp_automation",
                   "it_compliance"],
        "line": "CSA shifts effort, it does not reduce the "
                "obligation. Intended use, risk assessment and "
                "evidence all survive.",
        "use": "The common failure is adopting CSA vocabulary and "
               "keeping the old templates. Say what actually has "
               "to change: the risk call per function, written "
               "down with a reason an auditor can follow.",
        "verified": True,
        "verify_at": "FDA CSA guidance / GAMP 5 2nd edition",
    },
    {
        "id": "reviewer_not_tester",
        "topics": ["csa_transition", "qms", "quality_governance",
                   "quality_culture", "quality_risk"],
        "line": "CSA programmes stall at the reviewer, not the "
                "tester. Reviewers who spent ten years rejecting "
                "anything without a screenshot are being asked to "
                "accept unscripted evidence with their name on the "
                "approval.",
        "use": "This is a field observation, not a guidance quote, "
               "and almost nobody says it. It is Sree's strongest "
               "original point.",
        "verified": True,
        "verify_at": "Own engagement experience",
    },
    {
        "id": "nondeterminism",
        "topics": ["probabilistic_systems", "ai_validation",
                   "ai_in_gxp", "ai_audit"],
        "line": "A system that answers differently twice breaks the "
                "input-A-expected-output-B test that validation has "
                "rested on for twenty years.",
        "use": "Follow it with measurement rather than theory: "
               "output consistency run as a harness, with a stated "
               "tolerance, is the only answer that survives the "
               "question 'how do you know'.",
        "verified": True,
        "verify_at": "Own reproducibility harness",
    },
    {
        "id": "alcoa_ai",
        "topics": ["data_integrity", "alcoa", "part_11",
                   "chromatography_ds"],
        "line": "ALCOA++ attributability gets strange when the "
                "actor is a model. Who is attributable - the "
                "prompt author, the reviewer, or the deployer?",
        "use": "Ask it as a genuine question. It has no settled "
               "answer, which is exactly why it draws replies from "
               "the people worth meeting.",
        "verified": True,
        "verify_at": "ALCOA++ / 21 CFR Part 11 subpart B",
    },
    {
        "id": "supplier_pack",
        "topics": ["qms_governance", "it_compliance", "advisory",
                   "digital_transformation", "operations"],
        "line": "A supplier validation pack is not a validated "
                "system. It covers the supplier's intended use, "
                "not yours.",
        "use": "Say what the customer still owes: configuration, "
               "data migration, interfaces and the risk call for "
               "their own process.",
        "verified": True,
        "verify_at": "GAMP 5 supplier assessment",
    },
    {
        "id": "inspection_question",
        "topics": ["inspection_readiness", "atmp", "quality_systems",
                   "gxp_strategy", "rd_quality"],
        "line": "The question that ends badly is not 'is it "
                "validated' but 'show me how you decided this "
                "needed that much testing'.",
        "use": "Inspection-readiness posts attract people who have "
               "been in the room. A specific question they "
               "recognise earns a reply from a peer, not a like "
               "from a student.",
        "verified": True,
        "verify_at": "Own inspection experience",
    },
]


def load_creators() -> List[Dict[str, Any]]:
    """Read the creator register.

    :return: Creator records from creators.yaml.
    :requirement: URS-55.2 - Maintain a named creator register.
    """
    import yaml

    with CREATORS_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)["creators"]


def open_store() -> Store:
    """Open the business store."""
    return Store(STATE_PATH, {})


def activity_url(creator: Dict[str, Any]) -> str:
    """Where to read this creator's latest posts.

    Returns their recent-activity page when the vanity URL is known.
    Otherwise a people search by name, because a guessed LinkedIn
    URL points at a stranger.

    :param creator: A creator record.
    :return: A URL Sree can open.
    :requirement: URS-55.3 - Link to the creator's latest posts.
    """
    url = (creator.get("url") or "").strip()
    if url:
        return url.rstrip("/") + "/recent-activity/all/"
    name = creator["name"].replace(" ", "%20")
    return (
        "https://www.linkedin.com/search/results/people/?keywords="
        + name
    )


def hooks_for(creator: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Pick the regulatory hooks that fit a creator's territory.

    :param creator: A creator record.
    :return: Matching hooks, best first, at most three.
    :requirement: URS-55.4 - Supply dated hooks per creator.
    """
    territory = set(creator.get("territory") or [])
    scored = []
    for hook in HOOKS:
        overlap = len(territory & set(hook["topics"]))
        if overlap:
            scored.append((overlap, hook))
    scored.sort(key=lambda pair: -pair[0])
    return [hook for _, hook in scored[:3]]


def rank_creators(store: Store) -> List[Dict[str, Any]]:
    """Order creators by who is worth a comment today.

    Tier sets the base. Time since the last comment is added, so the
    rotation keeps moving and nobody is commented on two days
    running. Anyone inside the cooldown is held back entirely.

    :param store: The business store.
    :return: Scored creator records, best first.
    :requirement: URS-55.5 - Rotate engagement across creators.
    """
    log = store.log("comments")
    last: Dict[str, str] = {}
    counts: Dict[str, int] = {}
    for row in log:
        cid = row.get("creator_id")
        if not cid:
            continue
        counts[cid] = counts.get(cid, 0) + 1
        if row.get("date", "") > last.get(cid, ""):
            last[cid] = row["date"]

    ranked = []
    for creator in load_creators():
        cid = creator["id"]
        gap = days_since(last.get(cid))
        score = TIER_WEIGHT.get(creator.get("tier", "c"), 12)
        if gap is None:
            score += 30          # never touched: go first
            gap_text = "never"
        else:
            score += min(gap * 4, 30)
            gap_text = f"{gap}d ago"
        on_cooldown = gap is not None and gap < CREATOR_COOLDOWN_DAYS
        ranked.append({
            **creator,
            "score": score,
            "last_comment": last.get(cid),
            "last_comment_text": gap_text,
            "comments_total": counts.get(cid, 0),
            "on_cooldown": on_cooldown,
            "activity_url": activity_url(creator),
        })
    ranked.sort(key=lambda c: (c["on_cooldown"], -c["score"]))
    return ranked


def plan_comments(store: Store, count: int = DAILY_COMMENTS) -> Dict:
    """Build today's comment round.

    :param store: The business store.
    :param count: How many creators to brief.
    :return: Today's engagement plan.
    :requirement: URS-55.1 - Plan daily engagement on named creators.
    """
    ranked = rank_creators(store)
    picked = [c for c in ranked if not c["on_cooldown"]][:count]
    targets = []
    for creator in picked:
        targets.append({
            "id": creator["id"],
            "name": creator["name"],
            "org": creator.get("org"),
            "location": creator.get("location"),
            "followers": creator.get("followers"),
            "tier": creator.get("tier"),
            "relation": creator.get("relation"),
            "doctrine": DOCTRINE.get(creator.get("relation"), ""),
            "territory": creator.get("territory"),
            "why": creator.get("why"),
            "angle": creator.get("angle"),
            "caution": creator.get("caution"),
            "activity_url": creator["activity_url"],
            "url_known": bool((creator.get("url") or "").strip()),
            "last_comment_text": creator["last_comment_text"],
            "comments_total": creator["comments_total"],
            "hooks": hooks_for(creator),
        })
    return {
        "date": today(),
        "count": len(targets),
        "targets": targets,
        "held_on_cooldown": [
            {"id": c["id"], "name": c["name"],
             "last": c["last_comment_text"]}
            for c in ranked if c["on_cooldown"]
        ],
        "rules": [
            "Never open with praise. 'Great post' is invisible.",
            "Two to four sentences. Longer reads as a blog in "
            "somebody else's house.",
            "Carry one fact the post did not have: a date, a "
            "clause, or something you watched happen.",
            "Never pitch. Never link to EVOLV. The profile click "
            "is the conversion.",
            "Mark anything unverified as unverified, in the "
            "comment itself.",
            "Plain hyphens, never em dashes.",
            "A human posts every comment. These are drafts.",
        ],
        "note": "LinkedIn authwalls automated browsers, so nobody "
                "read today's posts. Open the link, read the post, "
                "then use the angle. If the post does not fit the "
                "angle, skip it and take the next creator.",
    }


def log_comment(
    store: Store,
    creator_id: str,
    url: str = "",
    note: str = "",
    replied: bool = False,
) -> Dict[str, Any]:
    """Record a comment so the rotation and cooldown stay honest.

    :param store: The business store.
    :param creator_id: Which creator was commented on.
    :param url: Link to the post, if captured.
    :param note: What the comment said.
    :param replied: Whether the creator replied.
    :return: The logged row.
    :requirement: URS-55.6 - Track engagement for the rotation.
    """
    row = {
        "date": today(),
        "creator_id": creator_id,
        "url": url,
        "note": note,
        "replied": replied,
    }
    store.log("comments").append(row)
    store.save()
    return row


def cmd_plan(args) -> None:
    """Print today's comment round as JSON."""
    store = open_store()
    print(json.dumps(plan_comments(store, args.count), indent=2))


def cmd_log(args) -> None:
    """Log a comment that was actually posted."""
    store = open_store()
    known = {c["id"] for c in load_creators()}
    if args.creator not in known:
        sys.exit(f"Unknown creator. Known: {', '.join(sorted(known))}")
    row = log_comment(store, args.creator, args.url or "",
                      args.note or "", args.replied)
    print(json.dumps(row, indent=2))


def cmd_creators(args) -> None:
    """Print the register with rotation state."""
    store = open_store()
    for creator in rank_creators(store):
        flag = "HELD" if creator["on_cooldown"] else "    "
        print(
            f"{flag} {creator['score']:>3} {creator['id']:<14}"
            f"{creator.get('relation', ''):<16}"
            f"{creator['last_comment_text']:<8}"
            f"{creator['comments_total']} total"
        )


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="engage")
    subs = parser.add_subparsers(dest="cmd", required=True)

    plan = subs.add_parser("plan", help="today's five")
    plan.add_argument("--count", type=int, default=DAILY_COMMENTS)
    plan.set_defaults(func=cmd_plan)

    log = subs.add_parser("log", help="record a posted comment")
    log.add_argument("creator")
    log.add_argument("--url", default="")
    log.add_argument("--note", default="")
    log.add_argument("--replied", action="store_true")
    log.set_defaults(func=cmd_log)

    listing = subs.add_parser("creators", help="register and state")
    listing.set_defaults(func=cmd_creators)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
