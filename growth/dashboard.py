"""Growth dashboard - read the brief, log the day, in one page.

Run it with:

    python -m streamlit run growth/dashboard.py --server.port 8513

Structured actions (buttons) write to state immediately. The
freeform box queues a note that tomorrow's 6am run reads and turns
into state, exactly like replying to the brief email.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, List

ROOT = Path(__file__).resolve().parent
for extra in (ROOT, ROOT / "business", ROOT / "movie"):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import pandas as pd  # noqa: E402
import re

import streamlit as st  # noqa: E402

from core.scoring import SIGNAL_WEIGHTS, rank_accounts  # noqa: E402
from core.store import BRIEF_DIR, days_until, today  # noqa: E402

st.set_page_config(
    page_title="Growth - EVOLV 2027",
    page_icon="*",
    layout="wide",
)

PIPE_STAGES = [
    "identified", "engaged", "conversation", "scoped", "proposal",
    "verbal", "won", "lost",
]


# -- state access ----------------------------------------------------

def business_store():
    """Open the business store fresh (no cache: we write to it)."""
    from seed import open_store
    return open_store()


def movie_store():
    """Open the film store fresh."""
    import importlib
    mod = importlib.import_module("movie.agent")
    return mod.open_store()


def load_configs():
    """Read both config files."""
    import yaml
    with (ROOT / "business" / "config.yaml").open(
        "r", encoding="utf-8"
    ) as fh:
        biz = yaml.safe_load(fh)
    with (ROOT / "movie" / "config.yaml").open(
        "r", encoding="utf-8"
    ) as fh:
        film = yaml.safe_load(fh)
    return biz, film


def queue_note(text: str) -> None:
    """Park a freeform note for the morning run to interpret."""
    path = ROOT / "state" / "inbox.json"
    data: Dict[str, Any] = {"pending": []}
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
    data.setdefault("pending", []).append(
        {"date": today(), "text": text, "processed": False}
    )
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def pending_notes() -> List[Dict[str, Any]]:
    """Notes still waiting for the morning run."""
    path = ROOT / "state" / "inbox.json"
    if not path.exists():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return [n for n in data.get("pending", []) if not n.get("processed")]


def toast(message: str) -> None:
    """Confirm a write and refresh the page."""
    st.session_state["gd_flash"] = message
    st.rerun()


# -- header ----------------------------------------------------------

biz_cfg, film_cfg = load_configs()
store = business_store()
mstore = movie_store()

if st.session_state.get("gd_flash"):
    st.success(st.session_state.pop("gd_flash"))

st.title("Growth")
st.caption(
    f"Evolv Business 2027 and the film slate. State as of {today()}. "
    "Buttons write immediately. The log box goes to tomorrow's run."
)

accounts = list(store.table("accounts").values())
live = [
    a for a in accounts
    if a.get("pipeline", {}).get("stage") not in ("won", "lost")
]
weights = {"conversation": 0.15, "scoped": 0.3, "proposal": 0.5,
           "verbal": 0.8, "won": 1.0}
forecast = sum(
    a.get("pipeline", {}).get("value", 0) * weights.get(
        a.get("pipeline", {}).get("stage", ""), 0
    )
    for a in accounts
)
film_revenue = sum(r.get("amount", 0) for r in mstore.log("revenue"))

cols = st.columns(5)
cols[0].metric("Accounts", len(accounts))
cols[1].metric(
    "Live signals", len([a for a in accounts if a.get("signals")])
)
cols[2].metric(
    "Weighted forecast", f"${forecast:,.0f}",
    delta=f"target ${biz_cfg['targets_2027']['total']:,.0f}",
    delta_color="off",
)
cols[3].metric(
    "Film revenue", f"${film_revenue:,.0f}",
    delta=f"target ${film_cfg['targets_2027']['revenue_total']:,.0f}",
    delta_color="off",
)
waiting = pending_notes()
cols[4].metric("Notes queued", len(waiting))

tabs = st.tabs(
    ["Today", "Pipeline", "Accounts", "LinkedIn", "Engage",
     "Film", "Jobs", "Log"]
)


def md_safe(text: str) -> str:
    """Escape dollar signs so Streamlit does not read them as LaTeX.

    Streamlit treats a $...$ span as inline maths, so a line like
    "Revenue to date: $0 of $1,000,000" silently renders as
    "Revenue to date: 1,000,000" and the real figure disappears.
    Money is the whole point of this dashboard, so escape it.

    :param text: Markdown that may contain currency amounts.
    :return: The same markdown with dollar signs escaped.
    :requirement: URS-54.2 - Show currency figures accurately.
    """
    return text.replace("$", r"\$")


def posts_from_brief() -> dict:
    """Today's written LinkedIn drafts, keyed by lowercased pillar.

    Thin wrapper over content.drafts_from_brief so the dashboard and
    the morning run's logging read the brief the same way.

    :return: Lowercased pillar name to draft text. Empty if no brief.
    :requirement: URS-54.4 - Surface the written post, not just the
                  plan.
    """
    from content import drafts_from_brief
    return drafts_from_brief()


def target_urls_known(plan: dict) -> bool:
    """True when every creator in the plan has a real profile URL.

    :param plan: An engagement plan from engage.plan_comments.
    :return: Whether all profile links are real rather than searches.
    :requirement: URS-55.3 - Link to the creator's latest posts.
    """
    return all(t["url_known"] for t in plan["targets"])


# -- Today -----------------------------------------------------------

with tabs[0]:
    brief_path = BRIEF_DIR / f"{today()}.md"
    if brief_path.exists():
        with st.expander("This morning's full brief", expanded=False):
            st.markdown(
                md_safe(brief_path.read_text(encoding="utf-8"))
            )
    else:
        st.info(
            f"No brief written for {today()} yet. The 6:07 run writes "
            "it, or run: python growth/daily_brief.py render"
        )

    overdue = [
        a for a in live
        if (days_until(a.get("pipeline", {}).get("next_step_due"))
            or 99) <= 0
    ]
    if overdue:
        st.subheader("Overdue")
        for acct in overdue:
            pipe = acct["pipeline"]
            st.warning(
                f"**{acct['name']}** - {pipe.get('next_step')} "
                f"(due {pipe.get('next_step_due')})"
            )

    st.subheader("Act on these")
    ranked = rank_accounts([a for a in live if a.get("signals")], 8)
    if not ranked:
        st.info(
            "No account carries a live signal. The morning run adds "
            "them, or add one yourself on the Accounts tab."
        )
    for acct in ranked:
        rank = acct["_rank"]
        best = (acct.get("contact_records") or [{}])[0]
        sigs = ", ".join(
            f"{s['type']} ({s['date']})" for s in rank["top_signals"]
        ) or "no live signal"
        with st.container(border=True):
            head, act = st.columns([3, 2])
            with head:
                st.markdown(
                    f"**{acct['name']}**  \n"
                    f"score {rank['priority']:.0f} · "
                    f"{acct.get('region', 'unknown')} · "
                    f"stage {acct.get('pipeline', {}).get('stage')}"
                )
                st.caption(sigs)
                if best.get("name"):
                    link = best.get("linkedin") or ""
                    who = f"{best['name']} - {best.get('title', '')}"
                    st.markdown(
                        f"[{who}]({link})" if link else who
                    )
                else:
                    st.caption("No contact found yet.")
                for note in (acct.get("notes") or [])[-2:]:
                    st.caption(md_safe(note))
            with act:
                b1, b2, b3 = st.columns(3)
                key = acct["id"]
                # rank_accounts hands back shallow copies, so every
                # write has to go to the stored record, not to acct.
                stored = store.table("accounts")[key]
                if b1.button("Touched", key=f"gd_t_{key}",
                             width="stretch"):
                    stored["last_touch"] = today()
                    if best.get("id") in store.table("contacts"):
                        contact = store.table("contacts")[best["id"]]
                        contact["last_touch"] = today()
                        contact["status"] = "contacted"
                    store.log("touches").append({
                        "date": today(), "contact_id": best.get("id"),
                        "contact": best.get("name"),
                        "company": stored["name"],
                        "channel": "dashboard",
                        "summary": "logged from dashboard",
                        "outcome": "contacted",
                    })
                    store.save()
                    toast(f"Touch logged on {stored['name']}.")
                if b2.button("Replied", key=f"gd_r_{key}",
                             width="stretch"):
                    stored["last_touch"] = today()
                    stored.setdefault("pipeline", {})
                    stored["pipeline"]["stage"] = "conversation"
                    store.log("touches").append({
                        "date": today(), "contact_id": best.get("id"),
                        "contact": best.get("name"),
                        "company": stored["name"],
                        "channel": "dashboard",
                        "summary": "they replied",
                        "outcome": "replied",
                    })
                    store.save()
                    toast(f"{stored['name']} moved to conversation.")
                if b3.button("Not a fit", key=f"gd_n_{key}",
                             width="stretch"):
                    stored.setdefault("pipeline", {})
                    stored["pipeline"]["stage"] = "lost"
                    stored.setdefault("notes", []).append(
                        f"{today()}: marked not a fit (dashboard)"
                    )
                    store.save()
                    toast(f"{stored['name']} marked lost.")


# -- Pipeline --------------------------------------------------------

with tabs[1]:
    st.subheader("Open pipeline")
    open_rows = [
        a for a in accounts
        if a.get("pipeline", {}).get("stage")
        not in ("none", "identified")
    ]
    if not open_rows:
        st.info(
            "Nothing in the pipeline yet. Move an account with the "
            "Replied button on the Today tab, or below."
        )
    else:
        frame = pd.DataFrame([
            {
                "Company": a["name"],
                "Stage": a["pipeline"].get("stage"),
                "Service": a["pipeline"].get("service") or "",
                "Value": a["pipeline"].get("value", 0),
                "Next step": a["pipeline"].get("next_step") or "",
                "Due": a["pipeline"].get("next_step_due") or "",
            }
            for a in open_rows
        ])
        st.dataframe(frame, width="stretch", hide_index=True)

    st.divider()
    st.subheader("Move an account")
    with st.form("gd_stage_form"):
        c1, c2, c3 = st.columns(3)
        name = c1.selectbox(
            "Account", sorted(a["name"] for a in accounts),
            key="gd_stage_name",
        )
        stage = c2.selectbox("Stage", PIPE_STAGES, key="gd_stage_val")
        value = c3.number_input(
            "Value (USD)", min_value=0, step=5000, key="gd_stage_amt"
        )
        c4, c5 = st.columns(2)
        nxt = c4.text_input("Next step", key="gd_stage_next")
        due = c5.text_input("Due (YYYY-MM-DD)", key="gd_stage_due")
        if st.form_submit_button("Save", width="stretch"):
            target = next(a for a in accounts if a["name"] == name)
            pipe = target.setdefault("pipeline", {})
            pipe["stage"] = stage
            if value:
                pipe["value"] = int(value)
            if nxt:
                pipe["next_step"] = nxt
            if due:
                pipe["next_step_due"] = due
            target.setdefault("notes", []).append(
                f"{today()}: stage -> {stage} (dashboard)"
            )
            store.save()
            toast(f"{name} saved at {stage}.")


# -- Accounts --------------------------------------------------------

with tabs[2]:
    st.subheader(f"All accounts ({len(accounts)})")
    needle = st.text_input(
        "Search company, person or title", key="gd_search"
    )
    rows = []
    for acct in accounts:
        best = (acct.get("contact_records") or [{}])[0]
        blob = " ".join([
            acct["name"], acct.get("region") or "",
            best.get("name") or "", best.get("title") or "",
        ]).lower()
        if needle and needle.lower() not in blob:
            continue
        rows.append({
            "Company": acct["name"],
            "Region": acct.get("region"),
            "Stage": acct.get("pipeline", {}).get("stage"),
            "Signals": len(acct.get("signals", [])),
            "Top contact": best.get("name") or "",
            "Title": (best.get("title") or "")[:52],
        })
    st.dataframe(
        pd.DataFrame(rows), width="stretch", hide_index=True,
        height=380,
    )

    st.divider()
    st.subheader("Record a buying signal")
    with st.form("gd_signal_form"):
        c1, c2 = st.columns(2)
        acct_name = c1.selectbox(
            "Account", sorted(a["name"] for a in accounts),
            key="gd_sig_name",
        )
        sig_type = c2.selectbox(
            "Signal", sorted(SIGNAL_WEIGHTS), key="gd_sig_type"
        )
        src = st.text_input("Source URL", key="gd_sig_src")
        note = st.text_input("Note", key="gd_sig_note")
        if st.form_submit_button("Add signal", width="stretch"):
            target = next(a for a in accounts if a["name"] == acct_name)
            target.setdefault("signals", []).append({
                "date": today(), "type": sig_type,
                "note": note, "source": src,
            })
            store.save()
            toast(f"{sig_type} recorded on {acct_name}.")


# -- LinkedIn --------------------------------------------------------

with tabs[3]:
    st.subheader("Today's ten post briefs")
    from content import (
        log_drafted_posts, mark_posted, plan_posts
    )
    plan = plan_posts(store, 10)
    logged_today = [
        p for p in store.log("content") if p.get("date") == today()
    ]
    published = [
        p for p in logged_today if p.get("status") == "posted"
    ]
    st.caption(
        f"{len(logged_today)} logged today, {len(published)} "
        "published. Pillar and buyer pairs do not repeat inside "
        "21 days."
    )
    drafts = posts_from_brief()

    # The morning run logs its drafts itself. If that step was
    # missed, the rotation rule cannot see them, so a pillar
    # drafted today could come back tomorrow. Offer the catch-up.
    pairs_today = {
        (p.get("pillar"), p.get("buyer")) for p in logged_today
    }
    unlogged = [
        s2 for s2 in plan["slots"]
        if s2["pillar_name"].strip().lower() in drafts
        and (s2["pillar"], s2["buyer"]) not in pairs_today
    ]
    if unlogged:
        st.warning(
            f"{len(unlogged)} draft(s) in today's brief are not in "
            "the log yet, so the 21-day rule cannot see them."
        )
        if st.button("Log them as drafted", key="gd_log_drafts"):
            result = log_drafted_posts(store)
            toast(f"Logged {result['logged']} draft(s).")
            st.rerun()
    for slot in plan["slots"]:
        with st.container(border=True):
            left, right = st.columns([4, 1])
            left.markdown(
                f"**{slot['slot']}. {slot['pillar_name']}** -> "
                f"{slot['buyer_name']}  \n"
                f"{slot['angle']}  \n"
                f"_{slot['format']} · ask: {slot['cta_text']}_"
            )
            draft = drafts.get(slot["pillar_name"].strip().lower())
            if draft:
                with left.expander("Full draft - copy and edit"):
                    st.code(draft, language=None, wrap_lines=True)
            else:
                left.caption(
                    "No written draft in today's brief for this slot."
                )
            hook = right.text_input(
                "Opening line", key=f"gd_hook_{slot['slot']}",
                label_visibility="collapsed",
                placeholder="paste hook, then Log",
            )
            if right.button("Log", key=f"gd_post_{slot['slot']}",
                            width="stretch"):
                if hook.strip():
                    mark_posted(store, slot["pillar"],
                                slot["buyer"], hook.strip(),
                                slot["cta"])
                    store.save()
                    toast(f"Post {slot['slot']} logged.")
                else:
                    st.warning("Paste the opening line first.")


# -- Engage ----------------------------------------------------------

with tabs[4]:
    import engage as eng

    eplan = eng.plan_comments(store)
    st.subheader("Five comments today")
    st.caption(
        "Your posts reach 1 to 13 percent of your followers and "
        "your buyers read without liking. These borrow an audience "
        "somebody else already built. LinkedIn blocks automated "
        "reading, so open the post yourself, then use the angle."
    )

    for target in eplan["targets"]:
        with st.container(border=True):
            head, act = st.columns([4, 1])
            reach = target.get("followers")
            reach_text = f"{reach:,} followers" if reach else "reach unknown"
            head.markdown(
                f"**{target['name']}** - {target.get('org') or ''}"
                "  \n"
                f"{reach_text} · {target['relation'].replace('_', ' ')}"
                f" · tier {target['tier']} · last comment "
                f"{target['last_comment_text']}"
            )
            head.caption(md_safe(target["doctrine"]))
            if target.get("caution"):
                head.warning(md_safe(target["caution"]),
                             icon=":material/warning:")
            head.markdown(f"**Angle.** {md_safe(target['angle'])}")

            if target["hooks"]:
                with head.expander("Hooks you can carry in"):
                    for hook in target["hooks"]:
                        flag = "" if hook["verified"] else (
                            " **UNVERIFIED - say so in the comment, "
                            f"check {hook['verify_at']}**"
                        )
                        st.markdown(
                            md_safe(f"- {hook['line']}{flag}"
                                    "  \n"
                                    f"  _{hook['use']}_")
                        )

            label = ("Open their posts" if target["url_known"]
                     else "Find them on LinkedIn")
            act.link_button(label, target["activity_url"],
                            width="stretch")
            posted = act.text_input(
                "What you said", key=f"gd_c_{target['id']}",
                label_visibility="collapsed",
                placeholder="paste your comment, then Log",
            )
            if act.button("Log", key=f"gd_cl_{target['id']}",
                          width="stretch"):
                if posted.strip():
                    eng.log_comment(store, target["id"],
                                    note=posted.strip())
                    toast(f"Comment on {target['name']} logged.")
                else:
                    st.warning("Paste the comment first.")

    if not target_urls_known(eplan):
        st.info(
            "No profile URLs saved yet, so the buttons run a name "
            "search. Paste each vanity URL into the `url:` field in "
            "growth/business/creators.yaml once and the buttons go "
            "straight to their recent activity."
        )

    st.markdown("**Rules**")
    for rule in eplan["rules"]:
        st.markdown(f"- {rule}")

    if eplan["held_on_cooldown"]:
        held = ", ".join(
            f"{c['name']} ({c['last']})"
            for c in eplan["held_on_cooldown"]
        )
        st.caption(f"Resting, commented recently: {held}")


# -- Film ------------------------------------------------------------

with tabs[5]:
    import importlib
    magent = importlib.import_module("movie.agent")
    magent.sync_festivals(mstore)
    mstore.save()

    films = list(mstore.table("films").values())
    st.subheader("Deadlines")
    rows = []
    for fest in mstore.table("festivals").values():
        gap = days_until(fest.get("deadline"))
        if gap is None or gap < 0 or fest.get("status") == "closed":
            continue
        rows.append({
            "Days": gap,
            "Festival": fest["name"],
            "Fee": fest.get("fee_usd"),
            "Verified": "yes" if fest.get("verified") else "NO",
            "Prize": (fest.get("prize") or "")[:46],
        })
    rows.sort(key=lambda r: r["Days"])
    if rows:
        st.dataframe(
            pd.DataFrame(rows), width="stretch", hide_index=True
        )
        unver = len([r for r in rows if r["Verified"] == "NO"])
        if unver:
            st.warning(
                f"{unver} deadlines are unverified. They came from "
                "aggregator sites. Check the festival's own page "
                "before paying a fee."
            )

    st.divider()
    c1, c2 = st.columns(2)
    with c1:
        st.subheader("Log a submission")
        with st.form("gd_submit_form"):
            fest_ids = sorted(mstore.table("festivals"))
            fid = st.selectbox("Festival", fest_ids, key="gd_sub_fest")
            if films:
                fname = st.selectbox(
                    "Film", [f["title"] for f in films],
                    key="gd_sub_film",
                )
            else:
                fname = None
                st.caption("Register a film first.")
            fee = st.number_input(
                "Fee paid", min_value=0.0, step=5.0, key="gd_sub_fee"
            )
            if st.form_submit_button("Submit", width="stretch"):
                if not fname:
                    st.warning("No film registered.")
                else:
                    film = next(
                        f for f in films if f["title"] == fname
                    )
                    fest = mstore.table("festivals")[fid]
                    mstore.log("submissions").append({
                        "date": today(), "film_id": film["id"],
                        "film": film["title"], "festival_id": fid,
                        "festival": fest["name"], "fee_usd": fee,
                        "status": "submitted", "result": None,
                        "result_date": None,
                    })
                    film.setdefault("submissions", []).append(fid)
                    mstore.save()
                    toast(f"{fname} submitted to {fest['name']}.")
    with c2:
        st.subheader("Log revenue")
        with st.form("gd_rev_form"):
            source = st.text_input("Source", key="gd_rev_src")
            amount = st.number_input(
                "Amount", min_value=0.0, step=1000.0, key="gd_rev_amt"
            )
            kind = st.selectbox(
                "Type", [r["id"] for r in film_cfg["revenue_lines"]],
                key="gd_rev_type",
            )
            if st.form_submit_button("Record", width="stretch"):
                if source and amount:
                    mstore.log("revenue").append({
                        "date": today(), "source": source,
                        "amount": amount, "type": kind,
                    })
                    mstore.save()
                    toast(f"${amount:,.0f} recorded.")
                else:
                    st.warning("Source and amount are both needed.")

    subs = mstore.log("submissions")
    if subs:
        st.divider()
        st.subheader("Submissions")
        st.dataframe(
            pd.DataFrame([
                {"Date": s["date"], "Film": s["film"],
                 "Festival": s["festival"], "Fee": s.get("fee_usd"),
                 "Result": s.get("result") or "waiting"}
                for s in reversed(subs)
            ]),
            width="stretch", hide_index=True,
        )


# -- Jobs ------------------------------------------------------------

with tabs[6]:
    sys.path.insert(0, str(ROOT / "jobs"))
    import agent as ja

    try:
        jbrief = ja.search_brief()
    except ja.ProfileMissingError as exc:
        jbrief = None
        st.subheader("Job search")
        st.info(str(exc))

    if jbrief is not None:
        jstore = ja.open_store()

        st.subheader(f"Job search - {jbrief['candidate']}")
        st.caption(
            "The 6am run searches his companies and boards, scores what "
            "it finds against his profile, and emails the shortlist. "
            "This tab is where he says what he did about it."
        )
        if jbrief["confidential"]:
            st.info(
                "Confidential search. He is employed at "
                f"{', '.join(jbrief['exclude_companies'])}, so roles "
                "there are filtered out and nobody is contacted on his "
                "behalf."
            )

        sent_today = jstore.table("shortlists").get(today(), [])
        seen_rows = jstore.table("seen")
        jcols = st.columns(3)
        jcols[0].metric("Sent today", len(sent_today))
        jcols[1].metric("Roles sent in all", len(seen_rows))
        jcols[2].metric("Applications", len(jstore.log("applied")))

        st.divider()
        def job_card(key: str, row: dict) -> None:
            """Render one role with an Applied button."""
            with st.container(border=True):
                left, right = st.columns([4, 1])
                title = row.get("title") or "role"
                company = row.get("company") or "company"
                left.markdown(f"**{title}** - {company}")
                if row.get("url"):
                    left.markdown(row["url"])
                bits = [f"match score {row.get('score', 0)}"]
                age = row.get("age_days")
                if age is not None:
                    bits.append(f"posted {age} days ago")
                else:
                    bits.append("no posting date")
                count = row.get("applicants")
                if count is not None:
                    bits.append(f"{count} applicants")
                if row.get("source_kind") == "aggregator":
                    bits.append("republished listing, may be stale")
                left.caption(" - ".join(bits))
                if right.button("Applied", key=f"gj_app_{key}",
                                width="stretch"):
                    ja.log_application(jstore, company, title,
                                       row.get("url", ""))
                    toast(f"Logged: {company}.")
                    st.rerun()

        rows_today = [(k, seen_rows.get(k) or {}) for k in sent_today]
        urgent = [(k, r) for k, r in rows_today if r.get("urgent")]
        later = [(k, r) for k, r in rows_today if not r.get("urgent")]
        urgent.sort(key=lambda kr: kr[1].get("age_days") or 0)

        st.subheader("Apply first")
        st.caption(
            f"Posted inside {ja.APPLY_FIRST_DAYS} days, and under "
            f"{ja.APPLY_FIRST_APPLICANTS} applicants where the "
            "source says. Newest first, because being early is "
            "most of the advantage."
        )
        if not sent_today:
            st.caption(
                "Nothing sent yet today. The 5pm run fills this in, "
                "or run it by hand: python growth/jobs/agent.py "
                "rank -f found.json --send"
            )
        elif not urgent:
            st.info(
                "None of today's roles cleared the freshness bar. "
                "They are all under Worth a look, with the reason "
                "on each one."
            )
        for key, row in urgent:
            job_card(key, row)

        if later:
            st.divider()
            st.subheader(f"Worth a look ({len(later)})")
            st.caption(
                "Good matches that are older, already busy, or "
                "undated. Still worth applying to, just not a race."
            )
            for key, row in later:
                held = row.get("held_back") or (
                    "the run that found this did not record a date"
                )
                st.caption(f"Held back: {held}")
                job_card(key, row)

        st.divider()
        st.subheader("Open applications")
        open_apps = ja.open_applications(jstore)
        if not open_apps:
            st.caption("Nothing waiting on a reply.")
        else:
            chase = [a for a in open_apps if a["worth_chasing"]]
            if chase:
                st.warning(
                    f"{len(chase)} application(s) have had no reply for "
                    "10 days or more. Worth a follow-up."
                )
            st.dataframe(
                pd.DataFrame([
                    {"Days": a["age_days"], "Company": a["company"],
                     "Role": a["title"], "Status": a["status"],
                     "Chase": "yes" if a["worth_chasing"] else ""}
                    for a in open_apps
                ]),
                width="stretch", hide_index=True,
            )

        with st.expander("Log an application by hand"):
            ja_company = st.text_input("Company", key="gj_company")
            ja_title = st.text_input("Role", key="gj_title")
            ja_url = st.text_input("Link", key="gj_url")
            ja_status = st.selectbox(
                "Status",
                ["applied", "interviewing", "offer", "rejected",
                 "withdrawn"],
                key="gj_status",
            )
            if st.button("Save", key="gj_save"):
                if ja_company.strip() and ja_title.strip():
                    ja.log_application(
                        jstore, ja_company.strip(), ja_title.strip(),
                        ja_url.strip(), ja_status,
                    )
                    toast("Saved.")
                    st.rerun()
                else:
                    st.warning("Company and role are both needed.")

        with st.expander(
            f"Search him by hand ({jbrief['company_count']} companies "
            "on his list)"
        ):
            st.caption(
                "LinkedIn blocks automated readers, so the run never "
                "reads it. Paste these into LinkedIn search yourself."
            )
            for q in jbrief["linkedin"]["hand_queries"]:
                st.code(q, language=None)
            st.caption("Companies, his named ones first:")
            st.dataframe(
                pd.DataFrame([
                    {"Company": c["name"], "Tier": c["tier"],
                     "Group": c["group"].replace("_", " "),
                     "Why": c["note"]}
                    for c in jbrief["companies"]
                ]),
                width="stretch", hide_index=True,
            )


# -- Log -------------------------------------------------------------

with tabs[7]:
    st.subheader("Tell it what you did")
    st.caption(
        "Plain English, no format. This is the same as replying to "
        "the brief email. Tomorrow's 6am run reads it, works out what "
        "changed, and writes it into state."
    )
    text = st.text_area(
        "What happened today",
        height=190,
        key="gd_note",
        placeholder=(
            "Called Eve Kwan at Crinetics, booked Thursday 2pm.\n"
            "DMd Setara, no reply yet.\n"
            "Posted 3 of the LinkedIn posts.\n"
            "Submitted Colors to Chroma Awards.\n"
            "Beren is a dead end, their QA is outsourced."
        ),
    )
    if st.button("Queue for tomorrow", type="primary"):
        if text.strip():
            queue_note(text.strip())
            toast("Queued. Tomorrow's run will process it.")
        else:
            st.warning("Nothing to queue.")

    if waiting:
        st.divider()
        st.subheader(f"Waiting to be processed ({len(waiting)})")
        for note in waiting:
            st.text_area(
                note["date"], note["text"], disabled=True,
                key=f"gd_pending_{note['date']}_{hash(note['text'])}",
            )

    st.divider()
    st.subheader("Recent touches")
    touches = store.log("touches")[-15:]
    if touches:
        st.dataframe(
            pd.DataFrame([
                {"Date": t["date"], "Who": t.get("contact") or "",
                 "Company": t.get("company") or "",
                 "Channel": t.get("channel"),
                 "Outcome": t.get("outcome")}
                for t in reversed(touches)
            ]),
            width="stretch", hide_index=True,
        )
    else:
        st.caption("Nothing logged yet.")
