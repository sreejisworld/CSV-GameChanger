"""Render the morning brief.

This produces a complete, useful brief from stored state alone, so
that even if the morning agent run fails you still get something at
6am. The agent's research is layered on top of this baseline.
"""

from __future__ import annotations

from typing import Any, Dict, List

from .store import (
    DASHBOARD_URL,
    lan_dashboard_url,
    today,
)


def _money(value: Any) -> str:
    try:
        return f"${float(value):,.0f}"
    except (TypeError, ValueError):
        return str(value)


def _line(label: str, value: Any) -> str:
    return f"- **{label}:** {value}"


def _business_section(data: Dict[str, Any]) -> List[str]:
    out = ["## 1. Business - prospects and pipeline", ""]
    counts = data.get("counts", {})
    out.append(
        f"Base: {counts.get('accounts', 0)} accounts, "
        f"{counts.get('contacts', 0)} contacts, "
        f"{counts.get('with_signals', 0)} with a live signal, "
        f"{counts.get('in_territory', 0)} in the SD-LA corridor."
    )
    out.append("")

    overdue = data.get("overdue_followups") or []
    if overdue:
        out += ["### Overdue follow-ups - do these first", ""]
        for row in overdue:
            out.append(
                f"- **{row['account']}** - "
                f"{row.get('next_step') or 'follow up'}"
                f" (due {row.get('next_step_due')})"
            )
        out.append("")

    hot = data.get("hot") or []
    if hot:
        out += ["### Hot - a live reason to call", "",
                "| Score | Company | Signal | Pitch | Who |",
                "|---|---|---|---|---|"]
        for row in hot:
            who = row.get("contact") or "_find the right person_"
            out.append(
                f"| {row['priority']:.0f} | {row['account']} | "
                f"{'; '.join(row.get('signals') or []) or '-'} | "
                f"{row.get('pitch') or '-'} | {who} |"
            )
        out.append("")

    territory = data.get("territory") or []
    if territory:
        out += ["### In territory, no signal yet - warm network", ""]
        for row in territory[:6]:
            title = row.get("contact_title") or ""
            out.append(
                f"- **{row['account']}** ({row.get('region')}) - "
                f"{row.get('contact') or 'no contact yet'}"
                + (f", {title}" if title else "")
            )
        out.append("")

    pipe = data.get("open_pipeline") or []
    if pipe:
        out += ["### Open pipeline", ""]
        for row in pipe:
            out.append(
                f"- **{row['account']}** - {row.get('stage')}"
                + (f", next: {row['next_step']}" if row.get("next_step")
                   else "")
            )
        out.append("")
    return out


def _content_section(plan: Dict[str, Any]) -> List[str]:
    out = ["## 2. LinkedIn - today's 10 post briefs", ""]
    out.append(
        "Each slot below is a brief, not a post. Write the copy with "
        "the evolv-content-os skill so the voice rules hold."
    )
    out.append("")
    out += ["| # | Pillar | Buyer | Format | Ask |",
            "|---|---|---|---|---|"]
    for slot in plan.get("slots", []):
        out.append(
            f"| {slot['slot']} | {slot['pillar_name']} | "
            f"{slot['buyer_name']} | {slot['format']} | {slot['cta']} |"
        )
    out.append("")
    avoid = plan.get("avoid_hooks") or []
    if avoid:
        out.append(f"Hooks already used in the last 45 days: {len(avoid)}. "
                   "Do not repeat them.")
        out.append("")
    return out


def _movie_section(data: Dict[str, Any]) -> List[str]:
    out = ["## 3. Film - deadlines, buyers and the $1M line", ""]
    out.append(
        f"Films registered: {data.get('films_registered', 0)}. "
        f"Submissions: {data.get('submissions_total', 0)} "
        f"({data.get('selections', 0)} selected or won). "
        f"Revenue to date: {_money(data.get('revenue_to_date', 0))} "
        f"of {_money(data.get('revenue_goal', 0))}."
    )
    out.append("")

    if data.get("films_registered", 0) == 0:
        out.append(
            "> No films registered yet. Nothing can be submitted until "
            "at least one is. Register them with "
            "`python growth/movie/agent.py film \"Title\"`."
        )
        out.append("")

    deadlines = data.get("deadlines") or []
    if deadlines:
        out += ["### Deadlines", "",
                "| Days | Festival | Fee | Verified | Prize |",
                "|---|---|---|---|---|"]
        for row in deadlines:
            fee = ("free" if row.get("fee_usd") == 0
                   else _money(row["fee_usd"]) if row.get("fee_usd")
                   else "unknown")
            mark = "yes" if row["verified"] else "**NO - verify first**"
            prize = (row.get("prize") or "-")[:46]
            out.append(
                f"| {row['days_left']} | {row['festival']} | {fee} | "
                f"{mark} | {prize} |"
            )
        out.append("")

    unver = data.get("unverified_count", 0)
    if unver:
        out.append(
            f"**{unver} of these deadlines are unverified.** They came "
            "from aggregator sites. Confirm on the festival's own page "
            "before you submit or pay anything."
        )
        out.append("")

    targets = [t for t in (data.get("targets") or [])][:5]
    if targets:
        out += ["### Buyers to move", ""]
        for row in targets:
            since = row.get("days_since_touch")
            when = f"{since}d ago" if since is not None else "never touched"
            out.append(
                f"- **{row['name']}** ({row['warmth']}, {row['stage']}) - "
                f"{when}" + (f". Want: {row['want']}" if row.get("want")
                             else "")
            )
        out.append("")
    return out


def _dashboard_section() -> List[str]:
    """The live links, so the brief is a place to act from.

    The brief is mostly read in email, where every row is static
    text. The dashboard holds the buttons that write state: touched,
    replied, not a fit, log a post, log a comment. Linking it here
    turns the email into a front door rather than a report.

    The 06:07 run starts the dashboard before it writes the brief,
    so by the time this lands the app is already up.

    :return: Markdown lines for the links block.
    :requirement: URS-54.8 - Reach the dashboard from the brief.
    """
    out = [
        f"**Act on this in the dashboard:** {DASHBOARD_URL}",
        "",
    ]
    lan = lan_dashboard_url()
    if lan:
        out += [
            f"On your phone, same wifi: {lan} - the link above only "
            "opens on the machine that wrote this brief.",
            "",
        ]
    return out


def render(
    business: Dict[str, Any],
    content: Dict[str, Any],
    movie: Dict[str, Any],
    day: str = "",
) -> str:
    """Build the whole morning brief as Markdown."""
    day = day or today()
    out = [
        f"# Morning brief - {day}",
        "",
        "Evolv Business 2027 and the film slate. Everything below "
        "comes from stored state, so it carries over from yesterday.",
        "",
    ]
    out += _dashboard_section()
    targets = business.get("targets", {})
    if targets:
        out += [
            "## Scoreboard",
            "",
            _line("2027 revenue target",
                  _money(targets.get("total"))),
            _line("Paid EVOLV pilots target",
                  targets.get("paid_evolv_pilots")),
            _line("Film revenue target",
                  _money(movie.get("revenue_goal", 0))),
            _line("Qualified conversations wanted this week",
                  targets.get("qualified_conversations_per_week")),
            "",
        ]
    out += _business_section(business)
    out += _content_section(content)
    out += _movie_section(movie)
    out += [
        "## Guardrails",
        "",
    ]
    for rule in (business.get("rules") or [])[:6]:
        out.append(f"- {rule}")
    out += [
        "",
        "---",
        "",
        "_Drafted by the growth agents. Every message is a draft; "
        "you send it._",
    ]
    return "\n".join(out)
