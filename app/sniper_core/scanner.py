"""Optional deal scanner: checks every classic limited for cheap / under-RAP deals."""

from __future__ import annotations

import time

from . import storage
from .config import Item
from .constants import DETAILS_BATCH
from .logbus import log


class ScannerMixin:
    def scanner_active(self) -> bool:
        sc = self.cfg["scanner"]
        return sc["enabled"] and self.scan_buys < sc["max_buys"]

    def scanner_text(self) -> str:
        sc = self.cfg["scanner"]
        rules = []
        if sc["cheap"]["enabled"]:
            rules.append(f"anything at or under R${sc['cheap']['max_price']}")
        if sc["rap"]["enabled"]:
            rules.append(f"at or under {sc['rap']['max_rap_ratio']:.0%} of RAP (RAP at least R${sc['rap']['min_rap']})")
        extra = f", {len(sc['blacklist_keywords'])} blacklisted keyword(s)" if sc["blacklist_keywords"] else ""
        return (f"Scanner: {' or '.join(rules)}; max R${sc['max_price_per_item']} each, "
                f"up to {sc['max_buys'] - self.scan_buys} buy(s){extra}")

    def start_scan(self) -> None:
        """Queue every classic limited for checking. The queue is worked off one
        batch per poll (see scan_step) so a scan never bursts requests."""
        sc = self.cfg["scanner"]
        self.last_scan = time.monotonic()
        self.load_rolimons()
        if not self.roli:
            log("Scanner: no Rolimons data yet, skipping this scan")
            return
        watched = {it.asset_id for it in self.items}
        past = storage.past_purchases(self.user_id)
        self.scan_queue = [i for i, r in self.roli.items()
                           if i not in watched and i not in self.scan_bought and sum(past.get(i, (0, 0))) == 0
                           and not any(k in r["name"].lower() for k in sc["blacklist_keywords"])]
        self.scan_total = len(self.scan_queue)
        self.scan_checked = self.scan_deals = 0

    def scan_step(self) -> None:
        """Check the next batch (up to 120 items) and buy any deals in it."""
        sc = self.cfg["scanner"]
        chunk = self.scan_queue[:DETAILS_BATCH]
        resp = self._details_post({"items": [{"itemType": "Asset", "id": i} for i in chunk]})
        resp.raise_for_status()
        # only drop the batch once it succeeded, so a rate limit just retries it
        del self.scan_queue[:DETAILS_BATCH]
        prices: dict[int, tuple] = {}
        for d in resp.json().get("data", []):
            prices[int(d["id"])] = (d.get("lowestResalePrice") or d.get("lowestPrice"),
                                    d.get("collectibleItemId"), d.get("name"))
        self.scan_checked += len(prices)

        deals = []
        for aid, (price, cid, name) in prices.items():
            if not price or not cid:
                continue
            r = self.roli.get(aid, {})
            if sc["skip_projected"] and r.get("projected"):
                continue
            limit = None
            if sc["cheap"]["enabled"] and price <= sc["cheap"]["max_price"]:
                limit = sc["cheap"]["max_price"]
            rap = r.get("rap")
            if sc["rap"]["enabled"] and rap and rap >= sc["rap"]["min_rap"]:
                rap_limit = int(rap * sc["rap"]["max_rap_ratio"])
                if price <= rap_limit:
                    limit = max(limit or 0, rap_limit)
            if limit is None:
                continue
            limit = min(limit, sc["max_price_per_item"])
            if price > limit:
                continue
            deals.append((price / rap if rap else 1.0, price, aid, cid, name or r.get("name", "?"), limit))

        deals.sort()
        self.scan_deals += len(deals)
        if not self.scan_queue:
            log(f"Scanner: full scan done, checked {self.scan_checked} limiteds, {self.scan_deals} deal(s)")
        for _, price, aid, cid, name, limit in deals:
            if not self.scanner_active() or self.spent >= self.cfg["max_total_spend"]:
                break
            max_owned = self.cfg.get("max_owned", 0)
            if max_owned and self.owned_count(aid) >= max_owned:
                self.scan_bought.add(aid)  # treat as done for this run
                continue
            it = Item(asset_id=aid, max_price=limit, max_rap_ratio=None, max_quantity=1,
                      name=name, collectible_id=cid, rap=self.roli.get(aid, {}).get("rap"))
            self.try_buy(it, limit, price)
            if it.bought:
                self.scan_buys += 1
                self.scan_bought.add(aid)
