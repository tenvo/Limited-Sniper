"""purchases.log: one JSON line per purchase attempt. It's how the sniper
remembers what it already bought, so a restart never buys twice."""

from __future__ import annotations

import json
from datetime import datetime

from .constants import DATA_DIR

LOG_FILE = DATA_DIR / "purchases.log"


def read_events() -> list[dict]:
    if not LOG_FILE.exists():
        return []
    out = []
    with LOG_FILE.open(encoding="utf-8") as f:
        for line in f:
            try:
                ev = json.loads(line)
            except ValueError:
                continue
            if isinstance(ev, dict):
                out.append(ev)
    return out


def past_purchases(user_id: int | None = None) -> dict[int, tuple[int, int]]:
    """asset_id -> (successful purchases, unclear purchases) from purchases.log.

    Entries from other accounts are ignored; old entries without a user_id
    count for every account (the safe choice)."""
    counts: dict[int, list[int]] = {}
    for ev in read_events():
        kind = ev.get("type")
        if user_id is not None and ev.get("user_id") not in (None, user_id):
            continue
        if kind in ("purchase", "purchase_unknown"):
            c = counts.setdefault(int(ev["asset_id"]), [0, 0])
            c[0 if kind == "purchase" else 1] += 1
    return {k: (v[0], v[1]) for k, v in counts.items()}


def recent_purchases(user_id: int | None, n: int = 5) -> list[dict]:
    out = [ev for ev in read_events()
           if ev.get("type") == "purchase" and (user_id is None or ev.get("user_id") in (None, user_id))]
    return out[-n:]


def log_event(event: dict) -> None:
    event = {"time": datetime.now().isoformat(timespec="seconds"), **event}
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)  # data/ may not exist on a fresh clone
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event) + "\n")
