"""
Optional Discord bot for remote control of the sniper (slash commands).
Replies are embeds in the same style as the webhook alerts (coloured bar,
fields, item picture, your footer text and icon).

Only Discord users listed in discord_bot.owner_ids can use the commands.
Every change runs on the sniper's own thread between checks, and the spend
cap, balance floor and other safeguards still apply. Things that would remove
a safeguard (turning off dry run, raising the spend cap) are deliberately not
available from Discord: change those in config.json and restart.

Needs:  python -m pip install discord.py
"""

from __future__ import annotations

import asyncio
import threading
from datetime import datetime

import discord
from discord import app_commands

from sniper_core import market, storage
from sniper_core.constants import COLORS
from sniper_core.logbus import log

BLUE, GREEN, RED, YELLOW, GREY = 0x5865F2, COLORS["ok"], 0xED4245, 0xFEE75C, 0x99AAB5


def _rs(v) -> str:
    return f"R${v:,}" if isinstance(v, (int, float)) else "?"


def _duration(seconds: float) -> str:
    h, rem = divmod(int(seconds), 3600)
    return f"{h}h {rem // 60}m" if h else f"{rem // 60}m"


def _item_line(i: dict) -> str:
    cheap, limit = i.get("cheapest"), i.get("limit")
    flag = " 🟢 under your limit" if isinstance(cheap, int) and isinstance(limit, int) and cheap <= limit else ""
    rap = f" · RAP {_rs(i['rap'])}" if i.get("rap") else ""
    return (f"Limit **{_rs(limit)}** · Cheapest **{_rs(cheap)}**{flag}\n"
            f"Bought {i.get('bought', 0)}/{i.get('max_quantity', 1)}{rap} · "
            f"[catalog](https://www.roblox.com/catalog/{i['asset_id']})")


class SniperBot(discord.Client):
    def __init__(self, sniper, owner_ids: list[int], guild_ids: list[int] | None = None):
        super().__init__(intents=discord.Intents.default())
        self.sniper = sniper
        self.owner_ids = set(owner_ids)
        self.guild_ids = list(guild_ids or [])
        self.tree = app_commands.CommandTree(self)
        self._register()
        self.command_count = len(self.tree.get_commands())

    # ---- registering commands with Discord --------------------------------
    async def setup_hook(self) -> None:
        """Register the slash commands with Discord.
        With server ids: the commands are added to those servers, where they show
        up right away, and the global copies are removed (no duplicates).
        Without: they're registered globally, which Discord can be slow to show."""
        if not self.guild_ids:
            try:
                synced = await self.tree.sync()
                log(f"[discord] registered {len(synced)} commands globally. They can take a while to appear; "
                    f"add your server id (Settings > Discord bot) to make them appear instantly.")
            except discord.HTTPException as e:
                log(f"[discord] couldn't register the commands: {e}")
            return
        for gid in self.guild_ids:
            self.tree.copy_global_to(guild=discord.Object(id=gid))
        self.tree.clear_commands(guild=None)
        try:
            await self.tree.sync()  # removes old global copies so nothing shows twice
        except discord.HTTPException as e:
            log(f"[discord] couldn't clear the global commands: {e}")
        for gid in self.guild_ids:
            try:
                synced = await self.tree.sync(guild=discord.Object(id=gid))
                log(f"[discord] {len(synced)} commands ready in server {gid}")
            except discord.Forbidden:
                log(f"[discord] no access to server {gid}: invite the bot there with the 'bot' and "
                    f"'applications.commands' scopes (OAuth2 > URL Generator), then restart the sniper.")
            except discord.HTTPException as e:
                log(f"[discord] couldn't register the commands in server {gid}: {e}")

    async def on_ready(self) -> None:
        names = ", ".join(g.name for g in self.guilds) or "none: invite it to your server"
        log(f"[discord] bot online as {self.user} ({self.command_count} commands). Servers: {names}")

    # ---- embeds --------------------------------------------------------------
    def embed(self, title: str, desc: str = "", color: int = BLUE, fields=(), asset_id: int | None = None):
        """A reply embed styled like the webhook alerts. Returns (embed, file or None)."""
        e = discord.Embed(title=title[:256], description=desc[:4000] or None, color=color,
                          timestamp=datetime.now().astimezone())
        for f in list(fields)[:25]:
            e.add_field(name=str(f[0])[:256], value=(str(f[1]) or "-")[:1024], inline=f[2] if len(f) > 2 else True)
        if asset_id:
            e.url = f"https://www.roblox.com/catalog/{asset_id}"
        sniper = self.sniper
        cfg = getattr(sniper, "cfg", None) or {}
        text = cfg.get("embed_footer_text") or "pancake fan club: discord.gg/QrJV3HcJDP"
        file = None
        icon = sniper._icon_path() if sniper is not None and hasattr(sniper, "_icon_path") else None
        if icon:
            file = discord.File(str(icon), filename="icon.png")
            e.set_footer(text=text, icon_url="attachment://icon.png")
        else:
            e.set_footer(text=text)
        return e, file

    async def _thumb(self, e: discord.Embed, asset_id: int | None) -> None:
        if asset_id:
            try:
                url = await asyncio.to_thread(market.fetch_thumbnail, asset_id)
            except Exception:
                url = None
            if url:
                e.set_thumbnail(url=url)

    async def _reply(self, interaction: discord.Interaction, built, *, first: bool, ephemeral: bool = False,
                     thumb_id: int | None = None) -> None:
        e, file = built
        await self._thumb(e, thumb_id)
        kw = {"embed": e, "ephemeral": ephemeral}
        if file:
            kw["file"] = file
        if first:
            await interaction.response.send_message(**kw)
        else:
            kw.pop("ephemeral")
            await interaction.followup.send(**kw)

    async def _run(self, interaction: discord.Interaction, fn, render) -> None:
        """Owner check, run fn on the sniper's thread, then reply with render(result)."""
        if interaction.user.id not in self.owner_ids:
            await self._reply(interaction, self.embed("Not allowed", "You're not allowed to control this sniper.",
                                                      RED), first=True, ephemeral=True)
            return
        await interaction.response.defer(thinking=True)
        sniper = self.sniper
        if sniper is None or not getattr(sniper, "started", True):
            await self._reply(interaction, self.embed("Sniper not running",
                                                      "Start it in the app first, then try again.", GREY),
                              first=False)
            return
        result = await asyncio.to_thread(sniper.submit, fn)
        if isinstance(result, str) and (result.startswith("Error:") or result.startswith("The sniper didn't")):
            built, thumb = self.embed("Something went wrong", result, RED), None
        else:
            built, thumb = render(result)
        await self._reply(interaction, built, first=False, thumb_id=thumb)

    def _action(self, title: str, ok_words: tuple[str, ...], asset_id: int | None = None, color: int = GREEN):
        """Renderer for commands that return a sentence: green if it worked, red if not."""
        def render(text):
            ok = any(w in str(text) for w in ok_words)
            return self.embed(title if ok else f"{title}: not done", str(text), color if ok else RED,
                              asset_id=asset_id if ok else None), (asset_id if ok else None)
        return render

    def _status(self, snap: dict):
        live = not snap["dry_run"]
        mode = "🟢 LIVE" if live else "🟡 DRY RUN"
        state = "⏸️ Paused" if snap["paused"] else "▶️ Running"
        color = YELLOW if snap["paused"] else (GREEN if live else YELLOW)
        cap, spent = snap["cap"], snap["spent"]
        fields = [("Mode", mode), ("State", state), ("Uptime", _duration(snap["uptime"])),
                  ("Account", snap.get("username") or "?"), ("Balance", _rs(snap["balance"])),
                  ("Spent / cap", f"{_rs(spent)} / {_rs(cap)}"),
                  ("Price checks", f"{snap['checks']:,}"), ("Rate limits", str(snap["rate_limits"]))]
        for i in snap["items"][:15]:
            tag = " (new drop)" if i.get("mode") == "drop" else ""
            fields.append((f"🎯 {i['name']}{tag}", _item_line(i), False))
        if not snap["items"]:
            fields.append(("Watching", "Nothing right now.", False))
        sc = snap["scanner"]
        if sc["enabled"]:
            fields.append(("Deal scanner", f"{'on' if sc['active'] else 'finished'} · bought "
                                           f"{sc['buys']}/{sc['max_buys']} · checked {sc['checked']:,}", False))
        one = snap["items"][0]["asset_id"] if len(snap["items"]) == 1 else None
        return self.embed("Sniper status", "", color, fields), one

    def _items(self, snap: dict):
        items = snap["items"]
        if not items:
            return self.embed("Watched items", "Not watching any items. Add one with `/add`.", GREY), None
        fields = [(f"🎯 {i['name']}{' (new drop)' if i.get('mode') == 'drop' else ''}",
                   f"ID `{i['asset_id']}`\n" + _item_line(i), False) for i in items[:25]]
        one = items[0]["asset_id"] if len(items) == 1 else None
        return self.embed(f"Watched items ({len(items)})", "", BLUE, fields), one

    def _balance(self, snap: dict):
        cap, spent = snap["cap"], snap["spent"]
        fields = [("Balance", _rs(snap["balance"])), ("Spent this run", _rs(spent)),
                  ("Spend cap", _rs(cap)), ("Left to spend", _rs(max(cap - spent, 0)))]
        return self.embed("Balance", "", GREEN, fields), None

    def _purchases(self, evs: list):
        if not evs:
            return self.embed("Recent purchases", "No purchases yet.", GREY), None
        total = sum(e.get("price") or 0 for e in evs)
        fields = []
        for e in reversed(evs):
            when = str(e.get("time", "?")).replace("T", " ")
            fields.append((f"✅ {e.get('name', '?')}", f"**{_rs(e.get('price'))}** · {when}\n"
                                                      f"[catalog](https://www.roblox.com/catalog/{e.get('asset_id')})",
                           False))
        return self.embed(f"Recent purchases ({len(evs)})", f"Total {_rs(total)}", GREEN, fields), None

    # ---- commands --------------------------------------------------------------
    def _register(self) -> None:
        tree = self.tree

        class _Current:  # always the sniper that's running now (the GUI can restart it)
            def __getattr__(_, name):
                if name == "user_id":
                    return getattr(self.sniper, name)
                # looked up when the command runs, so "s.snapshot" is safe while nothing is running
                return lambda *a, **k: getattr(self.sniper, name)(*a, **k)
        s = _Current()

        async def bad_id(i: discord.Interaction) -> None:
            await self._reply(i, self.embed("Invalid item", "asset_id must be a number "
                                            "(the one in the item's catalog link).", RED), first=True, ephemeral=True)

        @tree.command(name="status", description="Mode, uptime, balance, spend and watched items")
        async def status(i: discord.Interaction):
            await self._run(i, s.snapshot, self._status)

        @tree.command(name="items", description="List watched items with limits and current cheapest price")
        async def items(i: discord.Interaction):
            await self._run(i, s.snapshot, self._items)

        @tree.command(name="add", description="Watch a new item")
        @app_commands.describe(asset_id="Number from the catalog URL", max_price="Most Robux to pay",
                               quantity="How many to buy (default 1)", drop="True for a new UGC release (first-hand)")
        async def add(i: discord.Interaction, asset_id: str, max_price: int, quantity: int = 1, drop: bool = False):
            if not asset_id.isdigit():
                await bad_id(i)
                return
            aid = int(asset_id)
            await self._run(i, lambda: s.cmd_add(aid, max_price, quantity, drop),
                            self._action("Item added", ("Now watching",), aid))

        @tree.command(name="remove", description="Stop watching an item")
        async def remove(i: discord.Interaction, asset_id: str):
            if not asset_id.isdigit():
                await bad_id(i)
                return
            aid = int(asset_id)
            await self._run(i, lambda: s.cmd_remove(aid),
                            self._action("Item removed", ("Stopped watching",), aid, GREY))

        @tree.command(name="price", description="Change an item's max price")
        async def price(i: discord.Interaction, asset_id: str, max_price: int):
            if not asset_id.isdigit():
                await bad_id(i)
                return
            aid = int(asset_id)
            await self._run(i, lambda: s.cmd_price(aid, max_price),
                            self._action("Price limit changed", ("limit is now",), aid))

        @tree.command(name="pause", description="Pause checking and buying")
        async def pause(i: discord.Interaction):
            await self._run(i, lambda: s.cmd_pause(True), self._action("Paused", ("Paused",), color=YELLOW))

        @tree.command(name="resume", description="Resume checking and buying")
        async def resume(i: discord.Interaction):
            await self._run(i, lambda: s.cmd_pause(False), self._action("Resumed", ("Resumed",)))

        @tree.command(name="stop", description="Stop the sniper completely")
        async def stop(i: discord.Interaction):
            await self._run(i, s.cmd_stop, self._action("Stopping", ("Stopping",), color=GREY))

        @tree.command(name="balance", description="Current Robux balance and spend this run")
        async def balance(i: discord.Interaction):
            await self._run(i, lambda: (s.cmd_balance(), s.snapshot())[1], self._balance)

        @tree.command(name="purchases", description="Last 5 purchases")
        async def purchases(i: discord.Interaction):
            await self._run(i, lambda: storage.recent_purchases(s.user_id), self._purchases)

        @tree.command(name="scanner", description="Turn the deal scanner on or off")
        async def scanner(i: discord.Interaction, on: bool):
            await self._run(i, lambda: s.cmd_scanner(on),
                            self._action("Deal scanner", ("Scanner on", "Scanner off")))

        all_commands = []  # captured now: after a per-server sync the global list is empty

        @tree.command(name="help", description="What each command does")
        async def help_cmd(i: discord.Interaction):
            def render(_):
                fields = [(f"/{c.name}", c.description, False) for c in sorted(all_commands, key=lambda c: c.name)]
                return self.embed("Sniper commands", "Only owners can use these. Dry run and the spend cap can "
                                  "only be changed in the app.", BLUE, fields), None
            await self._run(i, lambda: "", render)

        all_commands.extend(tree.get_commands())


def start(sniper, token: str, owner_ids: list[int], guild_ids: list[int] | None = None) -> SniperBot:
    """Start the bot on a background thread; the sniper keeps the main thread.
    Point it at a new sniper later with bot.sniper = new_sniper."""
    bot = SniperBot(sniper, owner_ids, guild_ids)

    def runner():
        try:
            asyncio.run(bot.start(token))
        except discord.LoginFailure:
            log("[discord] bad bot token: the bot is offline (the sniper keeps running)")
        except Exception as e:
            log(f"[discord] bot stopped: {e!r} (the sniper keeps running)")

    t = threading.Thread(target=runner, name="discord-bot", daemon=True)
    t.start()
    bot.thread = t
    return bot
