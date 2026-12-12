"""Remote control while running (used by the Discord bot and the GUI).

Every command runs on the sniper's own thread between checks (see submit),
so nothing changes in the middle of a purchase."""

from __future__ import annotations

import queue
import threading
import time
from pathlib import Path

from . import storage
from .config import Item, item_to_raw, parse_item, read_raw, write_raw
from .errors import ConfigError


class RemoteMixin:
    def submit(self, fn, timeout: float = 20.0) -> str:
        """Run fn() on the sniper's own thread (between checks) and return its
        message. Called from the Discord bot / GUI threads."""
        done = threading.Event()
        box: dict = {}

        def wrapped():
            try:
                box["r"] = fn()
            except Exception as e:  # report, don't crash the sniper
                box["r"] = f"Error: {e}"
            finally:
                done.set()

        self.commands.put(wrapped)
        if not done.wait(timeout):
            return "The sniper didn't respond in time (it may be waiting on Roblox). Try again."
        return box.get("r", "")

    def process_commands(self) -> None:
        while True:
            try:
                fn = self.commands.get_nowait()
            except queue.Empty:
                return
            fn()

    def save_items(self) -> None:
        """Write the watch list back to the config file. Entries the sniper
        isn't watching any more (e.g. already bought) are kept as they were;
        only items you removed are dropped."""
        path = Path(self.cfg.get("_path", ""))
        if not path.is_file():
            return
        try:
            raw = read_raw(path)
        except ConfigError:
            return
        watched = {it.asset_id: it for it in self.items}
        out, seen = [], set()
        for entry in raw.get("items", []):
            try:
                aid = int(entry.get("asset_id"))
            except (TypeError, ValueError):
                out.append(entry)
                continue
            if aid in self.removed_ids or aid in seen:
                continue
            seen.add(aid)
            out.append(item_to_raw(watched[aid]) if aid in watched else entry)
        out += [item_to_raw(it) for aid, it in watched.items() if aid not in seen]
        raw["items"] = out
        write_raw(path, raw)

    def status_text(self) -> str:
        mode = "DRY RUN" if self.cfg["dry_run"] else "LIVE"
        state = "paused" if self.paused else "running"
        lines = [f"**{mode}**, {state} for {self._duration(time.monotonic() - self.started_at)} "
                 f"as {self.username}. Balance R${self.balance}, spent R${self.spent} of "
                 f"R${self.cfg['max_total_spend']} cap. {self.checks} checks, {self.rate_limits} rate limits."]
        lines.append(self.items_text())
        if self.cfg["scanner"]["enabled"]:
            lines.append(self.scanner_text() + (" (finished)" if not self.scanner_active() else ""))
        return "\n".join(lines)

    def items_text(self) -> str:
        if not self.items:
            return "Not watching any items."
        out = []
        for it in self.items:
            tag = " [drop]" if it.mode == "drop" else ""
            cheapest = self.last_lowest.get(it.asset_id)
            out.append(f"• {it.name} ({it.asset_id}){tag}: limit R${self.price_limit(it)}, "
                       f"cheapest R${cheapest if cheapest is not None else '?'}, "
                       f"bought {it.bought}/{it.max_quantity}")
        return "\n".join(out)

    def purchases_text(self) -> str:
        evs = storage.recent_purchases(self.user_id)
        if not evs:
            return "No purchases yet."
        return "\n".join(f"• {e.get('time', '?')}: {e.get('name', '?')} for R${e.get('price', '?')}" for e in evs)

    def _find(self, asset_id: int) -> Item | None:
        return next((it for it in self.items if it.asset_id == asset_id), None)

    def cmd_add(self, asset_id: int, max_price: int, quantity: int = 1, drop: bool = False) -> str:
        return self.cmd_add_raw({"asset_id": asset_id, "max_price": max_price, "max_quantity": quantity,
                                 "mode": "drop" if drop else "resale"})

    def cmd_add_raw(self, raw: dict) -> str:
        """Start watching an item given as a config entry (all item keys)."""
        try:
            it = parse_item(raw)
        except ValueError as e:
            return str(e)
        if self._find(it.asset_id):
            return f"Already watching {it.asset_id}. Use /price to change its limit."
        d = self.fetch_details([it]).get(it.asset_id)
        if not self.resolve_one(it, d, storage.past_purchases(self.user_id)):
            return f"Can't watch {it.asset_id} (not found, not a limited, or already bought/owned). See the log."
        self.items.append(it)
        self.removed_ids.discard(it.asset_id)
        if it.mode == "resale":
            self.refresh_rap()
        self.save_items()
        mode = "DRY RUN" if self.cfg["dry_run"] else "LIVE"
        limit = self.price_limit(it)
        return (f"Now watching **{it.name}**{' (new drop)' if it.mode == 'drop' else ''} up to "
                f"R${limit if limit is not None else '?'}, buy {it.max_quantity}. "
                f"Mode: {mode}, spend cap R${self.cfg['max_total_spend']}.")

    def cmd_update_raw(self, raw: dict) -> str:
        """Change a watched item's rules (or start watching it if it isn't)."""
        try:
            new = parse_item(raw)
        except ValueError as e:
            return str(e)
        it = self._find(new.asset_id)
        if not it:
            return self.cmd_add_raw(raw)
        if new.mode != it.mode:
            self.items.remove(it)
            return self.cmd_add_raw(raw)
        old_limit = self.owned_limit(it)
        it.max_price, it.max_rap_ratio = new.max_price, new.max_rap_ratio
        it.max_quantity, it.max_owned = new.max_quantity, new.max_owned
        if self.owned_limit(it) and not old_limit:
            it.owned = self.owned_count(it.asset_id)
        if it.max_rap_ratio is not None and not it.rap:
            self.refresh_rap()
        self.save_items()
        limit = self.price_limit(it)
        return f"**{it.name}** updated: limit R${limit if limit is not None else '?'}, buy {it.max_quantity}."

    def cmd_remove(self, asset_id: int) -> str:
        it = self._find(asset_id)
        if not it:
            return f"Not watching {asset_id}."
        self.items.remove(it)
        self.removed_ids.add(asset_id)
        self.save_items()
        return f"Stopped watching **{it.name}**."

    def cmd_price(self, asset_id: int, max_price: int) -> str:
        it = self._find(asset_id)
        if not it:
            return f"Not watching {asset_id}."
        if max_price < 0:
            return "Price can't be negative."
        it.max_price = max_price
        self.save_items()
        return f"**{it.name}** limit is now R${self.price_limit(it)}."

    def cmd_pause(self, on: bool) -> str:
        self.paused = on
        return "Paused: not checking prices or buying." if on else "Resumed."

    def request_stop(self, reason: str = "stopped") -> None:
        """Safe from any thread: the sniper stops at the next check or wait."""
        self.stop_reason = reason
        self.stop_requested = True

    def cmd_stop(self) -> str:
        self.request_stop("stopped from Discord")
        return "Stopping the sniper."

    def cmd_scanner(self, on: bool) -> str:
        self.cfg["scanner"]["enabled"] = on
        if on:
            sc = self.cfg["scanner"]
            if not (sc["cheap"]["enabled"] or sc["rap"]["enabled"]):
                self.cfg["scanner"]["enabled"] = False
                return "Can't start the scanner: enable cheap or rap in the settings first."
            return "Scanner on. " + self.scanner_text()
        self.scan_queue = []
        return "Scanner off."

    def cmd_balance(self) -> str:
        self.refresh_balance()
        return f"Balance R${self.balance}. Spent this run R${self.spent} of R${self.cfg['max_total_spend']} cap."
