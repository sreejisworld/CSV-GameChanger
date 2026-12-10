"""Job matcher, one candidate per profile.

Same split as the other growth agents: this module owns everything
deterministic, and the morning agent run owns everything needing
judgment.

Python decides which postings are worth his time and which he has
already been shown. The run does the searching and the writing. A
posting is never ranked by a model, so the same list of findings
always produces the same shortlist, and a role that drops down the
page did so for a reason you can read in `why`.

He is employed. The search is confidential: the agent reads public
postings and nothing else, and never contacts anyone.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from core.store import Store, days_since, today  # noqa: E402

PROFILE_PATH = ROOT / "profile.yaml"
EXAMPLE_PATH = ROOT / "profile.example.yaml"

# How many roles the morning email carries. More than this and he
# stops reading, which is worse than missing one.
DAILY_SHORTLIST = 8

# A posting below this is noise, not a near miss.
MIN_SCORE = 35

# Stop showing a posting he has already seen this many days ago,
# unless it is re-found with a materially better score.
REPEAT_AFTER_DAYS = 21

# Points for the title he wants most, falling away down his list.
TITLE_TOP = 34
TITLE_STEP = 2
TITLE_ALSO = 16

COMPANY_TIER_POINTS = {"a": 26, "b": 16}

# He will work remotely within India, or in one of four cities.
# Anywhere else is a cost, not a neutral: a role scored only on
# its domain words would otherwise outrank a workable one.
# Anywhere in India works. His home cities keep a small edge over
# the rest, not a decisive one. Outside India is a cost, not a
# neutral: scored at zero, a foreign role would still climb the
# list on its domain words alone.
LOCATION_POINTS = {
    "cities": 18,
    "remote": 18,
    "india_other": 15,
    "overseas_of_interest": -10,
    "foreign": -18,
    "unknown": 6,
}

# A posting is worth full value for a week, then fades.
FRESH_FULL_DAYS = 7
FRESH_DEAD_DAYS = 45

# A review of a live run found some listings already closed. These
# three constants drive the "apply first" cut: a role posted inside
# the last month, with fewer than a hundred applicants where the
# source bothers to say, newest first.
APPLY_FIRST_DAYS = 30
APPLY_FIRST_APPLICANTS = 100

# Phrases a closed posting uses about itself. Checked against the
# status field and the description, because an aggregator often
# leaves the copy up with this line bolted on top.
CLOSED_PHRASES = (
    "no longer accepting applications",
    "no longer available",
    "applications are closed",
    "application closed",
    "position closed",
    "position has been filled",
    "role has been filled",
    "this job has expired",
    "job expired",
    "listing expired",
    "posting expired",
    "closed for applications",
)

# "expired" on its own is too loose: a live posting can talk about
# expired certificates or expired batches, and a false positive
# hides a good role silently, which is worse than letting a closed
# one through where he can see it for himself. So the bare word is
# only trusted in the status field, which is ours to set.
CLOSED_STATUS_WORDS = ("expired", "closed", "filled", "withdrawn")

# Hosts that are the employer, or the employer's own applicant
# system. A listing here is the employer's own copy, so it is the
# one to trust about whether the role is open.
EMPLOYER_HOSTS = (
    "smartrecruiters.com", "greenhouse.io", "lever.co",
    "myworkdayjobs.com", "workday.com", "successfactors.com",
    "icims.com", "taleo.net", "avature.net", "ashbyhq.com",
    "workable.com", "recruitee.com", "eightfold.ai",
    "oraclecloud.com", "brassring.com", "jobvite.com",
)

# Hosts that republish other people's listings. The trial run
# found every stale copy on one of these, so they lose points.
AGGREGATOR_HOSTS = (
    "foundit.in", "naukri.com", "indeed.com", "careerjet",
    "mncjobsindia.com", "getmereferred.com", "ziprecruiter",
    "bayt.com", "apna.co", "talentmate.com", "weekday.works",
    "qureos.com", "glassdoor", "linkedin.com", "monsterindia",
    "shine.com", "timesjobs.com", "jobsearch.wisestep",
    "simplyhired", "neuvoo", "jooble", "trabajo", "learn4good",
    # Design and remote boards seen in real runs. Curated, often
    # good, but still somebody else's copy of the listing.
    "ixdf.org", "designproject.io", "arc.dev", "builtin.com",
    "flexjobs.com", "uplers.com", "refresh.cv", "upwork.com",
    "instahyre.com", "cutshort.io", "hirist.com", "foundit.com",
    "wellfound.com", "angel.co", "dice.com", "jobgether",
)

SOURCE_POINTS = {"employer": 8, "aggregator": -6, "unknown": 0}

DEFAULT: Dict[str, Any] = {
    "seen": {},
    "applied": [],
    "shortlists": {},
}


def open_store() -> Store:
    """Open the job-search store, creating it on first use.

    :return: The store backing this agent.
    :requirement: URS-56.1 - Remember which roles were already sent.
    """
    return Store("jobs", DEFAULT)


class ProfileMissingError(RuntimeError):
    """The candidate profile has not been filled in yet.

    profile.yaml is deliberately untracked, because it holds a
    real person's contact details and the fact that they are
    looking while still employed, so a fresh clone has only the
    example beside it.
    """


def load_profile() -> Dict[str, Any]:
    """Read the candidate's search profile from YAML.

    :return: The parsed profile.
    :raises ProfileMissingError: If profile.yaml is not there.
    :requirement: URS-56.2 - Score postings against a stored profile.
    """
    import yaml

    if not PROFILE_PATH.exists():
        raise ProfileMissingError(
            f"{PROFILE_PATH.name} is missing. Copy "
            f"{EXAMPLE_PATH.name} to {PROFILE_PATH.name} and fill "
            "it in. The live profile is untracked on purpose: it "
            "holds a real person's contact details."
        )
    with PROFILE_PATH.open("r", encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _norm(text: Optional[str]) -> str:
    """Lowercase and flatten punctuation for matching.

    Real postings write "UI/UX Designer", "Sr. UX Designer" and
    "UX - Designer" for the same job. Without flattening the
    slashes, dots and dashes to spaces, none of those matches a
    title on his list and a real role scores zero for its title.

    :param text: Any field from a posting.
    :return: Lowercased text with punctuation turned into spaces.
    :requirement: URS-56.3 - Rank roles by his stated priorities.
    """
    flat = re.sub(r"[/\\.,|()\[\]:;_-]+", " ", str(text or "").lower())
    return " ".join(flat.split())


def _blob(job: Dict[str, Any]) -> str:
    """Everything in a posting worth matching against, as one string."""
    parts = [
        job.get("title"), job.get("company"), job.get("location"),
        job.get("description"), job.get("summary"),
        " ".join(job.get("tags") or []),
    ]
    return _norm(" ".join(p for p in parts if p))


def job_key(job: Dict[str, Any]) -> str:
    """A stable identity for a posting, so repeats are recognised.

    Prefers the URL, because the same role reposted on three boards
    is three postings he would otherwise be shown three times. Falls
    back to company plus title when a source gives no link.

    :param job: A posting.
    :return: The key used in the seen store.
    :requirement: URS-56.1 - Remember which roles were already sent.
    """
    url = _norm(job.get("url"))
    if url:
        url = re.sub(r"[?#].*$", "", url).rstrip("/")
        return url
    return f"{_norm(job.get('company'))}|{_norm(job.get('title'))}"


# Job boards abbreviate ranks. "Sr. UX Designer" is the same job
# as "Senior UX Designer" and has to match the same entry.
_TITLE_ABBREV = {
    "sr": "senior",
    "jr": "junior",
    "assoc": "associate",
    "mgr": "manager",
    "prin": "principal",
}


def _norm_title(title: Optional[str]) -> str:
    """Normalise a title, expanding the rank abbreviations.

    :param title: A posting's title.
    :return: Lowercased text with ranks spelled out in full.
    :requirement: URS-56.3 - Rank roles by his stated priorities.
    """
    words = _norm(title).split()
    return " ".join(_TITLE_ABBREV.get(w, w) for w in words)


def title_points(title: str, profile: Dict[str, Any]) -> Dict[str, Any]:
    """Score a posting's title against his priority order.

    His own ranking drives this: the first title on the list is
    worth the most and each step down costs a little, so reordering
    the YAML reorders the shortlist without touching the code.

    :param title: The posting's title.
    :param profile: The parsed profile.
    :return: Points and the title that matched, if any.
    :requirement: URS-56.3 - Rank roles by his stated priorities.
    """
    low = _norm_title(title)
    for i, want in enumerate(profile["target_titles"]):
        if _norm_title(want) in low:
            return {
                "points": max(TITLE_TOP - i * TITLE_STEP, TITLE_ALSO),
                "matched": want,
                "band": "priority",
            }
    for want in profile["also_accept"]:
        if _norm_title(want) in low:
            return {"points": TITLE_ALSO, "matched": want,
                    "band": "also accepted"}
    return {"points": 0, "matched": "", "band": "no title match"}


def company_points(
    company: str,
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    """Score the employer against the list he gave.

    :param company: The hiring company.
    :param profile: The parsed profile.
    :return: Points, the matched company and its note.
    :requirement: URS-56.4 - Favour the companies he named.
    """
    low = _norm(company)
    for group, rows in (profile.get("companies") or {}).items():
        for row in rows:
            if _norm(row["name"]) in low or low in _norm(row["name"]):
                tier = row.get("tier", "b")
                return {
                    "points": COMPANY_TIER_POINTS.get(tier, 10),
                    "matched": row["name"],
                    "tier": tier,
                    "group": group,
                    "note": (row.get("note") or "").strip(),
                }
    return {"points": 0, "matched": "", "tier": "",
            "group": "not on his list", "note": ""}


def location_points(
    location: str,
    profile: Dict[str, Any],
) -> Dict[str, Any]:
    """Score where the job is against where he will work.

    Anywhere in India works, remote included. Order matters here:
    a posting reading "Remote, Germany" is a German job, so a
    foreign country is checked before the word remote. His home
    cities score a little above the rest of India, enough to break
    a tie and not enough to beat a better role in another city.

    :param location: The posting's location text.
    :param profile: The parsed profile.
    :return: Points and which band the location fell into.
    :requirement: URS-56.5 - Respect where he can actually work.
    """
    low = _norm(location)
    if not low:
        return {"points": LOCATION_POINTS["unknown"],
                "band": "unknown"}
    locs = profile["locations"]

    in_india = "india" in low
    if not in_india:
        for place in locs.get("overseas_of_interest") or []:
            if _norm(place) in low:
                return {
                    "points": LOCATION_POINTS["overseas_of_interest"],
                    "band": "overseas, he named the company",
                }
        for marker in locs.get("foreign_markers") or []:
            if marker in low:
                return {"points": LOCATION_POINTS["foreign"],
                        "band": "outside India"}

    for place in locs.get("cities") or []:
        if _norm(place) in low:
            return {"points": LOCATION_POINTS["cities"],
                    "band": f"{place}, where he already is"}
    for word in locs.get("remote") or []:
        if word in low:
            return {"points": LOCATION_POINTS["remote"],
                    "band": "remote"}
    for place in locs.get("india_other") or []:
        if _norm(place) in low:
            return {"points": LOCATION_POINTS["india_other"],
                    "band": place}
    if in_india:
        return {"points": LOCATION_POINTS["india_other"],
                "band": "in India"}
    return {"points": LOCATION_POINTS["unknown"],
            "band": "location unclear"}


def domain_points(blob: str, profile: Dict[str, Any]) -> Dict[str, Any]:
    """Score the posting against the domains he has shipped in.

    Each domain counts once however many of its words appear, so a
    posting that says "HMI" nine times does not outrank one that is
    genuinely both automotive and healthcare.

    :param blob: The posting's searchable text.
    :param profile: The parsed profile.
    :return: Points and the domains that hit.
    :requirement: URS-56.6 - Favour work his portfolio already covers.
    """
    hits: List[str] = []
    points = 0
    for name, spec in (profile.get("domains") or {}).items():
        for word in spec["keywords"]:
            if word in blob:
                hits.append(name)
                points += int(spec["weight"])
                break
    return {"points": points, "domains": hits}


def seniority_points(blob: str, profile: Dict[str, Any]) -> Dict[str, Any]:
    """Score seniority, and catch postings asking for the wrong depth.

    A role demanding more years than the profile allows is not a
    disqualification, only a penalty: the stated figure is often a
    wish rather than a filter.

    :param blob: The posting's searchable text.
    :param profile: The parsed profile.
    :return: Points and a note when the years asked for do not fit.
    :requirement: URS-56.7 - Match the level, not just the title.
    """
    spec = profile["seniority"]
    points = 0
    note = ""
    if any(word in blob for word in spec["wanted"]):
        points += 10

    years = [int(n) for n in re.findall(r"(\d{1,2})\s*\+?\s*years", blob)]
    if years:
        low = min(years)
        high = max(years)
        if low > int(spec["max_years_demanded"]):
            points -= 12
            note = f"asks for {low}+ years"
        elif high < int(spec["min_years"]):
            points -= 15
            note = f"only wants {high} years, too junior"
    return {"points": points, "note": note}


def freshness_points(posted: Optional[str]) -> Dict[str, Any]:
    """Score how recently the posting went up.

    A posting with no date is given the benefit of the doubt at
    half marks rather than being pushed down the list, because many
    career pages simply do not publish one.

    :param posted: ISO date the role was posted, if known.
    :return: Points and the age in days.
    :requirement: URS-56.8 - Prefer roles still open.
    """
    age = days_since(posted)
    if age is None:
        return {"points": 5, "age_days": None}
    if age <= FRESH_FULL_DAYS:
        return {"points": 12, "age_days": age}
    if age >= FRESH_DEAD_DAYS:
        return {"points": 0, "age_days": age}
    span = FRESH_DEAD_DAYS - FRESH_FULL_DAYS
    left = (FRESH_DEAD_DAYS - age) / span
    return {"points": round(12 * left), "age_days": age}


def looks_closed(job: Dict[str, Any]) -> str:
    """The phrase saying this posting is shut, or an empty string.

    A live run put roles on a shortlist that had already closed,
    so the words a dead listing uses about itself are worth
    reading. The title is left out: a live role can be called
    "expired stock designer" and a title is too short to carry a
    reliable signal.

    :param job: A posting.
    :return: The phrase found, or "" when it looks open.
    :requirement: URS-56.13 - Keep closed listings off the list.
    """
    status = _norm(job.get("status"))
    for word in CLOSED_STATUS_WORDS:
        if word in status.split():
            return f"status says {word}"

    haystack = _norm(
        f"{status} {job.get('description', '')}"
    )
    for phrase in CLOSED_PHRASES:
        if phrase in haystack:
            return phrase
    return ""


def source_kind(url: Optional[str]) -> str:
    """Say whether a link is the employer's own or a republisher.

    :param url: The posting's link.
    :return: "employer", "aggregator" or "unknown".
    :requirement: URS-56.14 - Prefer the employer's own listing.
    """
    low = str(url or "").lower()
    if not low:
        return "unknown"
    for host in AGGREGATOR_HOSTS:
        if host in low:
            return "aggregator"
    for host in EMPLOYER_HOSTS:
        if host in low:
            return "employer"
    # A company's own domain carries no tell-tale host, so anything
    # left that is not a known republisher is treated as direct.
    return "employer"


def applicants_of(job: Dict[str, Any]) -> Optional[int]:
    """Read the applicant count a posting states, if it states one.

    Most sources publish nothing. LinkedIn and some Indian boards
    do, and the scheduled run copies the number across when it
    sees one. A missing count is None, never zero, so nothing
    downstream can mistake silence for an empty field.

    :param job: A posting.
    :return: The count, or None when the source did not say.
    :requirement: URS-56.15 - Favour roles with few applicants.
    """
    raw = job.get("applicants")
    if raw is None or isinstance(raw, bool):
        return None
    if isinstance(raw, int):
        return raw if raw >= 0 else None
    digits = re.sub(r"[^0-9]", "", str(raw))
    if not digits:
        return None
    count = int(digits)
    # "Over 100 applicants" and "100+" both mean at least a
    # hundred, so read them as the threshold, not below it.
    return count


def apply_first(
    jobs: List[Dict[str, Any]],
    max_age: int = APPLY_FIRST_DAYS,
    max_applicants: int = APPLY_FIRST_APPLICANTS,
) -> Dict[str, Any]:
    """Split a shortlist into what to apply to now and the rest.

    A role qualifies when it was posted inside `max_age` days and
    either states fewer than `max_applicants` applicants or states
    none at all. Undated roles are held back rather than assumed
    fresh: the point of this list is that he can trust it enough to
    apply in the first hours, and an undated aggregator copy is
    exactly what burned him.

    Sorted newest first, because hours matter more than score once
    a role is already a match.

    :param jobs: Scored, unblocked postings.
    :param max_age: Days since posting still counted as fresh.
    :param max_applicants: Applicant count still counted as low.
    :return: The urgent list, the held-back ones, and why.
    :requirement: URS-56.16 - Surface the roles worth applying to today.
    """
    urgent: List[Dict[str, Any]] = []
    rest: List[Dict[str, Any]] = []
    for job in jobs:
        age = job.get("age_days")
        count = job.get("applicants")
        if age is None:
            job["held_back"] = "no posting date given"
        elif age > max_age:
            job["held_back"] = f"posted {age} days ago"
        elif count is not None and count >= max_applicants:
            job["held_back"] = f"{count} applicants already"
        else:
            job["held_back"] = ""
        if job["held_back"]:
            rest.append(job)
        else:
            urgent.append(job)

    urgent.sort(key=lambda j: (j["age_days"], -j["score"]))
    rest.sort(key=lambda j: -j["score"])
    return {
        "apply_first": urgent,
        "rest": rest,
        "max_age_days": max_age,
        "max_applicants": max_applicants,
    }


def disqualified(job: Dict[str, Any], profile: Dict[str, Any]) -> str:
    """Why this posting is not his job, or an empty string.

    Checks the title for the banned words rather than the whole
    description, because a Senior UX Designer posting that happens
    to mention working alongside graphic designers is still his job.

    :param job: A posting.
    :param profile: The parsed profile.
    :return: The reason, or "" when the posting stands.
    :requirement: URS-56.9 - Drop roles that are not his.
    """
    title = _norm(job.get("title"))
    for word in profile["disqualifiers"]:
        if word in title:
            return f"title says '{word}'"
    company = _norm(job.get("company"))
    for blocked in profile.get("exclude_companies") or []:
        if _norm(blocked) in company:
            return f"{blocked} is his current employer"

    # No title on either list means it is not a design role he
    # asked for. Without this a company he rates highly drags its
    # mechanical engineering vacancies onto the shortlist on
    # company and location points alone.
    if not title_points(job.get("title", ""), profile)["points"]:
        return "no title on his list"
    return ""


def score_job(job: Dict[str, Any], profile: Dict[str, Any]) -> Dict[str, Any]:
    """Score one posting and say, in words, how the score was reached.

    The `why` list is the point of this function. A number on its
    own is not reviewable; a number with "Senior UX Designer: +34"
    beside it lets him disagree with the ranking and retune the
    profile.

    :param job: A posting with title, company, location and text.
    :param profile: The parsed profile.
    :return: The posting plus score, reasons and any block reason.
    :requirement: URS-56.3 - Rank roles by his stated priorities.
    """
    out = dict(job)
    block = disqualified(job, profile)
    if block:
        out.update({"score": 0, "blocked": block, "why": [],
                    "key": job_key(job)})
        return out

    blob = _blob(job)
    title = title_points(job.get("title", ""), profile)
    comp = company_points(job.get("company", ""), profile)
    loc = location_points(job.get("location", ""), profile)
    dom = domain_points(blob, profile)
    sen = seniority_points(blob, profile)
    fresh = freshness_points(job.get("posted"))
    kind = source_kind(job.get("url"))
    src = SOURCE_POINTS[kind]
    count = applicants_of(job)

    why: List[str] = []
    if title["points"]:
        why.append(f"{title['matched']} ({title['band']}): "
                   f"+{title['points']}")
    else:
        why.append("no title on his list: +0")
    if comp["points"]:
        why.append(f"{comp['matched']}, a company he named "
                   f"(tier {comp['tier']}): +{comp['points']}")
    if loc["points"]:
        why.append(f"location {loc['band']}: +{loc['points']}")
    if dom["points"]:
        why.append(f"domains {', '.join(dom['domains'])}: "
                   f"+{dom['points']}")
    if sen["points"]:
        sign = "+" if sen["points"] > 0 else ""
        why.append(f"seniority: {sign}{sen['points']}"
                   + (f" ({sen['note']})" if sen["note"] else ""))
    if fresh["points"]:
        age = fresh["age_days"]
        when = f"{age} days old" if age is not None else "no date given"
        why.append(f"freshness, {when}: +{fresh['points']}")
    if src:
        label = ("the employer's own listing" if src > 0
                 else "a republished listing, often stale")
        why.append(f"{label}: {'+' if src > 0 else ''}{src}")
    if count is not None:
        why.append(f"{count} applicants so far")

    total = (title["points"] + comp["points"] + loc["points"]
             + dom["points"] + sen["points"] + fresh["points"]
             + src)

    out.update({
        "key": job_key(job),
        "score": max(total, 0),
        "blocked": "",
        "why": why,
        "domains": dom["domains"],
        "company_note": comp["note"],
        "company_tier": comp["tier"],
        "location_band": loc["band"],
        "age_days": fresh["age_days"],
        "source_kind": kind,
        "applicants": count,
        "closed_phrase": looks_closed(job),
    })
    return out


def _seen_recently(store, key: str, score: int) -> Optional[int]:
    """Days since this posting was last sent, if it was sent lately.

    A posting re-found with a clearly better score (he was shown a
    stale aggregator copy, then the company's own page turned up)
    is allowed through again, because that is new information.

    :param store: The job store.
    :param key: The posting's key.
    :param score: The score it just earned.
    :return: Age in days when it should be held back, else None.
    :requirement: URS-56.1 - Remember which roles were already sent.
    """
    row = store.table("seen").get(key)
    if not row:
        return None
    age = days_since(row.get("date"))
    if age is None or age > REPEAT_AFTER_DAYS:
        return None
    if score >= int(row.get("score", 0)) + 15:
        return None
    return age


def shortlist(
    store,
    found: List[Dict[str, Any]],
    limit: int = DAILY_SHORTLIST,
    include_seen: bool = False,
    max_age: int = APPLY_FIRST_DAYS,
    max_applicants: int = APPLY_FIRST_APPLICANTS,
) -> Dict[str, Any]:
    """Turn a morning's findings into the list he should act on.

    Scores everything, drops what is not his job, hides what he was
    shown in the last three weeks, and returns the best few. The
    ones that did not make it come back too, so the brief can say
    what was considered rather than quietly dropping it.

    :param store: The job store.
    :param found: Postings the run found, as plain dicts.
    :param limit: How many to put in front of him.
    :param include_seen: Keep roles already sent, for a catch-up.
    :param max_age: Days old a role may be and still be urgent.
    :param max_applicants: Applicants a role may have and be urgent.
    :return: The shortlist plus everything filtered out and why.
    :requirement: URS-56.10 - Produce a daily shortlist he can act on.
    """
    profile = load_profile()
    scored = [score_job(j, profile) for j in found]

    blocked = [j for j in scored if j["blocked"]]
    open_roles = [j for j in scored if not j["blocked"]]

    # A role that says of itself that it is shut never reaches the
    # shortlist, however well it scores. It is reported separately
    # so he can see it was found and ruled out, not missed.
    shut = [j for j in open_roles if j["closed_phrase"]]
    live = [j for j in open_roles if not j["closed_phrase"]]

    weak = [j for j in live if j["score"] < MIN_SCORE]
    strong = [j for j in live if j["score"] >= MIN_SCORE]

    repeats: List[Dict[str, Any]] = []
    fresh: List[Dict[str, Any]] = []
    for job in strong:
        age = None if include_seen else _seen_recently(
            store, job["key"], job["score"]
        )
        if age is None:
            fresh.append(job)
        else:
            job["seen_days_ago"] = age
            repeats.append(job)

    fresh.sort(key=lambda j: (-j["score"], _norm(j.get("company"))))
    picked = fresh[:limit]
    split = apply_first(picked, max_age, max_applicants)

    return {
        "date": today(),
        "found": len(found),
        "shortlist": picked,
        "apply_first": split["apply_first"],
        "apply_later": split["rest"],
        "apply_first_rule": {
            "max_age_days": split["max_age_days"],
            "max_applicants": split["max_applicants"],
        },
        "also_matched": fresh[limit:],
        "already_sent": repeats,
        "below_threshold": sorted(
            weak, key=lambda j: -j["score"]
        ),
        "closed": shut,
        "not_his_job": blocked,
        "min_score": MIN_SCORE,
    }


def record_sent(store, jobs: List[Dict[str, Any]]) -> int:
    """Mark a shortlist as sent, so tomorrow does not repeat it.

    :param store: The job store.
    :param jobs: The postings that went into the email.
    :return: How many rows were written.
    :requirement: URS-56.1 - Remember which roles were already sent.
    """
    seen = store.table("seen")
    for job in jobs:
        seen[job["key"]] = {
            "date": today(),
            "title": job.get("title", ""),
            "company": job.get("company", ""),
            "url": job.get("url", ""),
            "score": int(job.get("score", 0)),
            # Kept so the dashboard can show the urgency without
            # re-scoring, and so a later run can tell how old a
            # role already was when it was first sent.
            "posted": job.get("posted") or "",
            "age_days": job.get("age_days"),
            "applicants": job.get("applicants"),
            "source_kind": job.get("source_kind", "unknown"),
            "urgent": not job.get("held_back", ""),
            "held_back": job.get("held_back", ""),
        }
    store.table("shortlists")[today()] = [
        j["key"] for j in jobs
    ]
    store.save()
    return len(jobs)


def log_application(
    store,
    company: str,
    title: str,
    url: str = "",
    status: str = "applied",
    note: str = "",
) -> Dict[str, Any]:
    """Record that he applied, so the brief can chase it.

    :param store: The job store.
    :param company: Who he applied to.
    :param title: The role.
    :param url: The posting, when known.
    :param status: applied, interviewing, offer, rejected, withdrawn.
    :param note: Anything worth remembering.
    :return: The stored row.
    :requirement: URS-56.11 - Track what he applied to.
    """
    row = {
        "date": today(),
        "company": company,
        "title": title,
        "url": url,
        "status": status,
        "note": note,
    }
    store.log("applied").append(row)
    store.save()
    return row


def open_applications(store, stale_after: int = 10) -> List[Dict[str, Any]]:
    """Applications with no answer yet, oldest first.

    :param store: The job store.
    :param stale_after: Days after which it is worth a nudge.
    :return: Open applications, each with its age and a chase flag.
    :requirement: URS-56.11 - Track what he applied to.
    """
    out = []
    for row in store.log("applied"):
        if row.get("status") in ("rejected", "withdrawn", "offer"):
            continue
        age = days_since(row.get("date"))
        item = dict(row)
        item["age_days"] = age
        item["worth_chasing"] = age is not None and age >= stale_after
        out.append(item)
    out.sort(key=lambda r: -(r["age_days"] or 0))
    return out


def search_brief() -> Dict[str, Any]:
    """What the morning run should go and search for.

    Handing the run a built query list rather than letting it invent
    one each day is what keeps the results comparable night to night.

    :return: Companies, titles, sources and ready-made queries.
    :requirement: URS-56.12 - Give the run a fixed search brief.
    """
    profile = load_profile()
    companies = []
    for group, rows in profile["companies"].items():
        for row in rows:
            companies.append({
                "name": row["name"], "tier": row.get("tier", "b"),
                "group": group, "note": (row.get("note") or "").strip(),
            })
    companies.sort(key=lambda c: (c["tier"], c["name"]))

    titles = profile["target_titles"]
    locs = profile["locations"]
    # His four cities, as one OR clause every query can reuse.
    where = " OR ".join(["Bangalore", "Hyderabad", "Chennai",
                         "Kochi", "remote India"])
    queries = [
        f'"{titles[0]}" {where}',
        f'"{titles[1]}" India automotive OR HMI {where}',
        f'"{titles[2]}" infotainment OR cockpit India',
        f'"{titles[7]}" OR "UX Designer" LIMS OR clinical India',
        f'site:naukri.com "UX Designer" senior OR lead {where}',
        f'site:in.indeed.com "Lead UX Designer" {where}',
        f'"remote" "UX Designer" India senior OR lead',
    ]
    return {
        "date": today(),
        "candidate": profile["candidate"]["name"],
        "confidential": profile["candidate"].get("confidential", True),
        "titles": titles,
        "also_accept": profile["also_accept"],
        "companies": companies,
        "company_count": len(companies),
        "locations": profile["locations"],
        "sources": profile["sources"],
        "queries": queries,
        "linkedin": profile["linkedin"],
        "exclude_companies": profile.get("exclude_companies") or [],
        "shortlist_size": DAILY_SHORTLIST,
        "min_score": MIN_SCORE,
    }


def _read_found(path: str) -> List[Dict[str, Any]]:
    """Load the run's findings from a JSON file or stdin."""
    text = (sys.stdin.read() if path == "-"
            else Path(path).read_text(encoding="utf-8"))
    data = json.loads(text)
    if isinstance(data, dict):
        data = data.get("jobs") or data.get("found") or []
    if not isinstance(data, list):
        raise ValueError("expected a JSON list of postings")
    return data


def cmd_brief(args) -> None:
    """Print the search brief for the morning run."""
    print(json.dumps(search_brief(), indent=2))


def cmd_rank(args) -> None:
    """Score findings and print the shortlist."""
    store = open_store()
    found = _read_found(args.file)
    result = shortlist(store, found, args.limit,
                       args.include_seen, args.max_age,
                       args.max_applicants)
    if args.send:
        record_sent(store, result["shortlist"])
        result["recorded_as_sent"] = len(result["shortlist"])
    print(json.dumps(result, indent=2))


def cmd_applied(args) -> None:
    """Record an application."""
    store = open_store()
    row = log_application(store, args.company, args.title,
                          args.url, args.status, args.note)
    print(json.dumps(row, indent=2))


def cmd_status(args) -> None:
    """Print open applications and the state of the search."""
    store = open_store()
    print(json.dumps({
        "date": today(),
        "open_applications": open_applications(store),
        "roles_sent_total": len(store.table("seen")),
        "applications_total": len(store.log("applied")),
    }, indent=2))


def build_parser() -> argparse.ArgumentParser:
    """Build the command line."""
    parser = argparse.ArgumentParser(
        prog="jobs-agent",
        description="Job matcher, driven by profile.yaml.",
    )
    subs = parser.add_subparsers(dest="cmd", required=True)

    subs.add_parser("brief", help="what to search for today")

    rank = subs.add_parser("rank", help="score findings, pick the best")
    rank.add_argument("-f", "--file", default="-",
                      help="JSON file of postings, or - for stdin")
    rank.add_argument("-n", "--limit", type=int,
                      default=DAILY_SHORTLIST)
    rank.add_argument("--send", action="store_true",
                      help="mark the shortlist as sent")
    rank.add_argument("--include-seen", action="store_true",
                      help="keep roles already sent")
    rank.add_argument("--max-age", type=int,
                      default=APPLY_FIRST_DAYS,
                      help="days old a role may be and still "
                           "count as worth applying to today")
    rank.add_argument("--max-applicants", type=int,
                      default=APPLY_FIRST_APPLICANTS,
                      help="applicants a role may have and still "
                           "count as worth applying to today")

    app = subs.add_parser("applied", help="log an application")
    app.add_argument("company")
    app.add_argument("title")
    app.add_argument("--url", default="")
    app.add_argument("--status", default="applied")
    app.add_argument("--note", default="")

    subs.add_parser("status", help="open applications")
    return parser


def main() -> None:
    """Entry point."""
    args = build_parser().parse_args()
    {
        "brief": cmd_brief,
        "rank": cmd_rank,
        "applied": cmd_applied,
        "status": cmd_status,
    }[args.cmd](args)


if __name__ == "__main__":
    main()
