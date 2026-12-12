#!/usr/bin/env python3
"""
Roblox limited sniper: terminal version.

    python app/sniper.py                      uses config/config.json
    python app/sniper.py test.json            uses another config file (looked up in config/)
    python app/sniper.py --from-browser firefox   reads the cookie from a browser instead of asking

Or double-click "Limited-Sniper.exe". For the window version, double-click
"Limited-Sniper GUI.exe" (or run app/gui.py).
The actual sniper lives in the sniper_core folder; both versions share it.
"""

from __future__ import annotations

import sys
import time  # noqa: F401  (kept so tests can patch sniper.time)
from pathlib import Path

import requests

from sniper_core import alerts, api, config, constants, engine, envfile, market, remote, scanner, storage  # noqa: F401
from sniper_core.api import Checker, RobloxClient  # noqa: F401
from sniper_core.config import Item, bot_token, config_path, load_config, parse_item, read_cookie  # noqa: F401
from sniper_core.constants import CATALOG_DETAILS, HERE  # noqa: F401
from sniper_core.engine import Sniper
from sniper_core.errors import ConfigError, RateLimited, StopSniper  # noqa: F401
from sniper_core.logbus import log


def start_discord_bot(sniper: Sniper, cfg: dict):
    """Start the optional Discord bot (returns it, or None when it's off)."""
    bot = cfg["discord_bot"]
    if not bot["enabled"]:
        return None
    token = bot_token(cfg)
    try:
        import discord_bot
    except ImportError as e:
        raise ConfigError(f"Discord bot needs discord.py: python -m pip install discord.py ({e})") from None
    return discord_bot.start(sniper, token, bot["owner_ids"], bot["guild_ids"])


def main() -> None:
    args = sys.argv[1:]
    browser = None
    for a in list(args):
        if a.startswith("--from-browser"):
            browser = a.split("=", 1)[1] if "=" in a else (args[args.index(a) + 1] if args.index(a) + 1 < len(args) else "")
            break
    positional = [a for a in args if not a.startswith("--") and a != browser]
    cfg_path = config_path(positional[0] if positional else None)
    try:
        cfg = load_config(cfg_path)
        client = RobloxClient(read_cookie(cfg["cookie_env"], browser=browser))
        sniper = Sniper(client, cfg)
        start_discord_bot(sniper, cfg)
    except ConfigError as e:
        sys.exit(str(e))
    try:
        sniper.run()
    except KeyboardInterrupt:
        log("Stopped.")
    except StopSniper as e:
        log(f"STOPPED: {e}")
        sys.exit(1)
    except requests.HTTPError as e:
        code = e.response.status_code if e.response is not None else "?"
        if code == 401:
            sys.exit("Roblox rejected the cookie (401). Log in again and copy a fresh one.")
        raise


if __name__ == "__main__":
    main()
