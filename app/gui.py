#!/usr/bin/env python3
"""
Roblox limited sniper: window version.

    python app/gui.py              uses config/config.json
    python app/gui.py test.json    uses another config file (looked up in config/)

Or double-click "Limited-Sniper GUI.exe" to open it without a console window.
It runs exactly the same sniper as sniper.py (same safeguards, same
purchases.log), just with buttons instead of a terminal.

Your cookie is only kept in memory while the window is open. It's never saved.
The webhook URL and bot token are kept in the .env file, not in config.json.
"""

from __future__ import annotations

import os
import queue
import re
import sys
import threading
import time
import traceback
import webbrowser
from collections import deque
from pathlib import Path

import tkinter as tk
from tkinter import messagebox, ttk

import requests

from sniper_core import api, cookies as cookiesmod, envfile, logbus, storage
from sniper_core import config as cfgmod
from sniper_core.alerts import duration
from sniper_core.constants import (CATALOG_DETAILS, DISCORD_BOT_DEFAULTS, ASSETS_DIR, NOTIFY_DEFAULTS,
                                   PROXY_DEFAULTS, SCANNER_DEFAULTS, TOP_DEFAULTS)
from sniper_core.engine import Sniper
from sniper_core.errors import ConfigError, StopSniper

APP_TITLE = "pancake fan club"         # window title bar and pop-ups
HEADER_TITLE = "Limited-Sniper"      # big title inside the window

# ---- colours ---------------------------------------------------------------
BG = "#0f1115"
PANEL = "#161920"
CARD = "#1d2129"
FIELD = "#252a34"
BORDER = "#2c323e"
TEXT = "#e8eaef"
MUTED = "#8b94a5"
ACCENT = "#5865F2"
ACCENT_HOVER = "#4752c4"
GREEN = "#57F287"
RED = "#ED4245"
YELLOW = "#FEE75C"
GREY = "#99AAB5"

FONT = ("Segoe UI", 10)
FONT_BOLD = ("Segoe UI Semibold", 10)
FONT_TITLE = ("Segoe UI Semibold", 16)
FONT_BIG = ("Segoe UI Semibold", 17)
FONT_MONO = ("Consolas", 10)


def catalog_url(asset_id) -> str:
    return f"https://www.roblox.com/catalog/{asset_id}"


def parse_asset_id(text: str) -> int | None:
    """Accepts 1365767 or a catalog link like roblox.com/catalog/1365767/Name."""
    text = (text or "").strip()
    m = re.search(r"/catalog/(\d+)", text) or re.fullmatch(r"(\d+)", text)
    return int(m.group(1)) if m else None


def money(v) -> str:
    return "?" if v is None else f"R${v:,}"


HIDDEN = "•••••"
# settings fields that are masked in anonymous mode (webhook URL and bot token are always masked)
SENSITIVE_SETTINGS = {("webhook_ping_user_id",), ("discord_bot", "owner_ids"), ("discord_bot", "guild_ids")}


# ---- settings form ---------------------------------------------------------
# (path in config.json, label, kind, hint)
SETTINGS = [
    ("Buying", [
        (("dry_run",), "Dry run (pretend to buy, nothing is spent)", "bool", ""),
        (("poll_interval_seconds",), "Check every (seconds)", "float", "2 is a good balance. Minimum 1."),
        (("max_total_spend",), "Spend cap per run (R$)", "int", "Hard limit: it never spends more than this per start."),
        (("keep_min_balance",), "Never go below this balance (R$)", "int", "0 = off"),
        (("max_owned",), "Stop once I own this many of an item", "int", "0 = off. Items can override this."),
        (("skip_projected",), "Skip projected items (fake-inflated RAP)", "bool", ""),
        (("rap_source",), "RAP source", "choice:rolimons|roblox", "Rolimons is more accurate."),
    ]),
    ("Discord alerts", [
        (("discord_webhook",), "Webhook URL", "env:DISCORD_WEBHOOK", "Saved in .env, not config.json. Empty = no alerts."),
        (("webhook_ping_everyone",), "Ping @everyone on purchases and errors", "bool", ""),
        (("webhook_ping_user_id",), "Also ping this Discord user id", "str", "Right-click your name in Discord > Copy User ID."),
        (("webhook_embeds",), "Rich embeds (off = plain text)", "bool", ""),
        (("webhook_username",), "Webhook name", "str", "Name shown on alerts. Empty = the name set in Discord."),
        (("webhook_avatar",), "Use my icon as the webhook's picture", "bool", "Uploads the embed icon to the webhook once, at start."),
        (("embed_footer_text",), "Embed footer text", "str", ""),
        (("embed_icon",), "Embed footer icon", "str", "PNG file in this folder."),
        (("notify", "start"), "Alert: sniper started", "bool", ""),
        (("notify", "stop"), "Alert: sniper stopped", "bool", ""),
        (("notify", "purchase"), "Alert: bought something", "bool", ""),
        (("notify", "lost_race"), "Alert: failed purchase / lost race", "bool", ""),
        (("notify", "missed_listing"), "Alert: listing gone before buying", "bool", ""),
        (("notify", "errors"), "Alert: errors (cookie expired, outage, crash)", "bool", ""),
        (("notify", "rate_limited"), "Alert: rate limited", "bool", ""),
        (("notify", "price_change"), "Alert: cheapest price changed", "bool", "Watched items: old and new price."),
        (("notify", "price_change_cooldown_seconds"), "Price alert cooldown (seconds)", "float", "Max one price alert per item per N seconds. 0 = every change."),
        (("notify", "heartbeat_hours"), "\"Still running\" alert every (hours)", "float", "0 = off"),
    ]),
    ("Deal scanner (checks every classic limited)", [
        (("scanner", "enabled"), "Scanner on", "bool", "Off by default. Watched items work without it."),
        (("scanner", "scan_interval_seconds"), "Full scan every (seconds)", "int", "Minimum 30."),
        (("scanner", "max_buys"), "Stop after this many scanner buys", "int", ""),
        (("scanner", "max_price_per_item"), "Max price for any scanner buy (R$)", "int", ""),
        (("scanner", "skip_projected"), "Skip projected items", "bool", ""),
        (("scanner", "cheap", "enabled"), "Buy anything cheap", "bool", ""),
        (("scanner", "cheap", "max_price"), "  ...at or under (R$)", "int", ""),
        (("scanner", "rap", "enabled"), "Buy items under their RAP", "bool", ""),
        (("scanner", "rap", "max_rap_ratio"), "  ...at or under this share of RAP", "float", "0.7 = 70% of RAP"),
        (("scanner", "rap", "min_rap"), "  ...only if RAP is at least (R$)", "int", ""),
        (("scanner", "blacklist_keywords"), "Skip names containing", "list", "Comma separated, e.g. headless, korblox"),
    ]),
    ("Discord bot (remote control)", [
        (("discord_bot", "enabled"), "Bot on", "bool", "Needs: python -m pip install discord.py"),
        (("discord_bot", "owner_ids"), "Owner Discord user ids", "ids", "Only these users can use the commands."),
        (("discord_bot", "guild_ids"), "Server ids", "envids:DISCORD_GUILD_IDS", "Saved in .env. Commands appear there instantly. Empty = global (slow)."),
        (("discord_bot", "token"), "Bot token", "env:DISCORD_BOT_TOKEN", "Saved in .env, not config.json."),
        (("discord_bot", "keep_running_when_idle"), "Stay online after everything is bought", "bool", ""),
    ]),
    ("Advanced", [
        (("anonymous_mode",), "Anonymous mode (hide your account on screen)", "bool",
         "Hides your username, user id, balance, Discord ids and Windows user folder. Also at the top of the window."),
        (("check_without_cookie",), "Price checks without your cookie", "bool", "Off (default): checks use your cookie, which gets a higher rate limit. On = limited by IP, needed for proxies."),
        (("proxies", "enabled"), "Use proxies for price checks", "bool", "Off by default (lower ban risk)."),
        (("proxies", "file"), "Proxy list file", "str", "One host:port per line."),
        (("cookie_env",), "Cookie environment variable", "str", "Only used when the cookie box is empty. Never saved by the app."),
        (("projection_threshold",), "Projected if RAP is this far over recent sales", "float", "Only for RAP source roblox."),
    ]),
]

DEFAULTS = {**TOP_DEFAULTS, "notify": NOTIFY_DEFAULTS, "scanner": SCANNER_DEFAULTS, "proxies": PROXY_DEFAULTS,
            "discord_bot": DISCORD_BOT_DEFAULTS}


def get_path(d: dict, path: tuple):
    for k in path:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def set_path(d: dict, path: tuple, value) -> None:
    for k in path[:-1]:
        d = d.setdefault(k, {})
    d[path[-1]] = value


class App(tk.Tk):
    def __init__(self, cfg_path: Path):
        super().__init__()
        self.cfg_path = cfg_path
        self.sniper: Sniper | None = None
        self.thread: threading.Thread | None = None
        self.bot = None
        self.closing = False
        self.state_text = "STOPPED"
        self.names: dict[int, str] = {}
        self.purchases_mtime = 0.0
        self.logq: queue.Queue = queue.Queue()
        self.uiq: queue.Queue = queue.Queue()
        self.log_lines: deque[str] = deque(maxlen=3000)  # unmasked, so anonymous mode can be switched off again
        logbus.add_sink(self.logq.put)

        self.title(APP_TITLE)
        self.anon = tk.BooleanVar(master=self, value=False)
        self.geometry("1180x780")
        self.minsize(980, 640)
        self.configure(bg=BG)
        self._set_icon()
        self._style()
        self._build()

        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.reload_items()
        self.load_settings()
        self.refresh_purchases(force=True)
        self.after(100, self._pump)
        self.after(500, self._tick)
        logbus.log(f"Ready. Config: {self.cfg_path.name}. Paste your cookie and press Start.")

    # ---- look ------------------------------------------------------------
    def _set_icon(self) -> None:
        self.icon_img = None
        png, ico = ASSETS_DIR / "icon.png", ASSETS_DIR / "icon.ico"
        try:
            if ico.exists() and sys.platform == "win32":
                self.iconbitmap(default=str(ico))
            if png.exists():
                self.icon_img = tk.PhotoImage(file=str(png))
                self.iconphoto(True, self.icon_img)
        except tk.TclError:
            pass

    def _style(self) -> None:
        st = ttk.Style(self)
        st.theme_use("clam")
        st.configure(".", background=BG, foreground=TEXT, fieldbackground=FIELD, bordercolor=BORDER,
                     lightcolor=BORDER, darkcolor=BORDER, troughcolor=PANEL, font=FONT, insertcolor=TEXT,
                     selectbackground=ACCENT, selectforeground="white")
        for name, bg in (("TFrame", BG), ("Card.TFrame", CARD), ("Panel.TFrame", PANEL)):
            st.configure(name, background=bg)
        st.configure("TLabel", background=BG, foreground=TEXT)
        st.configure("Muted.TLabel", background=BG, foreground=MUTED)
        st.configure("Panel.TLabel", background=PANEL, foreground=TEXT)
        st.configure("PanelMuted.TLabel", background=PANEL, foreground=MUTED)
        st.configure("Title.TLabel", background=PANEL, foreground=TEXT, font=FONT_TITLE)
        st.configure("Card.TLabel", background=CARD, foreground=TEXT)
        st.configure("CardMuted.TLabel", background=CARD, foreground=MUTED)
        st.configure("CardValue.TLabel", background=CARD, foreground=TEXT, font=FONT_BIG)
        st.configure("Section.TLabel", background=BG, foreground=TEXT, font=("Segoe UI Semibold", 12))

        st.configure("TButton", background=FIELD, foreground=TEXT, borderwidth=0, padding=(14, 7),
                     focuscolor=FIELD, relief="flat")
        st.map("TButton", background=[("disabled", CARD), ("active", BORDER)],
               foreground=[("disabled", "#555c6a")])
        st.configure("Accent.TButton", background=ACCENT, foreground="white", focuscolor=ACCENT,
                     font=FONT_BOLD)
        st.map("Accent.TButton", background=[("disabled", "#2e3354"), ("active", ACCENT_HOVER)],
               foreground=[("disabled", "#7c82a8")])
        st.configure("Danger.TButton", background="#8f2f31", foreground="white", focuscolor="#8f2f31",
                     font=FONT_BOLD)
        st.map("Danger.TButton", background=[("disabled", "#3a2526"), ("active", "#b23a3c")],
               foreground=[("disabled", "#7a5a5b")])

        st.configure("TEntry", fieldbackground=FIELD, foreground=TEXT, padding=6, borderwidth=0)
        st.map("TEntry", fieldbackground=[("disabled", CARD)], foreground=[("disabled", MUTED)])
        st.configure("TCombobox", fieldbackground=FIELD, background=FIELD, foreground=TEXT, arrowcolor=TEXT,
                     padding=5, borderwidth=0)
        st.map("TCombobox", fieldbackground=[("readonly", FIELD)], foreground=[("readonly", TEXT)],
               selectbackground=[("readonly", FIELD)], selectforeground=[("readonly", TEXT)])
        self.option_add("*TCombobox*Listbox.background", FIELD)
        self.option_add("*TCombobox*Listbox.foreground", TEXT)
        self.option_add("*TCombobox*Listbox.selectBackground", ACCENT)
        self.option_add("*TCombobox*Listbox.font", FONT)

        for name, bg in (("TCheckbutton", BG), ("Card.TCheckbutton", CARD), ("Panel.TCheckbutton", PANEL)):
            st.configure(name, background=bg, foreground=TEXT, indicatorbackground=FIELD,
                         indicatorforeground="white", focuscolor=bg, padding=3)
            st.map(name, background=[("active", bg)],
                   indicatorbackground=[("selected", ACCENT), ("active", BORDER)],
                   foreground=[("disabled", MUTED)])

        st.configure("TNotebook", background=BG, borderwidth=0, tabmargins=(12, 8, 12, 0),
                     bordercolor=BG, lightcolor=BG, darkcolor=BG)
        st.configure("TNotebook.Tab", background=BG, foreground=MUTED, padding=(18, 8), borderwidth=0,
                     font=FONT_BOLD, bordercolor=BG, lightcolor=BG, darkcolor=BG, focuscolor=BG)
        st.map("TNotebook.Tab", background=[("selected", CARD), ("active", PANEL)],
               foreground=[("selected", TEXT), ("active", TEXT)],
               lightcolor=[("selected", ACCENT)], expand=[("selected", (0, 0, 0, 0))])

        st.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT, rowheight=30,
                     borderwidth=0, font=FONT)
        st.map("Treeview", background=[("selected", ACCENT)], foreground=[("selected", "white")])
        st.configure("Treeview.Heading", background=PANEL, foreground=MUTED, borderwidth=0, relief="flat",
                     font=FONT_BOLD, padding=(8, 6))
        st.map("Treeview.Heading", background=[("active", PANEL)])
        st.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])

        st.configure("Vertical.TScrollbar", background=PANEL, troughcolor=CARD, bordercolor=CARD,
                     arrowcolor=MUTED, gripcount=0, relief="flat")
        st.map("Vertical.TScrollbar", background=[("active", BORDER)])

    # ---- layout ------------------------------------------------------------
    def _build(self) -> None:
        header = ttk.Frame(self, style="Panel.TFrame", padding=(16, 12))
        header.pack(fill="x")
        if self.icon_img is not None:
            self.small_icon = self.icon_img.subsample(max(1, self.icon_img.width() // 44))
            tk.Label(header, image=self.small_icon, bg=PANEL, bd=0).pack(side="left", padx=(0, 12))
        titles = ttk.Frame(header, style="Panel.TFrame")
        titles.pack(side="left")
        ttk.Label(titles, text=HEADER_TITLE, style="Title.TLabel").pack(anchor="w")
        self.subtitle = ttk.Label(titles, text="Not running", style="PanelMuted.TLabel")
        self.subtitle.pack(anchor="w")

        btns = ttk.Frame(header, style="Panel.TFrame")
        btns.pack(side="right")
        self.anon_check = ttk.Checkbutton(btns, text="Anonymous", variable=self.anon, style="Panel.TCheckbutton",
                                          command=self.toggle_anon)
        self.anon_check.pack(side="left", padx=(0, 14))
        self.pill =tk.Label(btns, text=" STOPPED ", bg=BORDER, fg=TEXT, font=FONT_BOLD, padx=12, pady=5)
        self.pill.pack(side="left", padx=(0, 14))
        self.start_btn = ttk.Button(btns, text="▶  Start", style="Accent.TButton", command=self.start)
        self.start_btn.pack(side="left", padx=4)
        self.pause_btn = ttk.Button(btns, text="⏸  Pause", command=self.toggle_pause, state="disabled")
        self.pause_btn.pack(side="left", padx=4)
        self.stop_btn = ttk.Button(btns, text="■  Stop", style="Danger.TButton", command=self.stop,
                                   state="disabled")
        self.stop_btn.pack(side="left", padx=4)

        self.nb = ttk.Notebook(self)
        self.nb.pack(fill="both", expand=True)
        self.tab_dash = ttk.Frame(self.nb, padding=14)
        self.tab_items = ttk.Frame(self.nb, padding=14)
        self.tab_settings = ttk.Frame(self.nb, padding=(14, 14, 0, 14))
        self.tab_purchases = ttk.Frame(self.nb, padding=14)
        self.nb.add(self.tab_dash, text="Dashboard")
        self.nb.add(self.tab_items, text="Items")
        self.nb.add(self.tab_settings, text="Settings")
        self.nb.add(self.tab_purchases, text="Purchases")
        self._build_dashboard()
        self._build_items()
        self._build_settings()
        self._build_purchases()

        bar = ttk.Frame(self, style="Panel.TFrame", padding=(14, 5))
        bar.pack(fill="x", side="bottom")
        self.statusbar = ttk.Label(bar, text="", style="PanelMuted.TLabel")
        self.statusbar.pack(side="left")

    def _card(self, parent, padding=12) -> ttk.Frame:
        return ttk.Frame(parent, style="Card.TFrame", padding=padding)

    def _tree(self, parent, columns: list[tuple[str, str, int, str]], height: int = 6) -> ttk.Treeview:
        wrap = ttk.Frame(parent, style="Card.TFrame")
        tree = ttk.Treeview(wrap, columns=[c[0] for c in columns], show="headings", height=height,
                            selectmode="browse")
        for key, label, width, anchor in columns:
            tree.heading(key, text=label, anchor=anchor)
            tree.column(key, width=width, anchor=anchor, stretch=key == columns[0][0])
        sb = ttk.Scrollbar(wrap, orient="vertical", command=tree.yview)
        tree.configure(yscrollcommand=sb.set)
        tree.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")
        tree.tag_configure("odd", background="#21252e")
        tree.tag_configure("good", foreground=GREEN)
        tree.tag_configure("bad", foreground=RED)
        tree.tag_configure("warn", foreground=YELLOW)
        tree.tag_configure("muted", foreground=MUTED)
        tree.wrap = wrap
        return tree

    # ---- dashboard -----------------------------------------------------------
    def _build_dashboard(self) -> None:
        t = self.tab_dash
        acct = self._card(t, padding=(14, 10))
        acct.pack(fill="x")
        ttk.Label(acct, text="Roblox cookie", style="Card.TLabel", font=FONT_BOLD).grid(row=0, column=0, sticky="w")
        self.cookie_var = tk.StringVar()
        self.cookie_entry = ttk.Entry(acct, textvariable=self.cookie_var, show="•", width=60)
        self.cookie_entry.grid(row=0, column=1, sticky="ew", padx=10)
        self.show_cookie = tk.BooleanVar(value=False)
        self.show_cookie_btn = ttk.Checkbutton(
            acct, text="Show", variable=self.show_cookie, style="Card.TCheckbutton",
            command=lambda: self.cookie_entry.configure(show="" if self.show_cookie.get() else "•"))
        self.show_cookie_btn.grid(row=0, column=2, sticky="w")
        self.dry_var_dash = tk.BooleanVar(value=True)
        self.dry_check = ttk.Checkbutton(acct, text="Dry run (pretend, buy nothing)", variable=self.dry_var_dash,
                                         style="Card.TCheckbutton", command=self.toggle_dry_run)
        self.dry_check.grid(row=0, column=3, sticky="e", padx=(16, 0))
        loader = ttk.Frame(acct, style="Card.TFrame")
        loader.grid(row=1, column=1, columnspan=4, sticky="w", padx=10, pady=(6, 0))
        ttk.Label(loader, text="Or load from browser:", style="CardMuted.TLabel").pack(side="left")
        self.browser_var = tk.StringVar(value="Firefox")
        self.browser_pick = ttk.Combobox(loader, textvariable=self.browser_var, state="readonly", width=10,
                                         values=[cookiesmod.display_name(b) for b in cookiesmod.BROWSERS])
        self.browser_pick.pack(side="left", padx=(6, 6))
        self.browser_btn = ttk.Button(loader, text="Load cookie", command=self.load_cookie_from_browser)
        self.browser_btn.pack(side="left")
        self.cookie_hint = ttk.Label(acct, text="", style="CardMuted.TLabel")
        self.cookie_hint.grid(row=2, column=1, columnspan=4, sticky="w", padx=10, pady=(4, 0))
        acct.columnconfigure(1, weight=1)

        stats = ttk.Frame(t)
        stats.pack(fill="x", pady=12)
        self.stat_vals = {}
        for i, (key, label) in enumerate((("mode", "Mode"), ("balance", "Balance"), ("spent", "Spent / cap"),
                                          ("checks", "Price checks"), ("rate", "Rate limits"),
                                          ("uptime", "Running for"))):
            c = self._card(stats, padding=(14, 10))
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 6, 0))
            stats.columnconfigure(i, weight=1, uniform="stat")
            ttk.Label(c, text=label.upper(), style="CardMuted.TLabel", font=("Segoe UI Semibold", 8)).pack(anchor="w")
            v = ttk.Label(c, text="-", style="CardValue.TLabel")
            v.pack(anchor="w", pady=(2, 0))
            self.stat_vals[key] = v

        head = ttk.Frame(t)
        head.pack(fill="x")
        ttk.Label(head, text="Watching", style="Section.TLabel").pack(side="left")
        self.scan_label = ttk.Label(head, text="", style="Muted.TLabel")
        self.scan_label.pack(side="right")
        self.watch = self._tree(t, [("name", "Item", 280, "w"), ("type", "Type", 90, "center"),
                                    ("limit", "Your limit", 120, "e"), ("cheapest", "Cheapest now", 140, "e"),
                                    ("rap", "RAP", 100, "e"), ("bought", "Bought", 80, "center")], height=5)
        self.watch.wrap.pack(fill="x", pady=(6, 12))
        self.watch.bind("<Double-1>", lambda e: self._open_selected(self.watch))

        lhead = ttk.Frame(t)
        lhead.pack(fill="x")
        ttk.Label(lhead, text="Log", style="Section.TLabel").pack(side="left")
        ttk.Button(lhead, text="Clear", command=self.clear_log).pack(side="right")
        logwrap = ttk.Frame(t, style="Card.TFrame")
        logwrap.pack(fill="both", expand=True, pady=(6, 0))
        self.logbox = tk.Text(logwrap, bg=CARD, fg=TEXT, insertbackground=TEXT, relief="flat", bd=0,
                              font=FONT_MONO, wrap="word", padx=12, pady=10, height=10,
                              selectbackground=ACCENT, highlightthickness=0)
        lsb = ttk.Scrollbar(logwrap, orient="vertical", command=self.logbox.yview)
        self.logbox.configure(yscrollcommand=lsb.set)
        self.logbox.pack(side="left", fill="both", expand=True)
        lsb.pack(side="right", fill="y")
        self.logbox.tag_configure("time", foreground=MUTED)
        self.logbox.tag_configure("good", foreground=GREEN)
        self.logbox.tag_configure("bad", foreground=RED)
        self.logbox.tag_configure("warn", foreground=YELLOW)
        self.logbox.tag_configure("info", foreground=TEXT)
        self.logbox.bind("<Key>", lambda e: None if e.state & 4 else "break")  # read-only, Ctrl+C still works

    def _log_tag(self, line: str) -> str:
        l = line.lower()
        if "bought " in l or "connection to roblox is back" in l or "bot online" in l:
            return "good"
        if any(w in l for w in ("rejected", "failed", "stopped:", "crashed", "unclear", "error:", "401",
                                "unknown", "bad bot token")):
            return "bad"
        if any(w in l for w in ("rate limited", "network error", "gone before", "dry run", "projected",
                                "couldn't", "skipping", "can't")):
            return "warn"
        return "info"

    def clear_log(self) -> None:
        self.log_lines.clear()
        self.logbox.delete("1.0", "end")

    def _render_log(self) -> None:
        """Redraw the whole log (after anonymous mode is switched on or off)."""
        self.logbox.delete("1.0", "end")
        for line in self.log_lines:
            self._insert_log(line)
        self.logbox.see("end")

    def _append_log(self, line: str) -> None:
        self.log_lines.append(line)
        at_end = self.logbox.yview()[1] > 0.98
        self._insert_log(line)
        lines = int(self.logbox.index("end-1c").split(".")[0])
        if lines > 4000:
            self.logbox.delete("1.0", f"{lines - 3000}.0")
        if at_end:
            self.logbox.see("end")

    def _insert_log(self, line: str) -> None:
        line = self._mask(line)
        if line.startswith("[") and "] " in line:
            stamp, msg = line.split("] ", 1)
            self.logbox.insert("end", stamp + "] ", "time")
            self.logbox.insert("end", msg + "\n", self._log_tag(msg))
        else:
            self.logbox.insert("end", line + "\n", self._log_tag(line))

    # ---- anonymous mode ------------------------------------------------------
    def _sensitive_values(self) -> list[str]:
        """Exact strings to hide: your Roblox account, Discord ids and Windows user folder."""
        vals = []
        sn = self.sniper
        if sn is not None:
            if sn.username and sn.username != "?":
                vals.append(sn.username)
            if sn.user_id and len(str(sn.user_id)) >= 5:  # short numbers would hit prices
                vals.append(str(sn.user_id))
        for path in SENSITIVE_SETTINGS:
            if path in self.setting_vars:
                vals += [x for x in re.split(r"[,\s]+", str(self.setting_vars[path][1].get())) if len(x) >= 5]
        home = str(Path.home())
        vals += [home, home.replace("\\", "/"), os.environ.get("USERNAME", "")]
        return sorted({v for v in vals if v and len(v) >= 3}, key=len, reverse=True)

    def _mask(self, text: str) -> str:
        if not self.anon.get() or not text:
            return text
        text = re.sub(r"Logged in as \S+ \(\d+\)", f"Logged in as {HIDDEN} ({HIDDEN})", text)
        text = re.sub(r"(?i)(balance:?\s*)R\$\s?[\d,]+", rf"\1R${HIDDEN}", text)
        text = re.sub(r"owners \[[^\]]*\]", f"owners [{HIDDEN}]", text)
        for v in self._sensitive_values():
            text = re.sub(rf"(?<![\w]){re.escape(v)}(?![\w])", HIDDEN, text)
        return text

    def toggle_anon(self) -> None:
        val = self.anon.get()
        try:
            raw = cfgmod.read_raw(self.cfg_path)
            raw["anonymous_mode"] = val
            cfgmod.write_raw(self.cfg_path, raw)
        except (ConfigError, OSError):
            pass  # still applies for this session
        if ("anonymous_mode",) in self.setting_vars:
            self.setting_vars[("anonymous_mode",)][1].set(val)
        self._apply_anon()

    def _apply_anon(self) -> None:
        hide = self.anon.get()
        if hide:
            self.show_cookie.set(False)
            self.cookie_entry.configure(show="•")
        self.show_cookie_btn.configure(state="disabled" if hide else "normal")
        for path in SENSITIVE_SETTINGS:
            w = self.setting_widgets.get(path)
            if w is not None:
                w.configure(show="•" if hide else "")
        self.statusbar.configure(text=f"Config: {self.cfg_path.name if hide else self.cfg_path}")
        sn = self.sniper
        if sn is not None and sn.username != "?" and self.thread and self.thread.is_alive():
            self.subtitle.configure(text=f"Logged in as {HIDDEN if hide else sn.username}")
        self._render_log()
        self.refresh_purchases(force=True)

    # ---- items ---------------------------------------------------------------
    def _build_items(self) -> None:
        t = self.tab_items
        top = ttk.Frame(t)
        top.pack(fill="x")
        ttk.Label(top, text="Items to snipe", style="Section.TLabel").pack(side="left")
        for text, cmd, style in (("Remove", self.remove_item, "TButton"), ("Open on Roblox", self.open_item, "TButton"),
                                 ("Edit", self.edit_item, "TButton"), ("+  Add item", self.add_item, "Accent.TButton")):
            ttk.Button(top, text=text, command=cmd, style=style).pack(side="right", padx=4)
        ttk.Label(t, text="Saved to config.json. While the sniper is running, changes apply right away "
                          "(the spend cap still applies).", style="Muted.TLabel").pack(anchor="w", pady=(4, 8))
        self.items_tree = self._tree(t, [("name", "Item", 280, "w"), ("asset", "Asset ID", 130, "center"),
                                         ("type", "Type", 90, "center"), ("price", "Max price", 110, "e"),
                                         ("rap", "Max % of RAP", 130, "e"), ("qty", "Buy", 60, "center"),
                                         ("owned", "Max owned", 110, "center"), ("status", "Status", 170, "w")],
                                     height=14)
        self.items_tree.wrap.pack(fill="both", expand=True)
        self.items_tree.bind("<Double-1>", lambda e: self.edit_item())

    def _raw_items(self) -> list[dict]:
        try:
            return list(cfgmod.read_raw(self.cfg_path).get("items", []))
        except ConfigError:
            return []

    def reload_items(self) -> None:
        tree = self.items_tree
        sel = tree.selection()
        tree.delete(*tree.get_children())
        snap = self.sniper.snapshot() if self.sniper and self.sniper.started else None
        watching = {i["asset_id"]: i for i in snap["items"]} if snap else {}
        past = storage.past_purchases(snap["user_id"] if snap else None)
        missing = []
        for n, raw in enumerate(self._raw_items()):
            try:
                aid = int(raw.get("asset_id"))
            except (TypeError, ValueError):
                continue
            if tree.exists(str(aid)):
                continue
            name = watching.get(aid, {}).get("name") or self.names.get(aid)
            if not name:
                missing.append(aid)
            mode = raw.get("mode", "resale")
            qty = int(raw.get("max_quantity", 1) or 1)
            done = sum(past.get(aid, (0, 0)))
            if snap and aid in watching:
                status, tag = "Watching", "good"
            elif done >= qty:
                status, tag = f"Done (bought {done})", "muted"
            elif snap:
                status, tag = "Not watched (see log)", "warn"
            else:
                status, tag = "Ready", ""
            ratio = raw.get("max_rap_ratio")
            tree.insert("", "end", iid=str(aid), tags=(tag, "odd") if n % 2 else (tag,), values=(
                name or "loading…", aid, "New drop" if mode == "drop" else "Resale",
                money(raw.get("max_price")) if raw.get("max_price") is not None else "-",
                f"{float(ratio) * 100:g}%" if ratio not in (None, "") else "-",
                qty, raw.get("max_owned") or "-", status))
        if sel and tree.exists(sel[0]):
            tree.selection_set(sel[0])
        if missing:
            threading.Thread(target=self._lookup_names, args=(missing,), daemon=True).start()

    def _lookup_names(self, ids: list[int]) -> None:
        """Item names for the table (public catalog, no cookie)."""
        try:
            resp = api.Checker().post_json(CATALOG_DETAILS, {"items": [{"itemType": "Asset", "id": i} for i in ids[:120]]})
            if resp.ok:
                for d in resp.json().get("data", []):
                    self.names[int(d["id"])] = d.get("name", "?")
        except Exception:
            pass
        for i in ids:
            self.names.setdefault(i, f"Item {i}")
        self.uiq.put(("items_changed",))

    def _selected_raw(self) -> dict | None:
        sel = self.items_tree.selection()
        if not sel:
            messagebox.showinfo(APP_TITLE, "Select an item first.", parent=self)
            return None
        aid = int(sel[0])
        return next((r for r in self._raw_items() if str(r.get("asset_id")) == str(aid)), None)

    def add_item(self) -> None:
        ItemDialog(self, "Add item", None, self._save_item)

    def edit_item(self) -> None:
        raw = self._selected_raw()
        if raw:
            ItemDialog(self, "Edit item", raw, self._save_item)

    def open_item(self) -> None:
        self._open_selected(self.items_tree)

    def _open_selected(self, tree: ttk.Treeview) -> None:
        sel = tree.selection()
        if sel:
            webbrowser.open(catalog_url(sel[0]))

    def _save_item(self, raw: dict, original_id: int | None) -> bool:
        """Save an item from the dialog. Returns False to keep the dialog open."""
        try:
            cfgmod.parse_item(raw)
        except ValueError as e:
            messagebox.showerror(APP_TITLE, str(e), parent=self)
            return False
        items = self._raw_items()
        aid = raw["asset_id"]
        if original_id != aid and any(str(r.get("asset_id")) == str(aid) for r in items):
            messagebox.showerror(APP_TITLE, f"{aid} is already in the list. Edit that one instead.", parent=self)
            return False
        idx = next((i for i, r in enumerate(items) if str(r.get("asset_id")) == str(original_id)), None)
        if idx is None:
            items.append(raw)
        else:
            items[idx] = raw
        self._write_items(items)
        sn = self.sniper
        if sn and sn.started and self.thread and self.thread.is_alive():
            # also apply it to the running sniper (it re-checks the item first)
            def apply():
                if original_id is not None and original_id != aid and sn._find(original_id):
                    sn.cmd_remove(original_id)
                return sn.cmd_update_raw(raw)
            self._remote(apply)
        return True

    def remove_item(self) -> None:
        raw = self._selected_raw()
        if not raw:
            return
        aid = int(raw["asset_id"])
        name = self.names.get(aid, str(aid))
        if not messagebox.askyesno(APP_TITLE, f"Stop sniping {name}?", parent=self):
            return
        self._write_items([r for r in self._raw_items() if str(r.get("asset_id")) != str(aid)])
        sn = self.sniper
        if sn and sn.started and self.thread and self.thread.is_alive():
            self._remote(lambda: sn.cmd_remove(aid) if sn._find(aid) else f"Removed {aid}.")

    def _write_items(self, items: list[dict]) -> None:
        try:
            raw = cfgmod.read_raw(self.cfg_path)
            raw["items"] = items
            cfgmod.write_raw(self.cfg_path, raw)
        except (ConfigError, OSError) as e:
            messagebox.showerror(APP_TITLE, f"Couldn't save: {e}", parent=self)
        self.reload_items()

    def _remote(self, fn) -> None:
        """Run a command on the sniper's thread without freezing the window."""
        sn = self.sniper

        def work():
            text = sn.submit(fn)
            logbus.log(re.sub(r"\*\*", "", text))
            self.uiq.put(("items_changed",))
        threading.Thread(target=work, daemon=True).start()

    # ---- settings ------------------------------------------------------------
    def _build_settings(self) -> None:
        t = self.tab_settings
        top = ttk.Frame(t, padding=(0, 0, 14, 8))
        top.pack(fill="x")
        ttk.Label(top, text="Settings", style="Section.TLabel").pack(side="left")
        ttk.Button(top, text="Save settings", style="Accent.TButton", command=self.save_settings).pack(side="right")
        ttk.Button(top, text="Undo changes", command=self.load_settings).pack(side="right", padx=8)
        self.settings_note = ttk.Label(top, text="", style="Muted.TLabel")
        self.settings_note.pack(side="right", padx=8)

        canvas = tk.Canvas(t, bg=BG, highlightthickness=0, bd=0)
        sb = ttk.Scrollbar(t, orient="vertical", command=canvas.yview)
        inner = ttk.Frame(canvas, padding=(0, 0, 14, 0))
        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        win = canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.bind("<Configure>", lambda e: canvas.itemconfigure(win, width=e.width))
        canvas.configure(yscrollcommand=sb.set)
        canvas.pack(side="left", fill="both", expand=True)
        sb.pack(side="right", fill="y")

        def wheel(e):
            canvas.yview_scroll(int(-e.delta / 120), "units")
        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        self.setting_vars: dict[tuple, tuple[str, tk.Variable]] = {}
        self.setting_widgets: dict[tuple, ttk.Entry] = {}
        for section, fields in SETTINGS:
            card = self._card(inner, padding=(16, 12))
            card.pack(fill="x", pady=(0, 12))
            ttk.Label(card, text=section, style="Card.TLabel", font=("Segoe UI Semibold", 12)).grid(
                row=0, column=0, columnspan=3, sticky="w", pady=(0, 6))
            for r, (path, label, kind, hint) in enumerate(fields, start=1):
                if kind == "bool":
                    var = tk.BooleanVar()
                    ttk.Checkbutton(card, text=label, variable=var, style="Card.TCheckbutton").grid(
                        row=r, column=0, columnspan=2, sticky="w", pady=2)
                else:
                    var = tk.StringVar()
                    ttk.Label(card, text=label, style="Card.TLabel").grid(row=r, column=0, sticky="w", pady=3)
                    if kind.startswith("choice:"):
                        w = ttk.Combobox(card, textvariable=var, values=kind.split(":", 1)[1].split("|"),
                                         state="readonly", width=34)
                    else:
                        secret = kind == "secret" or kind.startswith("env:")
                        wide = secret or kind in ("list", "ids", "str") or kind.startswith("envids:")
                        w = ttk.Entry(card, textvariable=var, width=46 if wide else 14,
                                      show="•" if secret else "")
                        self.setting_widgets[path] = w
                    w.grid(row=r, column=1, sticky="w", padx=12, pady=3)
                if hint:
                    ttk.Label(card, text=hint, style="CardMuted.TLabel").grid(row=r, column=2, sticky="w")
                self.setting_vars[path] = (kind, var)
            card.columnconfigure(2, weight=1)

    def load_settings(self) -> None:
        try:
            raw = cfgmod.read_raw(self.cfg_path)
        except ConfigError as e:
            messagebox.showerror(APP_TITLE, str(e), parent=self)
            return
        envfile.load()
        env_values = envfile.read()
        for path, (kind, var) in self.setting_vars.items():
            if kind.startswith("env:"):
                key = kind[4:]
                var.set(env_values.get(key) or os.environ.get(key, "") or (get_path(raw, path) or ""))
                continue
            if kind.startswith("envids:"):
                key = kind.split(":", 1)[1]
                value = env_values.get(key) or os.environ.get(key, "")
                try:
                    ids = cfgmod.parse_ids(value) if value else (get_path(raw, path) or [])
                    var.set(", ".join(str(x) for x in ids))
                except ValueError:
                    var.set(value)  # show it as typed so it can be fixed
                continue
            v = get_path(raw, path)
            if v is None:
                v = get_path(DEFAULTS, path)
            if kind == "bool":
                var.set(bool(v))
            elif kind in ("list", "ids"):
                var.set(", ".join(str(x) for x in (v or [])))
            else:
                var.set("" if v is None else str(v))
        self.dry_var_dash.set(bool(raw.get("dry_run", True)))
        self.cookie_env = raw.get("cookie_env", "ROBLOSECURITY")
        self._update_cookie_hint()
        self.settings_note.configure(text="")
        self.anon.set(bool(raw.get("anonymous_mode", False)))
        self._apply_anon()

    def _update_cookie_hint(self) -> None:
        if os.environ.get(self.cookie_env):
            text = f"Kept in memory only, never saved. Empty = use the {self.cookie_env} environment variable (found)."
        else:
            text = "Kept in memory only while the window is open. Never saved to disk."
        self.cookie_hint.configure(text=text)

    def load_cookie_from_browser(self) -> None:
        """Read .ROBLOSECURITY from the chosen browser (in a thread, so the window
        stays responsive). The cookie value is never logged or shown."""
        if self.thread and self.thread.is_alive():
            messagebox.showinfo(APP_TITLE, "Stop the sniper before loading a new cookie.", parent=self)
            return
        picked = self.browser_var.get()
        key = next((b for b in cookiesmod.BROWSERS if cookiesmod.display_name(b) == picked), picked.lower())
        self.browser_btn.configure(state="disabled", text="Loading…")

        def work():
            try:
                cookie = cookiesmod.from_browser(key)
                self.uiq.put(("cookie_loaded", cookie, picked))
            except cfgmod.ConfigError as e:
                self.uiq.put(("cookie_failed", str(e)))
            except Exception as e:  # never let a browser quirk crash the app
                self.uiq.put(("cookie_failed", f"Couldn't read {picked}: {e}"))

        threading.Thread(target=work, daemon=True).start()

    def _collect_settings(self) -> tuple[dict, dict]:
        """Returns (config.json contents, .env secrets) after checking them."""
        raw = cfgmod.read_raw(self.cfg_path)
        secrets: dict[str, str] = {}
        errors = []
        for path, (kind, var) in self.setting_vars.items():
            label = next(f[1] for _, fs in SETTINGS for f in fs if f[0] == path).strip(". ")
            v = var.get()
            if kind.startswith("env:"):
                secrets[kind[4:]] = str(v).strip()
                set_path(raw, path, "")  # secrets never go in config.json
                continue
            if kind.startswith("envids:"):
                try:
                    secrets[kind.split(":", 1)[1]] = ",".join(str(x) for x in cfgmod.parse_ids(v))
                except ValueError:
                    errors.append(f"{label}: numbers only, separated by commas")
                set_path(raw, path, [])  # kept in .env, not config.json
                continue
            try:
                if kind == "bool":
                    val = bool(v)
                elif kind == "int":
                    val = int(float(str(v).replace(",", "").strip() or 0))
                elif kind == "float":
                    val = float(str(v).strip() or 0)
                elif kind == "list":
                    val = [x.strip() for x in str(v).split(",") if x.strip()]
                elif kind == "ids":
                    val = [int(x.strip()) for x in str(v).split(",") if x.strip()]
                else:
                    val = str(v).strip()
            except ValueError:
                errors.append(f"{label}: must be a number")
                continue
            set_path(raw, path, val)
        if errors:
            raise ConfigError("\n".join(errors))
        hook = secrets.get(cfgmod.WEBHOOK_ENV, "")
        if hook and not hook.startswith(("https://discord.com/api/webhooks/", "https://discordapp.com/api/webhooks/",
                                         "https://ptb.discord.com/api/webhooks/", "https://canary.discord.com/api/webhooks/")):
            raise ConfigError("Webhook URL should start with https://discord.com/api/webhooks/")
        cfgmod.build_config(raw, self.cfg_path, require_items=False)  # same checks as at start
        return raw, secrets

    def save_settings(self) -> None:
        try:
            raw, secrets = self._collect_settings()
            cfgmod.write_raw(self.cfg_path, raw)
            current = envfile.read()
            for key, value in secrets.items():
                if current.get(key, "") != value:
                    envfile.save(key, value)
        except ConfigError as e:
            messagebox.showerror(APP_TITLE, f"Not saved:\n\n{e}", parent=self)
            return
        except OSError as e:
            messagebox.showerror(APP_TITLE, f"Couldn't write {self.cfg_path.name}: {e}", parent=self)
            return
        self.dry_var_dash.set(bool(raw.get("dry_run", True)))
        if self.anon.get() != bool(raw.get("anonymous_mode", False)):
            self.anon.set(bool(raw.get("anonymous_mode", False)))
            self._apply_anon()
        running = bool(self.thread and self.thread.is_alive())
        self.settings_note.configure(text="Saved." + (" Applies next time you press Start." if running else ""))
        logbus.log("Settings saved." + (" They apply next time you start." if running else ""))

    def toggle_dry_run(self) -> None:
        val = self.dry_var_dash.get()
        try:
            raw = cfgmod.read_raw(self.cfg_path)
            raw["dry_run"] = val
            cfgmod.write_raw(self.cfg_path, raw)
        except (ConfigError, OSError) as e:
            messagebox.showerror(APP_TITLE, f"Couldn't save: {e}", parent=self)
            return
        kind, var = self.setting_vars[("dry_run",)]
        var.set(val)
        logbus.log("Dry run ON: nothing will be bought." if val else
                   "Dry run OFF: the next start buys for real (you'll confirm with BUY).")

    # ---- purchases -------------------------------------------------------------
    def _build_purchases(self) -> None:
        t = self.tab_purchases
        top = ttk.Frame(t)
        top.pack(fill="x")
        ttk.Label(top, text="Purchase history", style="Section.TLabel").pack(side="left")
        self.show_all = tk.BooleanVar(value=False)
        ttk.Button(top, text="Refresh", command=lambda: self.refresh_purchases(force=True)).pack(side="right")
        ttk.Checkbutton(top, text="Show failed attempts and dry runs", variable=self.show_all,
                        command=lambda: self.refresh_purchases(force=True)).pack(side="right", padx=10)
        self.purchase_summary = ttk.Label(t, text="", style="Muted.TLabel")
        self.purchase_summary.pack(anchor="w", pady=(4, 8))
        self.ptree = self._tree(t, [("item", "Item", 300, "w"), ("time", "Time", 170, "center"),
                                    ("price", "Price", 110, "e"), ("result", "Result", 220, "w"),
                                    ("account", "Account", 120, "center")], height=16)
        self.ptree.wrap.pack(fill="both", expand=True)
        self.ptree.bind("<Double-1>", lambda e: self._open_purchase())
        self.ptree_ids: dict[str, int] = {}

    def _open_purchase(self) -> None:
        sel = self.ptree.selection()
        if sel and sel[0] in self.ptree_ids:
            webbrowser.open(catalog_url(self.ptree_ids[sel[0]]))

    def refresh_purchases(self, force: bool = False) -> None:
        try:
            mtime = storage.LOG_FILE.stat().st_mtime
        except OSError:
            mtime = 0.0
        if not force and mtime == self.purchases_mtime:
            return
        self.purchases_mtime = mtime
        labels = {"purchase": ("Bought", "good"), "purchase_failed": ("Failed / lost race", "bad"),
                  "purchase_unknown": ("Unclear: check inventory", "warn"), "dry_run": ("Dry run (not bought)", "muted")}
        evs = [e for e in storage.read_events() if e.get("type") in labels]
        if not self.show_all.get():
            evs = [e for e in evs if e.get("type") in ("purchase", "purchase_unknown")]
        self.ptree.delete(*self.ptree.get_children())
        self.ptree_ids.clear()
        me = self.sniper.snapshot() if self.sniper else None
        for n, e in enumerate(reversed(evs)):
            text, tag = labels[e["type"]]
            if e["type"] == "purchase_failed" and e.get("status"):
                text = f"{text} ({e['status']})"
            uid = e.get("user_id")
            acct = me["username"] if me and uid == me["user_id"] else (str(uid) if uid else "-")
            if self.anon.get() and acct != "-":
                acct = HIDDEN
            iid = self.ptree.insert("", "end", tags=(tag, "odd") if n % 2 else (tag,), values=(
                e.get("name", "?"), str(e.get("time", "?")).replace("T", "  "), money(e.get("price")), text, acct))
            if e.get("asset_id"):
                self.ptree_ids[iid] = int(e["asset_id"])
        bought = [e for e in storage.read_events() if e.get("type") == "purchase"]
        total = sum(int(e.get("price") or 0) for e in bought)
        self.purchase_summary.configure(text=f"{len(bought)} bought, R${total:,} spent in total. "
                                             f"Double-click a row to open the item.")

    # ---- start / stop ------------------------------------------------------------
    def start(self) -> None:
        if self.thread and self.thread.is_alive():
            return
        try:
            cfg = cfgmod.load_config(self.cfg_path)
        except ConfigError as e:
            messagebox.showerror(APP_TITLE, f"Can't start:\n\n{e}", parent=self)
            return
        raw_cookie = self.cookie_var.get().strip() or os.environ.get(cfg["cookie_env"], "")
        if not raw_cookie:
            messagebox.showerror(APP_TITLE, "Paste your .ROBLOSECURITY cookie in the box first.", parent=self)
            self.nb.select(self.tab_dash)
            self.cookie_entry.focus_set()
            return
        try:
            cookie = cfgmod.clean_cookie(raw_cookie)
        except ConfigError as e:
            messagebox.showerror(APP_TITLE, str(e), parent=self)
            return
        sn = Sniper(api.RobloxClient(cookie), cfg, confirm=self._confirm_from_worker)
        if cfg["discord_bot"]["enabled"]:
            try:
                if self.bot is None:
                    from sniper import start_discord_bot
                    self.bot = start_discord_bot(sn, cfg)
                else:
                    self.bot.sniper = sn
            except ConfigError as e:
                messagebox.showerror(APP_TITLE, f"Discord bot: {e}", parent=self)
                return
        elif self.bot is not None:
            self.bot.sniper = None
        self.sniper = sn
        self.thread = threading.Thread(target=self._worker, args=(sn,), name="sniper", daemon=True)
        self.thread.start()
        self._set_state("STARTING")

    def _worker(self, sn: Sniper) -> None:
        msg, serious = None, False
        try:
            sn.run()
        except StopSniper as e:
            msg, serious = str(e), "Not confirmed" not in str(e)
            logbus.log(f"STOPPED: {e}")
        except requests.HTTPError as e:
            code = e.response.status_code if e.response is not None else "?"
            msg = ("Roblox rejected the cookie (401). Log in again, copy a fresh cookie and paste it in."
                   if code == 401 else f"Roblox error {code}: {e}")
            serious = True
            logbus.log(f"STOPPED: {msg}")
        except requests.RequestException as e:
            msg, serious = f"Couldn't reach Roblox: {e}", True
            logbus.log(f"STOPPED: {msg}")
        except Exception as e:
            msg, serious = f"Crashed: {e!r}", True
            logbus.log(f"CRASHED: {e!r}")
            for line in traceback.format_exc().splitlines():
                logbus.log(line)
        finally:
            self.uiq.put(("ended", sn, msg, serious))

    def _confirm_from_worker(self, lines: list[str]) -> bool:
        """Called on the sniper thread: show the BUY dialog on the window's thread and wait."""
        ev, box = threading.Event(), {"ok": False}
        self.uiq.put(("confirm", lines, box, ev))
        while not ev.wait(0.25):
            if self.closing:
                return False
        return box["ok"]

    def stop(self) -> None:
        if self.sniper and self.thread and self.thread.is_alive():
            self.sniper.request_stop("stopped from the app")
            self._set_state("STOPPING")
            logbus.log("Stopping...")

    def toggle_pause(self) -> None:
        sn = self.sniper
        if not (sn and sn.started and self.thread and self.thread.is_alive()):
            return
        sn.paused = not sn.paused
        logbus.log("Paused: not checking prices or buying." if sn.paused else "Resumed.")

    def _set_state(self, state: str) -> None:
        self.state_text = state
        colors = {"STOPPED": (BORDER, TEXT), "STARTING": (ACCENT, "white"), "STOPPING": (BORDER, TEXT),
                  "LIVE": ("#2d7d46", "white"), "DRY RUN": ("#9a8a1f", "white"), "PAUSED": ("#9a8a1f", "white"),
                  "WAITING FOR BUY": (RED, "white")}
        bg, fg = colors.get(state, (BORDER, TEXT))
        self.pill.configure(text=f" {state} ", bg=bg, fg=fg)
        running = state not in ("STOPPED",)
        self.start_btn.configure(state="disabled" if running else "normal")
        self.stop_btn.configure(state="normal" if running and state != "STOPPING" else "disabled")
        self.pause_btn.configure(state="normal" if state in ("LIVE", "DRY RUN", "PAUSED") else "disabled",
                                 text="▶  Resume" if state == "PAUSED" else "⏸  Pause")
        self.cookie_entry.configure(state="disabled" if running else "normal")
        self.dry_check.configure(state="disabled" if running else "normal")

    # ---- confirm dialog --------------------------------------------------------------
    def _show_confirm(self, lines: list[str], box: dict, ev: threading.Event) -> None:
        self._set_state("WAITING FOR BUY")
        dlg = tk.Toplevel(self)
        dlg.title("Confirm live mode")
        dlg.configure(bg=BG)
        dlg.transient(self)
        dlg.resizable(False, False)
        frm = ttk.Frame(dlg, padding=20)
        frm.pack(fill="both", expand=True)
        tk.Label(frm, text="LIVE MODE: this will spend real Robux", bg=BG, fg=RED,
                 font=("Segoe UI Semibold", 13)).pack(anchor="w")
        card = self._card(frm, padding=12)
        card.pack(fill="x", pady=12)
        for line in lines:
            ttk.Label(card, text="•  " + self._mask(line), style="Card.TLabel", wraplength=520, justify="left").pack(anchor="w", pady=1)
        ttk.Label(frm, text="Type BUY to start:", style="TLabel").pack(anchor="w")
        var = tk.StringVar()
        ent = ttk.Entry(frm, textvariable=var, width=20, font=("Segoe UI Semibold", 12))
        ent.pack(anchor="w", pady=(4, 14))
        row = ttk.Frame(frm)
        row.pack(fill="x")
        go = ttk.Button(row, text="Start buying", style="Danger.TButton", state="disabled")
        go.pack(side="right")
        ttk.Button(row, text="Cancel", command=lambda: done(False)).pack(side="right", padx=8)

        def done(ok: bool):
            box["ok"] = ok
            ev.set()
            dlg.grab_release()
            dlg.destroy()
        go.configure(command=lambda: done(True))
        var.trace_add("write", lambda *a: go.configure(state="normal" if var.get().strip() == "BUY" else "disabled"))
        ent.bind("<Return>", lambda e: done(True) if var.get().strip() == "BUY" else None)
        dlg.protocol("WM_DELETE_WINDOW", lambda: done(False))
        dlg.bind("<Escape>", lambda e: done(False))
        self._center(dlg)
        dlg.grab_set()
        ent.focus_set()

    def _center(self, win: tk.Toplevel) -> None:
        win.update_idletasks()
        x = self.winfo_rootx() + (self.winfo_width() - win.winfo_width()) // 2
        y = self.winfo_rooty() + (self.winfo_height() - win.winfo_height()) // 3
        win.geometry(f"+{max(x, 0)}+{max(y, 0)}")

    # ---- event loop ---------------------------------------------------------------------
    def _pump(self) -> None:
        for _ in range(400):
            try:
                self._append_log(self.logq.get_nowait())
            except queue.Empty:
                break
        while True:
            try:
                msg = self.uiq.get_nowait()
            except queue.Empty:
                break
            kind = msg[0]
            if kind == "confirm":
                self._show_confirm(*msg[1:])
            elif kind == "cookie_loaded":
                _, cookie, picked = msg
                self.cookie_var.set(cookie)
                self.browser_btn.configure(state="normal", text="Load cookie")
                logbus.log(f"Loaded your Roblox cookie from {picked}.")
                self.cookie_hint.configure(text=f"Cookie loaded from {picked}. Kept in memory only, never saved. "
                                                f"Press Start.")
            elif kind == "cookie_failed":
                self.browser_btn.configure(state="normal", text="Load cookie")
                messagebox.showwarning(APP_TITLE, msg[1], parent=self)
                self._update_cookie_hint()
            elif kind == "items_changed":
                self.reload_items()
            elif kind == "ended":
                _, sn, text, serious = msg
                if sn is self.sniper:
                    self._set_state("STOPPED")
                    self.subtitle.configure(text=f"Stopped: {sn.finish_reason}" if sn.started else "Not running")
                    self.reload_items()
                    self.refresh_purchases(force=True)
                    if self.closing:
                        self.destroy()
                        return
                    if text and serious:
                        messagebox.showwarning(APP_TITLE, text, parent=self)
        self.after(100, self._pump)

    def _tick(self) -> None:
        sn = self.sniper
        alive = bool(self.thread and self.thread.is_alive())
        if sn is not None and alive:
            snap = sn.snapshot()
            if snap["started"] and self.state_text not in ("STOPPING",):
                state = "PAUSED" if snap["paused"] else ("DRY RUN" if snap["dry_run"] else "LIVE")
                if state != self.state_text:
                    self._set_state(state)
                    self.reload_items()
            if snap["username"] != "?":
                self.subtitle.configure(text=f"Logged in as {HIDDEN if self.anon.get() else snap['username']}")
            self._show_snapshot(snap)
        elif sn is None:
            self._show_snapshot(None)
        self.refresh_purchases()
        self.after(500, self._tick)

    def _show_snapshot(self, snap: dict | None) -> None:
        v = self.stat_vals
        if not snap:
            dry = self.dry_var_dash.get()
            v["mode"].configure(text="Dry run" if dry else "Live", foreground=YELLOW if dry else GREEN)
            for k in ("balance", "spent", "checks", "rate", "uptime"):
                v[k].configure(text="-")
            return
        v["mode"].configure(text="Dry run" if snap["dry_run"] else "Live",
                            foreground=YELLOW if snap["dry_run"] else GREEN)
        if not snap["user_id"]:
            v["balance"].configure(text="-")
        else:
            v["balance"].configure(text=f"R${HIDDEN}" if self.anon.get() else money(snap["balance"]))
        v["spent"].configure(text=f"{snap['spent']:,} / {snap['cap']:,}")
        v["checks"].configure(text=f"{snap['checks']:,}")
        v["rate"].configure(text=str(snap["rate_limits"]), foreground=YELLOW if snap["rate_limits"] else TEXT)
        v["uptime"].configure(text=duration(snap["uptime"]) if snap["started"] else "-")

        tree = self.watch
        rows = {str(i["asset_id"]): i for i in snap["items"]}
        for iid in tree.get_children():
            if iid not in rows:
                tree.delete(iid)
        for n, (iid, i) in enumerate(rows.items()):
            cheap, limit = i["cheapest"], i["limit"]
            tag = "good" if cheap is not None and limit is not None and cheap <= limit else ""
            vals = (i["name"] + ("  [projected]" if i["projected"] else ""),
                    "New drop" if i["mode"] == "drop" else "Resale",
                    money(limit) if limit is not None else "skipped", money(cheap),
                    money(i["rap"]) if i["rap"] else "-", f"{i['bought']} / {i['max_quantity']}")
            tags = (tag, "odd") if n % 2 else (tag,)
            if tree.exists(iid):
                tree.item(iid, values=vals, tags=tags)
            else:
                tree.insert("", "end", iid=iid, values=vals, tags=tags)
        sc = snap["scanner"]
        if sc["enabled"]:
            prog = (f"scanning {sc['checked']:,}/{sc['total']:,}" if sc["queued"] else "waiting for next scan")
            self.scan_label.configure(text=f"Deal scanner: {prog}, {sc['buys']}/{sc['max_buys']} bought"
                                      + ("" if sc["active"] else " (finished)"))
        else:
            self.scan_label.configure(text="")

    def on_close(self) -> None:
        if self.thread and self.thread.is_alive():
            if not messagebox.askyesno(APP_TITLE, "The sniper is running. Stop it and close?", parent=self):
                return
            self.closing = True
            self.sniper.request_stop("app closed")
            self._set_state("STOPPING")
            self.after(15000, self.destroy)  # don't hang forever if Roblox is slow
            return
        self.destroy()


class ItemDialog(tk.Toplevel):
    MODES = {"Resale (buy from sellers)": "resale", "New drop (buy first-hand)": "drop"}

    def __init__(self, app: App, title: str, raw: dict | None, on_save):
        super().__init__(app)
        self.app, self.on_save = app, on_save
        self.original_id = int(raw["asset_id"]) if raw else None
        self.title(title)
        self.configure(bg=BG)
        self.transient(app)
        self.resizable(False, False)
        raw = raw or {"max_quantity": 1}
        frm = ttk.Frame(self, padding=20)
        frm.pack(fill="both", expand=True)

        self.vars = {}
        rows = [
            ("asset", "Item link or ID", str(raw.get("asset_id", "")), "Paste the roblox.com/catalog/... link"),
            ("mode", "Type", next(k for k, v in self.MODES.items() if v == raw.get("mode", "resale")), ""),
            ("price", "Max price (R$)", str(raw.get("max_price", "")), "Most Robux you'll pay for one"),
            ("rap", "Max % of RAP (optional)",
             f"{float(raw['max_rap_ratio']) * 100:g}" if raw.get("max_rap_ratio") not in (None, "") else "",
             "e.g. 80 = never pay more than 80% of RAP"),
            ("qty", "How many to buy", str(raw.get("max_quantity", 1)), ""),
            ("owned", "Stop once I own (0 = off)", str(raw.get("max_owned", 0)), "Counts copies already in your inventory"),
        ]
        for r, (key, label, val, hint) in enumerate(rows):
            ttk.Label(frm, text=label).grid(row=r * 2, column=0, sticky="w", pady=(6 if r else 0, 0))
            var = tk.StringVar(value=val)
            if key == "mode":
                w = ttk.Combobox(frm, textvariable=var, values=list(self.MODES), state="readonly", width=40)
            else:
                w = ttk.Entry(frm, textvariable=var, width=44)
            w.grid(row=r * 2 + 1, column=0, sticky="w")
            if hint:
                ttk.Label(frm, text=hint, style="Muted.TLabel").grid(row=r * 2 + 1, column=1, sticky="w", padx=10)
            self.vars[key] = var
            if r == 0:
                w.focus_set()
        btns = ttk.Frame(frm)
        btns.grid(row=99, column=0, columnspan=2, sticky="e", pady=(18, 0))
        ttk.Button(btns, text="Save", style="Accent.TButton", command=self.save).pack(side="right")
        ttk.Button(btns, text="Cancel", command=self.destroy).pack(side="right", padx=8)
        self.bind("<Return>", lambda e: self.save())
        self.bind("<Escape>", lambda e: self.destroy())
        app._center(self)
        self.grab_set()

    def save(self) -> None:
        v = {k: var.get().strip() for k, var in self.vars.items()}
        aid = parse_asset_id(v["asset"])
        if aid is None:
            messagebox.showerror(APP_TITLE, "Paste the item's catalog link or its ID number.", parent=self)
            return
        try:
            raw = {"asset_id": aid, "max_quantity": int(v["qty"] or 1)}
            if v["price"]:
                raw["max_price"] = int(v["price"].replace(",", ""))
            if v["rap"]:
                raw["max_rap_ratio"] = round(float(v["rap"].rstrip("%")) / 100, 4)
            if int(v["owned"] or 0):
                raw["max_owned"] = int(v["owned"])
        except ValueError:
            messagebox.showerror(APP_TITLE, "Price, % of RAP, quantity and owned must be numbers.", parent=self)
            return
        mode = self.MODES[v["mode"]]
        if mode != "resale":
            raw["mode"] = mode
        if self.on_save(raw, self.original_id):
            self.destroy()


def _windows_setup() -> None:
    if sys.platform != "win32":
        return
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("PancakeFanClub.LimitedSniper")  # taskbar icon
        ctypes.windll.shcore.SetProcessDpiAwareness(1)  # sharp text on high-DPI screens
    except Exception:
        pass


def main() -> None:
    cfg_path = cfgmod.config_path(sys.argv[1] if len(sys.argv) > 1 else None)
    _windows_setup()
    if not cfg_path.exists():
        example = cfgmod.CONFIG_DIR / "config.example.json"
        root = tk.Tk()
        root.withdraw()
        messagebox.showerror(APP_TITLE, f"No {cfg_path.name} found in {cfg_path.parent}.\n\nCopy {example.name} to {cfg_path.name} first.")
        return
    App(cfg_path).mainloop()


if __name__ == "__main__":
    main()
