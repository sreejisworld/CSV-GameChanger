"""Evolv Business 2027 — the command layer over the account base.

The morning run calls `brief` to get ranked work, then calls
`signal`, `touch` and `stage` to write back what happened. All
ranking is deterministic; see core/scoring.py.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import yaml  # noqa: E402

from core.scoring import (  # noqa: E402
    SIGNAL_WEIGHTS, contact_score, rank_accounts,
)
from core.store import days_until, slug, today  # noqa: E402

from seed import (  # noqa: E402
    attach_contact_records, infer_regions, open_store,
)

CONFIG = Path(__file__).resolve().parent / "config.yaml"

STAGES = [
    "none", "identified", "engaged", "conversation", "scoped",
    "proposal", "verbal", "won", "lost",
]


def load_config() -> Dict[str, Any]:
    """Read the standing orders."""
    with CONFIG.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _find_account(store, needle: str) -> Optional[Dict[str, Any]]:
    accounts = store.table("accounts")
    if needle in accounts:
        return accounts[needle]
    key = slug(needle)
    if key in accounts:
        return accounts[key]
    matches = [
        a for a in accounts.values()
        if needle.lower() in a["name"].lower()
    ]
    return matches[0] if len(matches) == 1 else (
        matches[0] if matches else None
    )


def _find_contact(store, needle: str) -> Optional[Dict[str, Any]]:
    contacts = store.table("contacts")
    if needle in contacts:
        return contacts[needle]
    matches = [
        c for c in contacts.values()
        if needle.lower() in c["name"].lower()
    ]
    return matches[0] if matches else None


def _service_for(config: Dict[str, Any], signals: List[str]) -> Optional[Dict]:
    """Pick the service whose buying signals best match what is live."""
    best, best_hits = None, 0
    for service in config["services"]:
        hits = len(set(service.get("buying_signal", [])) & set(signals))
        if hits > best_hits:
            best, best_hits = service, hits
    return best


# -- commands --------------------------------------------------------

def cmd_add(args) -> None:
    """Add or update an account, typically from a feeder email."""
    store = open_store()
    acct_id = slug(args.company)
    account = store.upsert("accounts", {
        "id": acct_id,
        "name": args.company,
        "region": (args.region or "unknown").lower(),
        "size": args.size or "unknown",
        "stage": args.stage or "unknown",
        "source": args.source or "manual",
        "website": args.website or "",
        "signals": [],
        "contacts": [],
        "notes": [],
        "pipeline": {
            "stage": "identified", "service": None, "value": 0,
            "next_step": None, "next_step_due": None,
        },
        "last_touch": None,
    })
    if args.note:
        account.setdefault("notes", []).append(
            f"{today()}: {args.note}"
        )
    attach_contact_records(store)
    store.save()
    print(json.dumps({"added": account["id"],
                      "name": account["name"]}, indent=2))


def cmd_signal(args) -> None:
    """Record a buying signal against an account."""
    store = open_store()
    account = _find_account(store, args.account)
    if account is None:
        sys.exit(f"No account matching '{args.account}'. Use `add`.")
    if args.type not in SIGNAL_WEIGHTS:
        sys.exit(
            f"Unknown signal '{args.type}'. Known: "
            + ", ".join(sorted(SIGNAL_WEIGHTS))
        )
    added = store.append_unique
    entry = {
        "date": args.date or today(),
        "type": args.type,
        "note": args.note or "",
        "source": args.source or "",
    }
    signals = account.setdefault("signals", [])
    duplicate = any(
        s.get("type") == entry["type"] and s.get("date") == entry["date"]
        for s in signals
    )
    if duplicate:
        print(f"Already recorded: {entry['type']} on {entry['date']}")
        return
    signals.append(entry)
    attach_contact_records(store)
    store.save()
    print(json.dumps({
        "account": account["name"], "signal": entry["type"],
        "weight": SIGNAL_WEIGHTS[entry["type"]],
    }, indent=2))


def cmd_touch(args) -> None:
    """Log an outreach so the agent stops suggesting it."""
    store = open_store()
    contact = _find_contact(store, args.contact)
    if contact is None:
        sys.exit(f"No contact matching '{args.contact}'.")
    stamp = args.date or today()
    contact["last_touch"] = stamp
    contact["status"] = args.outcome or "contacted"
    account = store.table("accounts").get(contact.get("company_id"))
    if account:
        account["last_touch"] = stamp
    store.log("touches").append({
        "date": stamp,
        "contact_id": contact["id"],
        "contact": contact["name"],
        "company": contact.get("company"),
        "channel": args.channel,
        "summary": args.summary or "",
        "outcome": args.outcome or "sent",
    })
    attach_contact_records(store)
    store.save()
    print(json.dumps({
        "logged": contact["name"], "channel": args.channel,
        "date": stamp,
    }, indent=2))


def cmd_stage(args) -> None:
    """Move an account along the pipeline."""
    store = open_store()
    account = _find_account(store, args.account)
    if account is None:
        sys.exit(f"No account matching '{args.account}'.")
    if args.stage not in STAGES:
        sys.exit(f"Stage must be one of: {', '.join(STAGES)}")
    pipeline = account.setdefault("pipeline", {})
    pipeline["stage"] = args.stage
    if args.service:
        pipeline["service"] = args.service
    if args.value is not None:
        pipeline["value"] = args.value
    if args.next:
        pipeline["next_step"] = args.next
    if args.due:
        pipeline["next_step_due"] = args.due
    account.setdefault("notes", []).append(
        f"{today()}: stage -> {args.stage}"
    )
    attach_contact_records(store)
    store.save()
    print(json.dumps({"account": account["name"],
                      "pipeline": pipeline}, indent=2))


def cmd_pipeline(args) -> None:
    """Show the pipeline against the 2027 targets."""
    store = open_store()
    config = load_config()
    buckets: Dict[str, Dict[str, Any]] = {}
    for account in store.table("accounts").values():
        pipe = account.get("pipeline", {})
        stage = pipe.get("stage", "none")
        bucket = buckets.setdefault(stage, {"count": 0, "value": 0,
                                            "names": []})
        bucket["count"] += 1
        bucket["value"] += pipe.get("value", 0) or 0
        if stage not in ("none", "identified"):
            bucket["names"].append(account["name"])
    targets = config["targets_2027"]
    weighted = {
        "conversation": 0.15, "scoped": 0.3,
        "proposal": 0.5, "verbal": 0.8, "won": 1.0,
    }
    forecast = sum(
        buckets.get(stage, {}).get("value", 0) * weight
        for stage, weight in weighted.items()
    )
    print(json.dumps({
        "stages": buckets,
        "weighted_forecast": round(forecast),
        "target_total_2027": targets["total"],
        "gap": round(targets["total"] - forecast),
    }, indent=2, default=str))


def cmd_brief(args) -> None:
    """Today's ranked work. Emits JSON for the brief renderer."""
    store = open_store()
    config = load_config()
    infer_regions(store)
    attach_contact_records(store)

    accounts = list(store.table("accounts").values())
    primary = {r.lower() for r in config["territory"]["primary"]}

    def in_territory(acct: Dict[str, Any]) -> bool:
        return (acct.get("region") or "").lower() in primary

    live = [a for a in accounts
            if a.get("pipeline", {}).get("stage") not in ("won", "lost")]
    hot = rank_accounts(
        [a for a in live if a.get("signals")], limit=args.limit
    )
    territory = rank_accounts(
        [a for a in live if in_territory(a) and not a.get("signals")],
        limit=args.limit,
    )
    open_pipe = rank_accounts(
        [a for a in live
         if a.get("pipeline", {}).get("stage")
         not in ("none", "identified")],
        limit=20,
    )

    def shape(acct: Dict[str, Any]) -> Dict[str, Any]:
        rank = acct["_rank"]
        sig_types = [s["type"] for s in rank["top_signals"]]
        service = _service_for(config, sig_types)
        best = (acct.get("contact_records") or [{}])[0]
        return {
            "account": acct["name"],
            "id": acct["id"],
            "region": acct.get("region"),
            "priority": rank["priority"],
            "stage": acct.get("pipeline", {}).get("stage"),
            "signals": [
                f"{s['type']} ({s['date']})" for s in rank["top_signals"]
            ],
            "pitch": service["name"] if service else None,
            "price_band": service["price_band"] if service else None,
            "contact": best.get("name"),
            "contact_title": best.get("title"),
            "linkedin": best.get("linkedin"),
            "days_since_touch": rank["days_since_touch"],
            "next_step": acct.get("pipeline", {}).get("next_step"),
            "next_step_due": acct.get("pipeline", {}).get("next_step_due"),
        }

    overdue = [
        shape(a) for a in open_pipe
        if (days_until(a.get("pipeline", {}).get("next_step_due"))
            or 99) <= 0
    ]
    payload = {
        "generated": today(),
        "counts": {
            "accounts": len(accounts),
            "contacts": len(store.table("contacts")),
            "with_signals": len([a for a in accounts if a.get("signals")]),
            "in_territory": len([a for a in accounts if in_territory(a)]),
        },
        "overdue_followups": overdue,
        "hot": [shape(a) for a in hot],
        "territory": [shape(a) for a in territory],
        "open_pipeline": [shape(a) for a in open_pipe],
        "targets": config["targets_2027"],
        "rules": config["rules"],
        "signal_sources": config["signal_sources"],
        "cadence": config["cadence"],
    }
    store.save()
    print(json.dumps(payload, indent=2, default=str))


def cmd_find(args) -> None:
    """Look up accounts or people by name."""
    store = open_store()
    needle = args.term.lower()
    hits = {
        "accounts": [
            {"id": a["id"], "name": a["name"], "region": a.get("region"),
             "stage": a.get("pipeline", {}).get("stage"),
             "signals": len(a.get("signals", []))}
            for a in store.table("accounts").values()
            if needle in a["name"].lower()
        ][:15],
        "contacts": [
            {"id": c["id"], "name": c["name"], "title": c.get("title"),
             "company": c.get("company"), "score": c.get("score"),
             "linkedin": c.get("linkedin")}
            for c in store.table("contacts").values()
            if needle in c["name"].lower()
            or needle in (c.get("title") or "").lower()
            or needle in (c.get("company") or "").lower()
        ][:15],
    }
    print(json.dumps(hits, indent=2))


def cmd_enrich(args) -> None:
    """Set what research found: size, stage, region, website."""
    store = open_store()
    account = _find_account(store, args.account)
    if account is None:
        sys.exit(f"No account matching '{args.account}'.")
    for field in ("region", "size", "stage", "website"):
        value = getattr(args, field)
        if value:
            account[field] = value.lower() if field != "website" else value
    if args.note:
        account.setdefault("notes", []).append(f"{today()}: {args.note}")
    attach_contact_records(store)
    store.save()
    print(json.dumps({k: account.get(k) for k in
                      ("name", "region", "size", "stage", "website")},
                     indent=2))


def build_parser() -> argparse.ArgumentParser:
    """Wire the command-line surface."""
    parser = argparse.ArgumentParser(
        prog="evolv-business",
        description="Evolv Business 2027 agent",
    )
    subs = parser.add_subparsers(dest="command", required=True)

    brief = subs.add_parser("brief", help="today's ranked work as JSON")
    brief.add_argument("--limit", type=int, default=8)
    brief.set_defaults(func=cmd_brief)

    add = subs.add_parser("add", help="add an account")
    add.add_argument("company")
    add.add_argument("--region")
    add.add_argument("--size", choices=["startup", "small", "midsize",
                                        "large", "cro_cdmo", "unknown"])
    add.add_argument("--stage", choices=["pre_commercial", "clinical",
                                         "first_launch", "commercial",
                                         "device", "cdmo", "unknown"])
    add.add_argument("--website")
    add.add_argument("--source")
    add.add_argument("--note")
    add.set_defaults(func=cmd_add)

    sig = subs.add_parser("signal", help="record a buying signal")
    sig.add_argument("account")
    sig.add_argument("type")
    sig.add_argument("--note")
    sig.add_argument("--source")
    sig.add_argument("--date")
    sig.set_defaults(func=cmd_signal)

    touch = subs.add_parser("touch", help="log an outreach")
    touch.add_argument("contact")
    touch.add_argument("channel")
    touch.add_argument("--summary")
    touch.add_argument("--outcome")
    touch.add_argument("--date")
    touch.set_defaults(func=cmd_touch)

    stage = subs.add_parser("stage", help="move the pipeline")
    stage.add_argument("account")
    stage.add_argument("stage", choices=STAGES)
    stage.add_argument("--service")
    stage.add_argument("--value", type=int)
    stage.add_argument("--next")
    stage.add_argument("--due")
    stage.set_defaults(func=cmd_stage)

    enrich = subs.add_parser("enrich", help="fill in researched facts")
    enrich.add_argument("account")
    enrich.add_argument("--region")
    enrich.add_argument("--size")
    enrich.add_argument("--stage")
    enrich.add_argument("--website")
    enrich.add_argument("--note")
    enrich.set_defaults(func=cmd_enrich)

    pipe = subs.add_parser("pipeline", help="pipeline vs 2027 targets")
    pipe.set_defaults(func=cmd_pipeline)

    find = subs.add_parser("find", help="search accounts and people")
    find.add_argument("term")
    find.set_defaults(func=cmd_find)

    return parser


def main() -> None:
    """Entry point."""
    args = build_parser().parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
