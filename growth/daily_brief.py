"""Entry point for the 6am run.

    python growth/daily_brief.py collect   -> all state as JSON
    python growth/daily_brief.py render    -> write the baseline brief

`collect` is what the morning agent reads before it does any
research. `render` writes a complete brief from state alone, so a
failed agent run still leaves something useful on disk.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "business"))

from core.brief import render  # noqa: E402
from core.store import BRIEF_DIR, today  # noqa: E402


def _run(script: Path, *args: str) -> Dict[str, Any]:
    """Run one agent's brief command and parse its JSON."""
    result = subprocess.run(
        [sys.executable, str(script), "brief", *args],
        capture_output=True, text=True,
    )
    if result.returncode != 0:
        raise SystemExit(
            f"{script.name} failed:\n{result.stderr.strip()}"
        )
    return json.loads(result.stdout)


def gather() -> Dict[str, Any]:
    """Collect both agents plus today's content plan."""
    business = _run(ROOT / "business" / "agent.py", "--limit", "8")

    from content import plan_posts  # noqa: E402
    from seed import open_store  # noqa: E402

    store = open_store()
    hot = [
        {"size": row.get("size"), "stage": row.get("stage")}
        for row in business.get("hot", [])
    ]
    content = plan_posts(store, 10, hot_accounts=hot)

    movie = _run(ROOT / "movie" / "agent.py", "--limit", "12")
    return {"date": today(), "business": business,
            "content": content, "movie": movie}


def log_drafts(day: str | None = None) -> Dict[str, Any]:
    """Log the posts the morning run wrote into the brief.

    Runs after the brief is written, so the 21-day no-repeat rule
    counts what the agent drafted and not only what Sree published
    by hand. Safe to run more than once a day.

    :param day: ISO date to log. Defaults to today.
    :return: The logging summary from content.log_drafted_posts.
    :requirement: URS-54.6 - Log what the morning run drafted.
    """
    sys.path.insert(0, str(ROOT / "business"))
    from content import log_drafted_posts  # noqa: E402
    from seed import open_store  # noqa: E402

    store = open_store()
    return log_drafted_posts(store, day)


def main() -> None:
    """Entry point."""
    parser = argparse.ArgumentParser(prog="daily-brief")
    parser.add_argument("--force", action="store_true",
                        help="Overwrite today's brief even if the "
                             "file on disk is richer than the "
                             "baseline.")
    parser.add_argument("--day", default="",
                        help="ISO date to log drafts for. Defaults "
                             "to today. Only used by log-drafts.")
    parser.add_argument("mode",
                        choices=["collect", "render", "log-drafts"],
                        nargs="?", default="collect")
    args = parser.parse_args()

    # Logging drafts reads the brief on disk, not state, so it does
    # not need the collect pass.
    if args.mode == "log-drafts":
        print(json.dumps(log_drafts(args.day or None), indent=2))
        return

    data = gather()
    if args.mode == "collect":
        print(json.dumps(data, indent=2, default=str))
        return

    BRIEF_DIR.mkdir(parents=True, exist_ok=True)
    text = render(data["business"], data["content"], data["movie"],
                  data["date"])
    path = BRIEF_DIR / f"{data['date']}.md"

    # The baseline is a floor, never a replacement. The morning run
    # writes a far richer brief over this file - research, the ten
    # written posts, outreach drafts - and none of that can be
    # regenerated from state. So refuse to shrink today's brief.
    # Pass --force only when you mean to throw that away.
    if path.exists() and not args.force:
        existing = path.read_text(encoding="utf-8")
        if len(existing) > len(text):
            print(
                f"Refusing to overwrite {path}.\n"
                f"  on disk:  {len(existing):,} bytes\n"
                f"  baseline: {len(text):,} bytes\n"
                "The file on disk is richer, so it is probably the "
                "morning run's brief. Use --force to replace it."
            )
            return

    path.write_text(text, encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
