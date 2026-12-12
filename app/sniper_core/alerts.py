"""Discord webhook alerts (embeds with your icon, or plain text)."""

from __future__ import annotations

import base64
import hashlib
import json
import time
from datetime import datetime
from pathlib import Path

import requests

from . import market
from .constants import ASSETS_DIR, COLORS, CONFIG_DIR, DATA_DIR

# Remembers which icon was last uploaded to which webhook (hashes only, never the URL)
AVATAR_STATE = DATA_DIR / "webhook_avatar.json"
from .logbus import log


def _rs(v) -> str:
    return f"R${v:,}" if isinstance(v, int) else ("none listed" if v is None else str(v))


def _diff(old, new) -> str:
    if not isinstance(old, int) or not isinstance(new, int) or old == new:
        return ""
    d = new - old
    return f" ({'+' if d > 0 else '-'}R${abs(d):,}, {d / old * 100:+.1f}%)" if old else f" ({d:+,})"


def duration(seconds: float) -> str:
    h, rem = divmod(int(seconds), 3600)
    return f"{h}h {rem // 60}m" if h else f"{rem // 60}m"


class AlertsMixin:
    def ping_prefix(self) -> str:
        parts = []
        uid = str(self.cfg.get("webhook_ping_user_id") or "").strip()
        if uid and uid != "0":
            parts.append(f"<@{uid}>")
        if self.cfg["webhook_ping_everyone"]:
            parts.append("@everyone")
        return " ".join(parts) + " " if parts else ""

    def sync_webhook_avatar(self) -> None:
        """Set the webhook's own picture (and name) to your icon. Discord can't take
        an attached file as a per-message avatar, but a webhook link may update its
        own avatar. Done once, and again only when the icon, name or webhook changes."""
        url = self.cfg.get("discord_webhook") or ""
        if not url or not self.cfg.get("webhook_avatar", True):
            return
        icon = self._icon_path()
        if not icon:
            return
        data = icon.read_bytes()
        name = str(self.cfg.get("webhook_username") or "").strip()[:80]
        key = hashlib.sha256(url.encode()).hexdigest()[:16]
        want = hashlib.sha256(data + name.encode()).hexdigest()
        try:
            state = json.loads(AVATAR_STATE.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        if state.get(key) == want:
            return
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
                ".webp": "image/webp"}[icon.suffix.lower()]
        body = {"avatar": f"data:{mime};base64,{base64.b64encode(data).decode()}"}
        if name:
            body["name"] = name
        try:
            r = requests.patch(url.split("?")[0], json=body, timeout=15)
        except requests.RequestException as e:
            log(f"Couldn't set the webhook picture: {e}")
            return
        if r.status_code >= 400:
            log(f"Couldn't set the webhook picture ({r.status_code}): {r.text[:200]}")
            return
        state[key] = want
        try:
            AVATAR_STATE.parent.mkdir(parents=True, exist_ok=True)
            AVATAR_STATE.write_text(json.dumps(state), encoding="utf-8")
        except OSError:
            pass
        log(f"Webhook picture set to {icon.name}" + (f", name \"{name}\"" if name else "") + ".")

    def notify(self, kind: str, title: str, desc: str = "", fields: list | None = None,
               asset_id: int | None = None, ping: bool = False, color: int | None = None) -> None:
        """Send a Discord alert: a rich embed (title, coloured bar, fields, item
        picture, footer with your icon) or plain text if webhook_embeds is off.
        fields: list of (name, value) or (name, value, inline)."""
        url = self.cfg["discord_webhook"]
        if not url:
            return
        n = self.cfg["notify"]
        enabled = bool(n.get("heartbeat_hours")) if kind == "heartbeat" else bool(n.get(kind))
        if not enabled:
            return
        fields = fields or []
        content = self.ping_prefix() if ping else ""
        files = None
        if self.cfg.get("webhook_embeds", True):
            embed: dict = {"title": title[:256], "color": COLORS.get(kind, 0x5865F2) if color is None else color,
                           "timestamp": datetime.now().astimezone().isoformat()}
            if desc:
                embed["description"] = desc[:4000]
            if fields:
                embed["fields"] = [{"name": f[0][:256], "value": (str(f[1]) or "-")[:1024],
                                    "inline": f[2] if len(f) > 2 else True} for f in fields[:25]]
            if asset_id:
                embed["url"] = f"https://www.roblox.com/catalog/{asset_id}"
                thumb = market.fetch_thumbnail(asset_id)
                if thumb:
                    embed["thumbnail"] = {"url": thumb}
            footer = {"text": self.cfg.get("embed_footer_text") or "pancake fan club: discord.gg/QrJV3HcJDP"}
            icon = self._icon_path()
            if icon:
                footer["icon_url"] = "attachment://icon.png"
                files = {"files[0]": ("icon.png", icon.read_bytes(), "image/png")}
            embed["footer"] = footer
            payload = {"content": content.strip() or None, "embeds": [embed]}
        else:
            lines = [f"**{title}**"] + ([desc] if desc else []) + [f"{f[0]}: {f[1]}" for f in fields]
            if asset_id:
                lines.append(f"<https://www.roblox.com/catalog/{asset_id}>")
            payload = {"content": (content + "\n".join(lines))[:1900]}
        name = str(self.cfg.get("webhook_username") or "").strip()
        if name:
            payload["username"] = name[:80]  # Discord's limit
        try:
            if files:
                r = requests.post(url, data={"payload_json": json.dumps(payload)}, files=files, timeout=10)
            else:
                r = requests.post(url, json=payload, timeout=10)
            if r.status_code >= 400:
                log(f"Webhook failed ({r.status_code}): {r.text[:200]}")
        except requests.RequestException as e:
            log(f"Webhook failed: {e}")

    def _icon_path(self) -> Path | None:
        name = self.cfg.get("embed_icon") or ""
        if not name:
            return None
        p = Path(name)
        if not p.is_absolute():
            # next to the config file first, then the assets folder
            near_cfg = Path(self.cfg.get("_path", str(CONFIG_DIR / "x"))).parent / p
            p = near_cfg if near_cfg.is_file() else ASSETS_DIR / p
        return p if p.is_file() and p.suffix.lower() in (".png", ".jpg", ".jpeg", ".gif", ".webp") else None

    @staticmethod
    def _duration(seconds: float) -> str:
        return duration(seconds)

    def _limits_text(self) -> str:
        parts = []
        for it in self.items:
            limit = self.price_limit(it)
            tag = " (new drop)" if it.mode == "drop" else ""
            parts.append(f"{it.name}{tag} up to R${limit}" if limit is not None else f"{it.name} (no limit yet)")
        if self.cfg["scanner"]["enabled"]:
            parts.append(self.scanner_text())
        return ", ".join(parts) or "nothing"

    def track_price(self, it, lowest: int | None, limit: int | None) -> None:
        """Log every change in an item's cheapest price, and send a Discord alert
        (at most one per item per cooldown; the alert compares against the last
        price you were told about, so a change during the cooldown isn't lost)."""
        aid = it.asset_id
        seen = getattr(self, "price_seen", None)
        if seen is None:
            seen = self.price_seen = {}
            self.price_told = {}
        if aid not in seen:  # first check: just remember it
            seen[aid] = lowest
            self.price_told[aid] = (lowest, -1e9)
            return
        old = seen[aid]
        if lowest != old:
            seen[aid] = lowest
            log(f"{it.name}: cheapest {_rs(old)} -> {_rs(lowest)}{_diff(old, lowest)}")
        told, told_at = self.price_told[aid]
        n = self.cfg["notify"]
        cooldown = float(n.get("price_change_cooldown_seconds") or 0)
        now = time.monotonic()
        if lowest == told or not n.get("price_change") or now - told_at < cooldown:
            return
        self.price_told[aid] = (lowest, now)
        if lowest is None:
            title, color = f"{it.name}: no listings", COLORS["price_up"]
        elif told is None or lowest < told:
            title, color = f"{it.name}: cheapest dropped to R${lowest:,}", COLORS["price_down"]
        else:
            title, color = f"{it.name}: cheapest went up to R${lowest:,}", COLORS["price_up"]
        under = lowest is not None and limit is not None and lowest <= limit
        fields = [("Was", _rs(told)), ("Now", _rs(lowest)), ("Change", _diff(told, lowest).strip(" ()") or "-"),
                  ("Your limit", _rs(limit)), ("RAP", _rs(it.rap))]
        desc = "At or under your limit: buying it." if under else ""
        self.notify("price_change", title, desc, fields, asset_id=aid, color=color)

    def maybe_heartbeat(self) -> None:
        hours = self.cfg["notify"].get("heartbeat_hours") or 0
        now = time.monotonic()
        if not hours or now - self.last_heartbeat < hours * 3600:
            return
        self.last_heartbeat = now
        fields = [("Uptime", self._duration(now - self.started_at)), ("Checks", self.checks),
                  ("Rate limits", self.rate_limits)]
        for it in self.items[:20]:
            cheapest = self.last_lowest.get(it.asset_id)
            fields.append((it.name, f"Cheapest R${cheapest if cheapest is not None else '?'} · "
                                    f"limit R${self.price_limit(it)}", False))
        self.notify("heartbeat", "Still running", "", fields,
                    asset_id=self.items[0].asset_id if len(self.items) == 1 else None)
