"""The sniper itself: login, price checks, buying rules and the main loop.

Safety:
  * dry_run is ON until you turn it off
  * hard cap on total Robux spent per run (max_total_spend)
  * optional Robux floor you never go below (keep_min_balance)
  * live mode needs you to type BUY before anything can be bought
  * purchases.log remembers what was bought, so a restart never re-buys
  * an unclear purchase result stops the sniper instead of risking a double buy
  * price checks can run without your cookie (check_without_cookie); the
    cookie is only used to buy, and never goes through proxies
"""

from __future__ import annotations

import queue
import statistics
import time
import uuid

import requests

from . import api, market, storage
from .alerts import AlertsMixin
from .config import Item
from .constants import (AUTH_USER, CATALOG_DETAILS, COLORS, CURRENCY, DETAILS_BATCH, INVENTORY_ITEM,
                        MARKETPLACE_ITEM_DETAILS, MISSED_NOTICE_SECONDS, NET_DOWN_ALERT_SECONDS,
                        PROXY_DEFAULTS, PURCHASE_ITEM, PURCHASE_RESALE, RAP_REFRESH_SECONDS,
                        RATE_LIMIT_NOTICE_SECONDS, RESALE_DATA, RESELLERS, ROLIMONS_REFRESH_SECONDS,
                        SLEEP_STEP)
from .errors import RateLimited, StopSniper
from .logbus import log
from .remote import RemoteMixin
from .scanner import ScannerMixin


class Sniper(AlertsMixin, ScannerMixin, RemoteMixin):
    def __init__(self, client: api.RobloxClient, cfg: dict, checker: api.Checker | None = None,
                 confirm=None):
        """confirm: optional fn(summary_lines) -> bool used instead of the
        terminal "type BUY" prompt (the GUI shows a dialog)."""
        self.c = client
        self.cfg = cfg
        if checker is None and cfg.get("check_without_cookie", False):
            px = cfg.get("proxies", PROXY_DEFAULTS)
            checker = api.Checker(px["list"] if px.get("enabled") else None)
        self.checker = checker
        self.confirm = confirm
        self.items: list[Item] = cfg["items"]
        self.spent = 0
        self.user_id = 0
        self.username = "?"
        self.balance = 0
        self.last_rap_refresh = 0.0
        # notification state
        self.started = False
        self.finish_reason = "stopped"
        self.checks = 0
        self.rate_limits = 0
        self.last_lowest: dict[int, int | None] = {}
        self.started_at = time.monotonic()
        self.last_heartbeat = time.monotonic()
        self.last_rl_notice = -1e9
        self.missed_notice: dict[int, float] = {}
        self.net_down_since: float | None = None
        self.net_down_notified = False
        # Rolimons + scanner state
        self.roli: dict[int, dict] = {}
        self.roli_loaded_at = -1e9
        self.last_scan = -1e9
        self.scan_buys = 0
        self.scan_bought: set[int] = set()
        self.scan_queue: list[int] = []
        self.scan_total = 0
        self.scan_checked = 0
        self.scan_deals = 0
        # remote control (Discord bot / GUI)
        self.commands: queue.Queue = queue.Queue()
        self.paused = False
        self.stop_requested = False
        self.stop_reason = "stopped"
        self.removed_ids: set[int] = set()

    def event(self, ev: dict) -> None:
        storage.log_event({"user_id": self.user_id, **ev})

    # ---- setup ----------------------------------------------------------
    def login(self) -> None:
        me = self.c.get_json(AUTH_USER)
        self.user_id, self.username = me["id"], me.get("name", "?")
        self.refresh_balance()
        log(f"Logged in as {self.username} ({self.user_id}), balance R${self.balance}")
        if self.checker is not None:
            px = self.cfg.get("proxies", {})
            via = f" through {len(px['list'])} proxies" if px.get("enabled") else ""
            log(f"Price checks run without your cookie{via}.")
        else:
            log("Price checks use your cookie (logged-in rate limit).")

    def refresh_balance(self) -> None:
        self.balance = self.c.get_json(CURRENCY.format(uid=self.user_id))["robux"]

    def _details_post(self, body: dict) -> requests.Response:
        if self.checker is not None:
            return self.checker.post_json(CATALOG_DETAILS, body)
        return self.c.post_json(CATALOG_DETAILS, body)

    def fetch_details(self, items: list[Item]) -> dict[int, dict]:
        out: dict[int, dict] = {}
        for i in range(0, len(items), DETAILS_BATCH):
            chunk = items[i:i + DETAILS_BATCH]
            resp = self._details_post({"items": [{"itemType": "Asset", "id": it.asset_id} for it in chunk]})
            resp.raise_for_status()
            for d in resp.json().get("data", []):
                out[int(d["id"])] = d
        return out

    def owned_count(self, asset_id: int) -> int:
        total, cursor = 0, ""
        for _ in range(20):
            params = {"limit": 100}
            if cursor:
                params["cursor"] = cursor
            data = self.c.get_json(INVENTORY_ITEM.format(uid=self.user_id, aid=asset_id), params=params)
            total += len(data.get("data", []))
            cursor = data.get("nextPageCursor")
            if not cursor:
                break
        return total

    def owned_limit(self, it: Item) -> int:
        return it.max_owned or self.cfg.get("max_owned", 0)

    def resolve_items(self) -> None:
        details = self.fetch_details(self.items)
        past = storage.past_purchases(self.user_id)
        keep = []
        for it in self.items:
            if self.resolve_one(it, details.get(it.asset_id), past):
                keep.append(it)
        self.items = keep
        log(f"Watching {len(self.items)} item(s)")

    def resolve_one(self, it: Item, d: dict | None, past: dict) -> bool:
        """Fill in an item's details; False if it shouldn't be watched."""
        if not d:
            log(f"Asset {it.asset_id}: not found, skipping")
            return False
        it.name = d.get("name", "?")
        it.collectible_id = d.get("collectibleItemId")
        if it.mode == "resale" and not it.collectible_id:
            log(f"{it.name} ({it.asset_id}): not a resellable limited, skipping")
            return False
        done, unknown = past.get(it.asset_id, (0, 0))
        it.bought = done + unknown
        if unknown:
            log(f"{it.name}: purchases.log has {unknown} purchase(s) with an unclear result. "
                f"Check your inventory; if it wasn't bought, delete that line from purchases.log.")
        if it.bought >= it.max_quantity:
            log(f"{it.name}: already bought {it.bought} of {it.max_quantity} (from purchases.log), skipping")
            return False
        limit = self.owned_limit(it)
        if limit:
            try:
                it.owned = self.owned_count(it.asset_id)
            except (requests.RequestException, ValueError) as e:
                log(f"{it.name}: couldn't count owned copies ({e}); not buying it to be safe")
                return False
            if it.owned >= limit:
                log(f"{it.name}: you already own {it.owned} (limit {limit}), skipping")
                return False
        return True

    def load_rolimons(self) -> None:
        if time.monotonic() - self.roli_loaded_at < ROLIMONS_REFRESH_SECONDS:
            return
        self.roli_loaded_at = time.monotonic()
        try:
            self.roli = market.fetch_rolimons()
        except (requests.RequestException, ValueError, LookupError, TypeError) as e:
            log(f"Couldn't load Rolimons data ({e}); keeping what I had ({len(self.roli)} items)")

    def refresh_rap(self) -> None:
        use_roli = self.cfg["rap_source"] == "rolimons"
        resale = [it for it in self.items if it.mode == "resale"]
        if (use_roli and resale) or self.cfg["scanner"]["enabled"]:
            self.load_rolimons()
        for it in resale:
            r = self.roli.get(it.asset_id) if use_roli else None
            if r and r["rap"]:
                it.rap, it.projected = r["rap"], r["projected"]
                flag = " [PROJECTED]" if it.projected else ""
                value = f", value {r['value']}" if r["value"] else ""
                log(f"{it.name}: RAP {it.rap}{value} (Rolimons){flag}")
                continue
            try:
                data = self.c.get_json(RESALE_DATA.format(aid=it.asset_id))
            except (requests.RequestException, ValueError) as e:
                log(f"{it.name}: couldn't load RAP ({e})")
                it.rap = None
                continue
            it.rap = data.get("recentAveragePrice") or None
            points = sorted(data.get("priceDataPoints", []), key=lambda p: p.get("date", ""), reverse=True)
            recent = [p["value"] for p in points[:20] if p.get("value")]
            if it.rap and len(recent) >= 5:
                median = statistics.median(recent)
                it.projected = it.rap > median * (1 + self.cfg["projection_threshold"])
            else:
                it.projected = False
            flag = " [PROJECTED]" if it.projected else ""
            log(f"{it.name}: RAP {it.rap}{flag}")
        self.last_rap_refresh = time.monotonic()

    # ---- rules ----------------------------------------------------------
    def price_limit(self, it: Item) -> int | None:
        """Highest price we'd pay for this item right now, or None to skip."""
        if it.mode == "drop":
            return it.max_price
        if it.projected and self.cfg["skip_projected"]:
            return None
        limits = []
        if it.max_price is not None:
            limits.append(it.max_price)
        if it.max_rap_ratio is not None:
            if not it.rap:
                return None  # RAP rule set but no RAP known: don't risk it
            limits.append(int(it.rap * it.max_rap_ratio))
        return min(limits)

    def can_afford(self, price: int) -> bool:
        if self.spent + price > self.cfg["max_total_spend"]:
            return False
        return self.balance - price >= self.cfg["keep_min_balance"]

    def item_done(self, it: Item) -> str | None:
        if it.bought >= it.max_quantity:
            return f"reached max_quantity ({it.max_quantity})"
        limit = self.owned_limit(it)
        if limit and it.owned >= limit:
            return f"you now own {it.owned} (limit {limit})"
        return None

    # ---- buying ---------------------------------------------------------
    def try_buy(self, it: Item, limit: int, seen_price: int | None = None) -> None:
        """Resale: buy the cheapest listing that isn't ours, if within limit."""
        data = self.c.get_json(RESELLERS.format(cid=it.collectible_id), params={"limit": 10})
        listings = sorted(data.get("data", []), key=lambda l: l["price"])
        listing = next((l for l in listings if l["seller"]["sellerId"] != self.user_id), None)
        if not listing or listing["price"] > limit:
            now = time.monotonic()
            if now - self.missed_notice.get(it.asset_id, -1e9) > MISSED_NOTICE_SECONDS:
                self.missed_notice[it.asset_id] = now
                cheapest = f"R${listing['price']}" if listing else "none"
                log(f"{it.name}: listing at R${seen_price} was gone before buying "
                    f"(cheapest now {cheapest}). Still watching.")
                self.notify("missed_listing", f"Missed {it.name}",
                            "The listing was gone before I could buy. Still watching.",
                            [("Seen at", f"R${seen_price}"), ("Cheapest now", cheapest)], asset_id=it.asset_id)
            return
        price = listing["price"]
        if not self.can_afford(price):
            log(f"{it.name}: R${price} is under your limit but over your spend cap / balance floor")
            return
        body = {
            "collectibleItemId": it.collectible_id,
            "collectibleItemInstanceId": listing["collectibleItemInstanceId"],
            "collectibleProductId": listing["collectibleProductId"],
            "expectedCurrency": 1,
            "expectedPrice": price,
            "expectedPurchaserId": str(self.user_id),
            "expectedPurchaserType": "User",
            "expectedSellerId": listing["seller"]["sellerId"],
            "expectedSellerType": listing["seller"].get("sellerType", "User"),
            "idempotencyKey": str(uuid.uuid4()),
        }
        self._purchase(it, price, limit, PURCHASE_RESALE.format(cid=it.collectible_id), body)

    def check_drop(self, it: Item, d: dict) -> None:
        """Drop mode: buy a new UGC limited first-hand once it's on sale."""
        if d.get("collectibleItemId"):
            it.collectible_id = d["collectibleItemId"]
        price = d.get("price")
        units = d.get("unitsAvailableForConsumption") or 0
        self.last_lowest[it.asset_id] = price
        if price is None or not it.collectible_id or units <= 0 or d.get("priceStatus") == "Off Sale":
            return
        loc = d.get("saleLocationType") or ""
        if loc and "Shop" not in loc:
            now = time.monotonic()
            if now - self.missed_notice.get(it.asset_id, -1e9) > MISSED_NOTICE_SECONDS:
                self.missed_notice[it.asset_id] = now
                log(f"{it.name}: on sale but only buyable inside Roblox games ({loc}), can't buy from here")
            return
        if price > it.max_price:
            return
        if not self.can_afford(price):
            log(f"{it.name}: R${price} drop is under your limit but over your spend cap / balance floor")
            return
        if not it.product_id:
            resp = self.c.post_json(MARKETPLACE_ITEM_DETAILS, {"itemIds": [it.collectible_id]})
            resp.raise_for_status()
            info = (resp.json() or [{}])[0]
            it.product_id = info.get("collectibleProductId")
            if not it.product_id:
                log(f"{it.name}: couldn't get the product id for this drop, will retry")
                return
        body = {
            "collectibleItemId": it.collectible_id,
            "collectibleProductId": it.product_id,
            "expectedCurrency": 1,
            "expectedPrice": price,
            "expectedPurchaserId": str(self.user_id),
            "expectedPurchaserType": "User",
            "expectedSellerId": d.get("creatorTargetId"),
            "expectedSellerType": d.get("creatorType", "User"),
            "idempotencyKey": str(uuid.uuid4()),
        }
        self._purchase(it, price, it.max_price, PURCHASE_ITEM.format(cid=it.collectible_id), body)

    def _purchase(self, it: Item, price: int, limit: int, url: str, body: dict) -> None:
        """Send a purchase and handle every outcome safely."""
        if self.cfg["dry_run"]:
            log(f"[DRY RUN] would buy {it.name} for R${price} (limit R${limit})")
            self.event({"type": "dry_run", "asset_id": it.asset_id, "name": it.name, "price": price})
            it.bought += 1  # so dry runs behave like real ones with max_quantity
            return
        log(f"Buying {it.name} for R${price}...")
        try:
            resp = self.c.post_json(url, body)
        except RateLimited:
            # 429: Roblox refused the request outright, nothing was bought.
            self.event({"type": "purchase_failed", "asset_id": it.asset_id, "name": it.name,
                        "price": price, "status": 429})
            log("Purchase refused (rate limited). Still watching.")
            self.notify("lost_race", f"Failed to buy {it.name}", "Nothing was bought. Still watching.",
                        [("Reason", "`RateLimited`"), ("Price", f"R${price}")], asset_id=it.asset_id)
            raise
        except requests.RequestException as e:
            # We can't tell whether Roblox processed the purchase. Stop rather
            # than risk buying twice.
            self.event({"type": "purchase_unknown", "asset_id": it.asset_id, "name": it.name,
                        "price": price, "error": str(e)})
            raise StopSniper(f"Purchase result unknown ({e}). Check your Roblox inventory "
                             f"and transactions before running again.")
        try:
            result = resp.json()
        except ValueError:
            result = {"raw": resp.text[:500]}

        if 400 <= resp.status_code < 500:
            # Clear rejection (e.g. another buyer got the listing first): nothing
            # was bought, keep watching.
            self.event({"type": "purchase_failed", "asset_id": it.asset_id, "name": it.name,
                        "price": price, "status": resp.status_code, "response": result})
            log(f"Purchase rejected ({resp.status_code}): {result}. Still watching.")
            self.notify("lost_race", f"Failed to buy {it.name}",
                        "Roblox rejected the purchase, probably someone was faster. Nothing was bought. "
                        "Still watching.",
                        [("Reason", f"`{market.purchase_reason(result, resp.status_code)}`"),
                         ("Price", f"R${price}")], asset_id=it.asset_id)
            return

        if resp.status_code >= 500 or not isinstance(result, dict) or "purchased" not in result:
            self.event({"type": "purchase_unknown", "asset_id": it.asset_id, "name": it.name,
                        "price": price, "status": resp.status_code, "response": result})
            raise StopSniper(f"Unclear purchase response ({resp.status_code}): {result}. "
                             f"Check your Roblox inventory and transactions before running again.")

        ok = resp.ok and result.get("purchased") is True
        self.event({"type": "purchase" if ok else "purchase_failed", "asset_id": it.asset_id,
                    "name": it.name, "price": price, "status": resp.status_code, "response": result})
        if ok:
            it.bought += 1
            it.owned += 1
            self.spent += price
            self.refresh_balance()
            log(f"BOUGHT {it.name} for R${price}. Spent this run: R${self.spent}, balance R${self.balance}")
            self.notify("purchase", f"Bought {it.name}", "",
                        [("Price", f"R${price}"), ("Balance", f"R${self.balance}"),
                         ("Spent this run", f"R${self.spent}")], asset_id=it.asset_id, ping=True)
        else:
            log(f"Purchase failed ({resp.status_code}): {result}")
            self.notify("lost_race", f"Failed to buy {it.name}", "Nothing was bought. Still watching.",
                        [("Reason", f"`{market.purchase_reason(result, resp.status_code)}`"),
                         ("Price", f"R${price}")], asset_id=it.asset_id)

    # ---- state for the GUI ---------------------------------------------
    def snapshot(self) -> dict:
        """A copy of the live numbers, safe to read from another thread."""
        items = []
        for it in list(self.items):
            items.append({"asset_id": it.asset_id, "name": it.name, "mode": it.mode,
                          "limit": self.price_limit(it), "cheapest": self.last_lowest.get(it.asset_id),
                          "bought": it.bought, "max_quantity": it.max_quantity, "rap": it.rap,
                          "projected": it.projected})
        sc = self.cfg["scanner"]
        return {
            "started": self.started, "paused": self.paused, "dry_run": self.cfg["dry_run"],
            "username": self.username, "user_id": self.user_id, "balance": self.balance,
            "spent": self.spent, "cap": self.cfg["max_total_spend"], "checks": self.checks,
            "rate_limits": self.rate_limits,
            "uptime": time.monotonic() - self.started_at if self.started else 0,            "items": items,
            "scanner": {"enabled": sc["enabled"], "active": self.scanner_active(), "buys": self.scan_buys,
                        "max_buys": sc["max_buys"], "checked": self.scan_checked,
                        "queued": len(self.scan_queue), "total": self.scan_total, "deals": self.scan_deals},
        }

    # ---- confirmation / main loop ----------------------------------------
    def confirm_summary(self) -> list[str]:
        lines = []
        for it in self.items:
            limit = self.price_limit(it)
            limit_txt = f"R${limit}" if limit is not None else "no limit available (won't buy)"
            tag = " [new drop]" if it.mode == "drop" else ""
            lines.append(f"{it.name} ({it.asset_id}){tag}: up to {limit_txt}, buy {it.max_quantity - it.bought} more")
        if self.cfg["scanner"]["enabled"]:
            lines.append(self.scanner_text())
        if self.cfg["discord_bot"]["enabled"]:
            lines.append(f"Discord bot: on, owners {self.cfg['discord_bot']['owner_ids']} can add items remotely")
        lines.append(f"Spend cap this run: R${self.cfg['max_total_spend']}   Balance: R${self.balance}")
        return lines

    def confirm_live(self) -> None:
        lines = self.confirm_summary()
        if self.confirm is not None:
            ok = bool(self.confirm(lines))
        else:
            print("\n=== LIVE MODE: this will spend real Robux ===")
            for line in lines:
                print(f"  {line}")
            ok = input("Type BUY to start: ").strip() == "BUY"
        if not ok:
            raise StopSniper("Not confirmed, nothing was bought.")

    def keep_alive(self) -> bool:
        bot = self.cfg["discord_bot"]
        return bool(self.items) or self.scanner_active() or (bot["enabled"] and bot["keep_running_when_idle"])

    def _sleep(self, seconds: float) -> None:
        """Wait in short steps so Stop and remote commands are handled quickly."""
        remaining = max(0.0, seconds)
        while remaining > 0 and not self.stop_requested:
            step = min(SLEEP_STEP, remaining)
            time.sleep(step)
            remaining -= step
            self.process_commands()

    def run(self) -> None:
        reason, is_error = "stopped", False
        try:
            self._run()
            reason = self.finish_reason
        except KeyboardInterrupt:
            reason = "stopped by you (Ctrl+C)"
            raise
        except StopSniper as e:
            reason, is_error = f"STOPPED: {e}", True
            raise
        except Exception as e:
            reason, is_error = f"CRASHED: {e!r}", True
            raise
        finally:
            self.finish_reason = reason
            if self.started:
                self.notify("errors" if is_error else "stop", "Sniper stopped", reason,
                            [("Ran", self._duration(time.monotonic() - self.started_at)),
                             ("Spent", f"R${self.spent}")], ping=is_error)

    def _run(self) -> None:
        self.login()
        self.resolve_items()
        if not self.keep_alive():
            raise StopSniper("Nothing to watch.")
        self.refresh_rap()

        if not self.cfg["dry_run"]:
            self.confirm_live()
        if self.stop_requested:
            self.finish_reason = self.stop_reason
            return

        mode = "DRY RUN (nothing will be bought)" if self.cfg["dry_run"] else "LIVE"
        log(f"Mode: {mode}. Spend cap R${self.cfg['max_total_spend']}.")
        self.started = True
        self.started_at = self.last_heartbeat = time.monotonic()
        self.sync_webhook_avatar()
        self.notify("start", "Sniper started", "",
                    [("Mode", "DRY RUN" if self.cfg["dry_run"] else "LIVE"),
                     ("Spend cap", f"R${self.cfg['max_total_spend']}"), ("Balance", f"R${self.balance}"),
                     ("Watching", self._limits_text(), False)],
                    asset_id=self.items[0].asset_id if len(self.items) == 1 else None)

        idle_logged = False
        backoff = self.cfg["poll_interval_seconds"]
        while self.keep_alive() and not self.stop_requested:
            start = time.monotonic()
            self.process_commands()
            if self.stop_requested:
                break
            if self.paused or not (self.items or self.scanner_active()):
                if not self.paused and not idle_logged:
                    log("Nothing left to watch. Waiting for commands.")
                    idle_logged = True
                self._sleep(self.cfg["poll_interval_seconds"])
                continue
            idle_logged = False
            try:
                if start - self.last_rap_refresh > RAP_REFRESH_SECONDS:
                    self.refresh_rap()

                details = self.fetch_details(self.items)
                self.checks += 1
                for it in list(self.items):
                    d = details.get(it.asset_id, {})
                    if it.mode == "drop":
                        self.check_drop(it, d)
                    else:
                        lowest = d.get("lowestResalePrice") or d.get("lowestPrice")
                        self.last_lowest[it.asset_id] = lowest
                        limit = self.price_limit(it)
                        if lowest and limit is not None and lowest <= limit:
                            self.try_buy(it, limit, lowest)
                        self.track_price(it, lowest, limit)  # after buying, so alerts never slow a purchase
                    why = self.item_done(it)
                    if why:
                        log(f"{it.name}: {why}, no longer watching")
                        self.items.remove(it)
                    if self.spent >= self.cfg["max_total_spend"]:
                        log("Spend cap reached. Stopping.")
                        self.finish_reason = "finished: spend cap reached"
                        return
                if self.scanner_active():
                    if (not self.scan_queue and
                            start - self.last_scan >= self.cfg["scanner"]["scan_interval_seconds"]):
                        self.start_scan()
                    if self.scan_queue:
                        self.scan_step()
                    if self.spent >= self.cfg["max_total_spend"]:
                        log("Spend cap reached. Stopping.")
                        self.finish_reason = "finished: spend cap reached"
                        return
                backoff = self.cfg["poll_interval_seconds"]
                if self.net_down_notified:
                    self.notify("errors", "Connection to Roblox is back", "Still watching.", color=COLORS["ok"])
                self.net_down_since, self.net_down_notified = None, False
                self.maybe_heartbeat()
            except RateLimited as e:
                backoff = min(max(backoff * 2, e.retry_after), 60)
                self.rate_limits += 1
                log(f"Rate limited, waiting {backoff:.0f}s")
                if start - self.last_rl_notice > RATE_LIMIT_NOTICE_SECONDS:
                    self.last_rl_notice = start
                    self.notify("rate_limited", "Rate limited",
                                f"Roblox is slowing the sniper down, waiting {backoff:.0f}s. "
                                f"If this keeps happening, raise poll_interval_seconds.")
            except requests.RequestException as e:
                resp = getattr(e, "response", None)
                if resp is not None and resp.status_code == 401:
                    raise StopSniper("Roblox rejected the cookie (401): it expired or you logged out. "
                                     "Copy a fresh cookie and restart")
                backoff = min(backoff * 2, 60)
                log(f"Network error: {e}. Waiting {backoff:.0f}s")
                if self.net_down_since is None:
                    self.net_down_since = start
                if not self.net_down_notified and start - self.net_down_since >= NET_DOWN_ALERT_SECONDS:
                    self.net_down_notified = True
                    self.notify("errors", "Can't reach Roblox",
                                f"For {self._duration(start - self.net_down_since)}. Still retrying.",
                                [("Error", f"`{str(e)[:200]}`", False)], color=COLORS["missed_listing"])

            elapsed = time.monotonic() - start
            self._sleep(backoff - elapsed)
        if self.stop_requested:
            self.finish_reason = self.stop_reason
        else:
            log("No items left to watch.")
            self.finish_reason = "finished: bought everything it was set to buy"
