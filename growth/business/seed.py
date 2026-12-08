"""Load the scored LinkedIn ICP files into the business store.

Run once to bootstrap, and again whenever the CSVs change. It is
safe to re-run: upsert never overwrites work already done.
"""

from __future__ import annotations

import csv
import sys
from pathlib import Path
from typing import Dict, Iterable, Optional

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from core.scoring import contact_score  # noqa: E402
from core.store import Store, slug, today  # noqa: E402

INTAKE = Path(__file__).resolve().parents[2] / "_intake"

SOCAL_WORDS = {
    "san diego": "san diego",
    "carlsbad": "san diego",
    "la jolla": "san diego",
    "los angeles": "los angeles / ventura / orange county",
    "thousand oaks": "los angeles / ventura / orange county",
    "irvine": "orange county",
    "orange county": "orange county",
}

DEFAULT = {
    "accounts": {},
    "contacts": {},
    "touches": [],
    "research": [],
    "revenue": [],
    "meta": {},
}


def open_store() -> Store:
    """Open the business store, creating it on first use."""
    return Store("business", DEFAULT)


def _rows(path: Path) -> Iterable[Dict[str, str]]:
    if not path.exists():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        yield from csv.DictReader(handle)


def _region(row: Dict[str, str]) -> str:
    declared = (row.get("Region") or "").strip().lower()
    if declared:
        return declared
    return "unknown"


def _source_tier(path: Path, row: Dict[str, str]) -> str:
    if row.get("Tier"):
        return f"tier{row['Tier']}"
    name = path.stem
    return name.replace("icp_", "")


def ingest_file(store: Store, path: Path) -> Dict[str, int]:
    """Pull one ICP CSV into accounts and contacts."""
    added_a = added_c = 0
    for row in _rows(path):
        company = (row.get("Company") or "").strip()
        person = (row.get("Name") or "").strip()
        if not company or not person:
            continue
        acct_id = slug(company)
        region = _region(row)
        account = store.upsert("accounts", {
            "id": acct_id,
            "name": company,
            "region": region,
            "size": "unknown",
            "stage": "unknown",
            "source": _source_tier(path, row),
            "signals": [],
            "contacts": [],
            "notes": [],
            "pipeline": {
                "stage": "identified", "service": None, "value": 0,
                "next_step": None, "next_step_due": None,
            },
            "last_touch": None,
        })
        if account.get("first_seen") == today():
            added_a += 1

        contact_id = slug(f"{person}-{company}")
        contact = {
            "id": contact_id,
            "name": person,
            "title": (row.get("Title") or "").strip().strip('"'),
            "company_id": acct_id,
            "company": company,
            "linkedin": (row.get("URL") or "").strip(),
            "connected_on": (row.get("Connected") or "").strip(),
            "list_score": int(row.get("Score") or 0),
            "last_touch": None,
            "status": "not_contacted",
        }
        contact["score"] = contact_score(contact)
        stored = store.upsert("contacts", contact)
        if stored.get("first_seen") == today():
            added_c += 1
        if contact_id not in account["contacts"]:
            account["contacts"].append(contact_id)
    return {"accounts": added_a, "contacts": added_c}


def attach_contact_records(store: Store) -> None:
    """Denormalise contacts onto accounts so scoring can see them."""
    contacts = store.table("contacts")
    for account in store.table("accounts").values():
        account["contact_records"] = [
            {
                "id": cid,
                "name": contacts[cid]["name"],
                "title": contacts[cid].get("title"),
                "score": contacts[cid].get("score", 0),
                "linkedin": contacts[cid].get("linkedin"),
            }
            for cid in account.get("contacts", [])
            if cid in contacts
        ]
        account["contact_records"].sort(
            key=lambda c: c["score"], reverse=True
        )


def infer_regions(store: Store) -> int:
    """Fill in region for accounts whose city shows in the name or
    in an existing note. Conservative: leaves 'unknown' alone."""
    hits = 0
    for account in store.table("accounts").values():
        if account.get("region") not in (None, "", "unknown"):
            continue
        haystack = " ".join([
            account.get("name", ""),
            " ".join(account.get("notes", [])),
        ]).lower()
        for word, region in SOCAL_WORDS.items():
            if word in haystack:
                account["region"] = region
                hits += 1
                break
    return hits


def main() -> None:
    """Bootstrap the business store from the intake CSVs."""
    store = open_store()
    totals = {"accounts": 0, "contacts": 0}
    for path in sorted(INTAKE.glob("icp_*.csv")):
        counts = ingest_file(store, path)
        totals["accounts"] += counts["accounts"]
        totals["contacts"] += counts["contacts"]
        print(f"  {path.name}: +{counts['accounts']} accounts, "
              f"+{counts['contacts']} contacts")
    infer_regions(store)
    attach_contact_records(store)
    store.save()
    print(f"\nStore: {store.path}")
    print(f"Total accounts: {len(store.table('accounts'))}")
    print(f"Total contacts: {len(store.table('contacts'))}")
    print(f"New this run: {totals}")


if __name__ == "__main__":
    main()
