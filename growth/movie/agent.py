"""AI film agent — festivals, buyers and the road to $1M in 2027.

Festivals are tracked because deadlines are unforgiving. Buyers are
tracked because festivals do not pay. Revenue is tracked because
the goal is a number, not a feeling.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml  # noqa: E402

from core.scoring import deadline_urgency  # noqa: E402
from core.store import Store, days_since, days_until, slug, today  # noqa: E402

HERE = Path(__file__).resolve().parent
CONFIG = HERE / "config.yaml"
FESTIVALS = HERE / "festivals.yaml"

DEFAULT = {
    "films": {},
    "festivals": {},
    "submissions": [],
    "targets": {},
    "pitches": [],
    "revenue": [],
    "meta": {},
}

PITCH_STAGES = [
    "cold", "researched", "contacted", "replied", "call_booked",
    "proposal", "negotiating", "won", "lost",
]


def open_store() -> Store:
    """Open the movie store."""
    return Store("movie", DEFAULT)


def load_config() -> Dict[str, Any]:
    """Read the standing orders."""
    with CONFIG.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def load_festivals() -> List[Dict[str, Any]]:
    """Read the festival calendar from disk."""
    with FESTIVALS.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)["festivals"]


def sync_festivals(store: Store) -> int:
    """Merge the YAML calendar into state, keeping live status."""
    added = 0
    for entry in load_festivals():
        record = dict(entry)
        record.setdefault("status", "open")
        record.setdefault("verified_at", None)
        before = len(store.table("festivals"))
        store.upsert("festivals", record)
        if len(store.table("festivals")) > before:
            added += 1
        # The YAML file is the source of truth for dates, because a
        # human or the morning run edits it after verifying.
        stored = store.table("festivals")[entry["id"]]
        for field in ("deadline", "verified", "fee_usd", "prize",
                      "url", "note", "event_date"):
            if field in entry:
                stored[field] = entry[field]
    return added


def _submitted_ids(store: Store) -> set:
    return {
        (s["festival_id"], s["film_id"]) for s in store.log("submissions")
    }


# -- commands --------------------------------------------------------

def cmd_film(args) -> None:
    """Register a finished film so it can be submitted."""
    store = open_store()
    film = store.upsert("films", {
        "id": slug(args.title),
        "title": args.title,
        "released": args.released or today(),
        "runtime_sec": args.runtime or 0,
        "logline": args.logline or "",
        "youtube": args.youtube or "",
        "instagram": args.instagram or "",
        "tools": (args.tools or "").split(",") if args.tools else [],
        "status": args.status or "finished",
        "submissions": [],
    })
    store.save()
    print(json.dumps(film, indent=2))


def cmd_submit(args) -> None:
    """Log a festival submission."""
    store = open_store()
    sync_festivals(store)
    fest = store.table("festivals").get(args.festival)
    if fest is None:
        sys.exit(
            f"Unknown festival '{args.festival}'. Known: "
            + ", ".join(sorted(store.table("festivals")))
        )
    film = store.table("films").get(slug(args.film))
    if film is None:
        sys.exit(f"Unknown film '{args.film}'. Register it first.")
    if not fest.get("verified"):
        print(
            "WARNING: this festival's deadline is not verified. "
            "Logging anyway, but confirm on the official page."
        )
    entry = {
        "date": today(),
        "film_id": film["id"],
        "film": film["title"],
        "festival_id": fest["id"],
        "festival": fest["name"],
        "fee_usd": args.fee if args.fee is not None else fest.get("fee_usd"),
        "status": "submitted",
        "result": None,
        "result_date": None,
    }
    store.log("submissions").append(entry)
    film.setdefault("submissions", []).append(fest["id"])
    store.save()
    print(json.dumps(entry, indent=2))


def cmd_result(args) -> None:
    """Record what a festival decided."""
    store = open_store()
    hits = [
        s for s in store.log("submissions")
        if s["festival_id"] == args.festival
        and (not args.film or s["film_id"] == slug(args.film))
    ]
    if not hits:
        sys.exit("No matching submission.")
    for entry in hits:
        entry["result"] = args.result
        entry["status"] = "decided"
        entry["result_date"] = today()
    if args.result in ("selected", "won") and args.prize:
        store.log("revenue").append({
            "date": today(), "source": args.festival,
            "amount": args.prize, "type": "festival_prize",
        })
    store.save()
    print(json.dumps({"updated": len(hits), "result": args.result},
                     indent=2))


def cmd_verify(args) -> None:
    """Mark a festival's deadline confirmed against its own page."""
    store = open_store()
    sync_festivals(store)
    fest = store.table("festivals").get(args.festival)
    if fest is None:
        sys.exit(f"Unknown festival '{args.festival}'.")
    fest["verified"] = True
    fest["verified_at"] = today()
    if args.deadline:
        fest["deadline"] = args.deadline
    if args.fee is not None:
        fest["fee_usd"] = args.fee
    if args.status:
        fest["status"] = args.status
    store.save()
    print(
        "Verified in state. Also edit festivals.yaml so the change "
        "survives a resync:\n"
        + json.dumps({k: fest.get(k) for k in
                      ("id", "deadline", "fee_usd", "status")}, indent=2)
    )


def cmd_pitch(args) -> None:
    """Log a pitch to a company that could hire you."""
    store = open_store()
    config = load_config()
    known = {o["id"]: o for o in config["target_orgs"]}
    target = store.upsert("targets", {
        "id": args.target,
        "name": known.get(args.target, {}).get("name", args.target),
        "type": known.get(args.target, {}).get("type", "unknown"),
        "stage": "cold",
        "contact": "",
        "last_touch": None,
        "notes": [],
    })
    if args.stage:
        if args.stage not in PITCH_STAGES:
            sys.exit(f"Stage must be one of: {', '.join(PITCH_STAGES)}")
        target["stage"] = args.stage
    if args.contact:
        target["contact"] = args.contact
    target["last_touch"] = today()
    if args.note:
        target.setdefault("notes", []).append(f"{today()}: {args.note}")
    store.log("pitches").append({
        "date": today(), "target_id": args.target,
        "channel": args.channel or "unknown",
        "summary": args.note or "", "stage": target["stage"],
    })
    store.save()
    print(json.dumps(target, indent=2))


def cmd_revenue(args) -> None:
    """Log money actually received."""
    store = open_store()
    store.log("revenue").append({
        "date": args.date or today(),
        "source": args.source,
        "amount": args.amount,
        "type": args.type,
    })
    store.save()
    total = sum(r["amount"] for r in store.log("revenue"))
    config = load_config()
    goal = config["targets_2027"]["revenue_total"]
    print(json.dumps({
        "logged": args.amount, "total_to_date": total,
        "goal": goal, "remaining": goal - total,
    }, indent=2))


def runtime_verdict(film: dict, fest: dict) -> dict:
    """Decide whether a film's runtime clears a festival's gate.

    Returns a verdict of "eligible", "ineligible" or "unknown", plus
    the reason. A film is ruled ineligible only when the numbers prove
    it: if the longest the film could possibly be is still under the
    festival's floor, or the shortest it could be is over the ceiling.
    Anything the pages do not state stays "unknown", never a guess.

    :param film: Film record, with runtime_sec or runtime_max_sec.
    :param fest: Festival record, with runtime_min_sec/max_sec.
    :return: Dict with verdict and reason.
    :requirement: URS-54.1 - Block submissions the film cannot win.
    """
    low = fest.get("runtime_min_sec")
    high = fest.get("runtime_max_sec")
    if low is None and high is None:
        return {"verdict": "unknown",
                "reason": "Festival states no runtime rule we have read."}

    exact = film.get("runtime_sec")
    if exact:
        longest = shortest = exact
        known = "exact"
    else:
        longest = film.get("runtime_max_sec")
        shortest = film.get("runtime_min_sec")
        known = "bounded"
        if longest is None and shortest is None:
            return {"verdict": "unknown",
                    "reason": "Film runtime not recorded. Add it with "
                              "`film --runtime-sec`."}

    if low is not None and longest is not None and longest < low:
        return {"verdict": "ineligible",
                "reason": f"Film runs at most {longest}s; festival floor "
                          f"is {low}s."}
    if high is not None and shortest is not None and shortest > high:
        return {"verdict": "ineligible",
                "reason": f"Film runs at least {shortest}s; festival "
                          f"ceiling is {high}s."}
    if known == "exact":
        return {"verdict": "eligible",
                "reason": f"{exact}s is inside the festival's range."}
    return {"verdict": "unknown",
            "reason": "Film runtime is only bounded, not exact. Record "
                      "the exact length to confirm."}


def cmd_brief(args) -> None:
    """Today's film work as JSON for the brief renderer."""
    store = open_store()
    config = load_config()
    sync_festivals(store)

    done = _submitted_ids(store)
    films = list(store.table("films").values())
    film_ids = [f["id"] for f in films]

    deadlines = []
    for fest in store.table("festivals").values():
        if fest.get("status") == "closed":
            continue
        gap = days_until(fest.get("deadline"))
        urgency = deadline_urgency(gap)
        if urgency in ("closed", "later", "undated"):
            continue
        unsubmitted = []
        blocked = []
        for fid in film_ids:
            if (fest["id"], fid) in done:
                continue
            verdict = runtime_verdict(store.table("films")[fid], fest)
            if verdict["verdict"] == "ineligible":
                blocked.append({"film": fid, "why": verdict["reason"]})
            else:
                unsubmitted.append(fid)
        deadlines.append({
            "festival": fest["name"],
            "id": fest["id"],
            "deadline": fest.get("deadline"),
            "days_left": gap,
            "urgency": urgency,
            "verified": bool(fest.get("verified")),
            "fee_usd": fest.get("fee_usd"),
            "prize": fest.get("prize"),
            "url": fest.get("url"),
            "note": fest.get("note"),
            "eligible_films_not_yet_sent": unsubmitted,
            "blocked_by_runtime": blocked,
            "runtime_rule": fest.get("runtime_rule"),
        })
    order = {"critical": 0, "urgent": 1, "soon": 2, "planning": 3,
             "undated": 4}
    deadlines.sort(key=lambda d: (order.get(d["urgency"], 9),
                                  d["days_left"] or 999))

    undated = [
        {"festival": f["name"], "id": f["id"],
         "typical_month": f.get("typical_month"),
         "note": f.get("note"), "prize": f.get("prize")}
        for f in store.table("festivals").values()
        if not f.get("deadline")
    ]

    revenue = store.log("revenue")
    earned = sum(r.get("amount", 0) for r in revenue)
    goal = config["targets_2027"]["revenue_total"]

    targets = []
    for org in config["target_orgs"]:
        state = store.table("targets").get(org["id"], {})
        since = days_since(state.get("last_touch"))
        targets.append({
            "id": org["id"], "name": org["name"], "type": org["type"],
            "warmth": org.get("warmth"), "want": org.get("want"),
            "stage": state.get("stage", "cold"),
            "days_since_touch": since,
            "contact": state.get("contact", ""),
        })
    stage_rank = {s: i for i, s in enumerate(PITCH_STAGES)}
    targets.sort(
        key=lambda t: (
            -stage_rank.get(t["stage"], 0),
            t["days_since_touch"] if t["days_since_touch"] is not None
            else 999,
        ),
        reverse=True,
    )

    subs = store.log("submissions")
    payload = {
        "generated": today(),
        "films_registered": len(films),
        "films": [
            {"id": f["id"], "title": f["title"],
             "released": f.get("released"),
             "submissions": len(f.get("submissions", []))}
            for f in films
        ],
        "deadlines": deadlines[:args.limit],
        "undated_festivals": undated,
        "unverified_count": len(
            [d for d in deadlines if not d["verified"]]
        ),
        "submissions_total": len(subs),
        "submissions_pending": len(
            [s for s in subs if s["status"] == "submitted"]
        ),
        "selections": len(
            [s for s in subs if s.get("result") in ("selected", "won")]
        ),
        "revenue_to_date": earned,
        "revenue_goal": goal,
        "revenue_gap": goal - earned,
        "revenue_lines": config["revenue_lines"],
        "targets": targets,
        "targets_2027": config["targets_2027"],
        "strategy": config["strategy"],
        "rules": config["rules"],
    }
    store.save()
    print(json.dumps(payload, indent=2, default=str))


def build_parser() -> argparse.ArgumentParser:
    """Wire the command-line surface."""
    parser = argparse.ArgumentParser(
        prog="movie-agent", description="AI film agent for 2027"
    )
    subs = parser.add_subparsers(dest="command", required=True)

    brief = subs.add_parser("brief", help="today's film work as JSON")
    brief.add_argument("--limit", type=int, default=12)
    brief.set_defaults(func=cmd_brief)

    film = subs.add_parser("film", help="register a film")
    film.add_argument("title")
    film.add_argument("--released")
    film.add_argument("--runtime", type=int)
    film.add_argument("--logline")
    film.add_argument("--youtube")
    film.add_argument("--instagram")
    film.add_argument("--tools")
    film.add_argument("--status")
    film.set_defaults(func=cmd_film)

    sub = subs.add_parser("submit", help="log a festival submission")
    sub.add_argument("festival")
    sub.add_argument("film")
    sub.add_argument("--fee", type=float)
    sub.set_defaults(func=cmd_submit)

    res = subs.add_parser("result", help="record a festival decision")
    res.add_argument("festival")
    res.add_argument("result",
                     choices=["selected", "won", "rejected", "withdrawn"])
    res.add_argument("--film")
    res.add_argument("--prize", type=float)
    res.set_defaults(func=cmd_result)

    ver = subs.add_parser("verify", help="confirm a deadline")
    ver.add_argument("festival")
    ver.add_argument("--deadline")
    ver.add_argument("--fee", type=float)
    ver.add_argument("--status", choices=["open", "closed"])
    ver.set_defaults(func=cmd_verify)

    pitch = subs.add_parser("pitch", help="log a pitch to a buyer")
    pitch.add_argument("target")
    pitch.add_argument("--stage", choices=PITCH_STAGES)
    pitch.add_argument("--contact")
    pitch.add_argument("--channel")
    pitch.add_argument("--note")
    pitch.set_defaults(func=cmd_pitch)

    rev = subs.add_parser("revenue", help="log money received")
    rev.add_argument("source")
    rev.add_argument("amount", type=float)
    rev.add_argument("type")
    rev.add_argument("--date")
    rev.set_defaults(func=cmd_revenue)

    return parser


def main() -> None:
    """Entry point."""
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
