"""Durable JSON state for the growth agents.

Every agent run is a fresh process with no memory, so all memory
lives here: accounts, contacts, signals, touches, festivals,
submissions and revenue. Writes are atomic so a crashed run can
never leave half a file behind.
"""

from __future__ import annotations

import json
import os
import re
import socket
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

GROWTH_ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = GROWTH_ROOT / "state"
BRIEF_DIR = GROWTH_ROOT / "briefs"

# The dashboard the morning run starts. Keep in step with
# growth/start_dashboard.ps1, which binds the same port.
DASHBOARD_PORT = 8513
DASHBOARD_URL = f"http://localhost:{DASHBOARD_PORT}/"


def lan_dashboard_url() -> str:
    """The dashboard's address on the local network, or "".

    The brief is read on a phone as often as on the machine that
    wrote it, and a localhost link is dead everywhere but here. The
    dashboard binds every interface, so the same app answers on this
    machine's LAN address.

    Finds the address by opening a UDP socket toward a public IP and
    reading back which interface the kernel chose. No packet leaves
    the machine and no name is looked up, so this works offline and
    costs nothing.

    :return: A LAN URL, or an empty string if there is no route out.
    :requirement: URS-54.8 - Reach the dashboard from the brief.
    """
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        sock.connect(("8.8.8.8", 80))
        host = sock.getsockname()[0]
    except OSError:
        return ""
    finally:
        sock.close()
    if not host or host.startswith("127."):
        return ""
    return f"http://{host}:{DASHBOARD_PORT}/"


def today() -> str:
    """Return today's date as an ISO date string."""
    return date.today().isoformat()


def now_utc() -> str:
    """Return the current UTC moment as an ISO-8601 string."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def days_since(iso: Optional[str]) -> Optional[int]:
    """Whole days between an ISO date/datetime and today."""
    if not iso:
        return None
    try:
        stamp = datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except ValueError:
        return None
    then = stamp.date() if stamp.tzinfo is None else stamp.date()
    return (date.today() - then).days


def days_until(iso: Optional[str]) -> Optional[int]:
    """Whole days from today until an ISO date. Negative if past."""
    if not iso:
        return None
    try:
        then = date.fromisoformat(iso[:10])
    except ValueError:
        return None
    return (then - date.today()).days


def slug(text: str) -> str:
    """Stable lowercase identifier for a name."""
    text = (text or "").strip().lower()
    text = re.sub(r"[^a-z0-9]+", "-", text)
    return re.sub(r"-{2,}", "-", text).strip("-")[:70]


class Store:
    """A single JSON document on disk, loaded and saved whole."""

    def __init__(self, name: str, default: Dict[str, Any]) -> None:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        self.path = STATE_DIR / f"{name}.json"
        self.name = name
        self._default = default
        self.data: Dict[str, Any] = self._load()

    def _load(self) -> Dict[str, Any]:
        if not self.path.exists():
            seed = json.loads(json.dumps(self._default))
            seed.setdefault("meta", {})
            seed["meta"]["created"] = now_utc()
            return seed
        with self.path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
        for key, value in self._default.items():
            data.setdefault(key, json.loads(json.dumps(value)))
        return data

    def save(self) -> Path:
        """Write state atomically: temp file, then replace."""
        self.data.setdefault("meta", {})
        self.data["meta"]["updated"] = now_utc()
        self.data["meta"]["store"] = self.name
        fd, tmp = tempfile.mkstemp(
            dir=str(STATE_DIR), prefix=f".{self.name}-", suffix=".json"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                json.dump(self.data, handle, indent=2, ensure_ascii=True)
            os.replace(tmp, self.path)
        except BaseException:
            Path(tmp).unlink(missing_ok=True)
            raise
        return self.path

    # -- collection helpers ------------------------------------------

    def table(self, key: str) -> Dict[str, Any]:
        """Return a dict-keyed collection, creating it if absent."""
        return self.data.setdefault(key, {})

    def log(self, key: str) -> List[Any]:
        """Return an append-only list, creating it if absent."""
        return self.data.setdefault(key, [])

    def upsert(
        self, key: str, record: Dict[str, Any], id_field: str = "id"
    ) -> Dict[str, Any]:
        """Insert or merge a record by id. Existing values win only
        where the incoming value is empty, so a re-seed never wipes
        work done by hand or by a previous run."""
        coll = self.table(key)
        rid = record[id_field]
        existing = coll.get(rid)
        if existing is None:
            record.setdefault("first_seen", today())
            coll[rid] = record
            return record
        for field, value in record.items():
            if value in (None, "", [], {}):
                continue
            if field in existing and existing[field] not in (
                None, "", [], {},
            ):
                continue
            existing[field] = value
        return existing

    def append_unique(
        self, key: str, record: Dict[str, Any], on: List[str]
    ) -> bool:
        """Append to a log unless an entry already matches on `on`."""
        entries = self.log(key)
        for entry in entries:
            if all(entry.get(f) == record.get(f) for f in on):
                return False
        entries.append(record)
        return True
