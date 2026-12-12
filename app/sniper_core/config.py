"""Loading, checking and saving config.json, and reading the cookie."""

from __future__ import annotations

import copy
import getpass
import json
import os
from dataclasses import dataclass
from pathlib import Path

from .constants import (CONFIG_DIR, DISCORD_BOT_DEFAULTS, NOTIFY_DEFAULTS, PROXY_DEFAULTS, SCANNER_DEFAULTS,
                        TOP_DEFAULTS)
from . import envfile
from .errors import ConfigError
from .logbus import log

WEBHOOK_ENV = "DISCORD_WEBHOOK"
GUILD_IDS_ENV = "DISCORD_GUILD_IDS"


def parse_ids(text: str) -> list[int]:
    """'123, 456' -> [123, 456]. Raises ValueError on anything that isn't a number."""
    return [int(x.strip()) for x in str(text or "").split(",") if x.strip()]
DEFAULT_CONFIG = CONFIG_DIR / "config.json"


def config_path(arg: str | None = None) -> Path:
    """The config file to use: config/config.json by default. A name like
    "test.json" is looked up in the config folder if it isn't a path that exists."""
    if not arg:
        return DEFAULT_CONFIG
    p = Path(arg)
    if not p.exists() and not p.is_absolute() and (CONFIG_DIR / p).exists():
        p = CONFIG_DIR / p
    return p.resolve()


@dataclass
class Item:
    asset_id: int
    max_price: int | None
    max_rap_ratio: float | None
    max_quantity: int
    mode: str = "resale"          # "resale" (buy from resellers) or "drop" (buy a new UGC release)
    max_owned: int = 0            # stop once you own this many copies (0 = use global / off)
    name: str = "?"
    collectible_id: str | None = None
    rap: int | None = None
    projected: bool = False
    bought: int = 0
    owned: int = 0
    product_id: str | None = None  # drop mode: collectibleProductId


def parse_item(raw: dict) -> Item:
    try:
        it = Item(
            asset_id=int(raw["asset_id"]),
            max_price=int(raw["max_price"]) if raw.get("max_price") not in (None, "") else None,
            max_rap_ratio=float(raw["max_rap_ratio"]) if raw.get("max_rap_ratio") not in (None, "") else None,
            max_quantity=int(raw.get("max_quantity", 1)),
            mode=raw.get("mode", "resale"),
            max_owned=int(raw.get("max_owned", 0) or 0),
        )
    except (KeyError, TypeError, ValueError) as e:
        raise ValueError(f"Item {raw.get('asset_id', '?')}: {e}") from None
    if it.mode not in ("resale", "drop"):
        raise ValueError(f'Item {it.asset_id}: mode must be "resale" or "drop".')
    if it.mode == "drop" and it.max_price is None:
        raise ValueError(f"Item {it.asset_id}: drop items need max_price (use 0 for free items).")
    if it.max_price is None and it.max_rap_ratio is None:
        raise ValueError(f"Item {it.asset_id}: set max_price, max_rap_ratio or both.")
    if it.max_price is not None and it.max_price < 0:
        raise ValueError(f"Item {it.asset_id}: max_price can't be negative.")
    if it.max_quantity < 1:
        raise ValueError(f"Item {it.asset_id}: max_quantity must be at least 1.")
    return it


def item_to_raw(it: Item) -> dict:
    entry: dict = {"asset_id": it.asset_id, "max_quantity": it.max_quantity}
    if it.max_price is not None:
        entry["max_price"] = it.max_price
    if it.max_rap_ratio is not None:
        entry["max_rap_ratio"] = it.max_rap_ratio
    if it.mode != "resale":
        entry["mode"] = it.mode
    if it.max_owned:
        entry["max_owned"] = it.max_owned
    return entry


def read_raw(path: Path) -> dict:
    """config.json exactly as written (no defaults filled in)."""
    path = Path(path)
    if not path.exists():
        raise ConfigError(f"Config not found: {path}\nCopy config\\config.example.json to config\\config.json and edit it.")
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise ConfigError(f"{path.name} isn't valid JSON: {e}") from None
    if not isinstance(raw, dict):
        raise ConfigError(f"{path.name} must contain a JSON object.")
    return raw


def write_raw(path: Path, raw: dict) -> None:
    """Save config.json safely (write a temp file, then swap it in)."""
    path = Path(path)
    clean = {k: v for k, v in raw.items() if not k.startswith("_")}
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(clean, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_config(path: Path) -> dict:
    path = Path(path)
    envfile.load()  # secrets from .env (cookie, webhook, bot token)
    return build_config(read_raw(path), path)


def build_config(raw: dict, path: Path, require_items: bool = True) -> dict:
    """Fill in defaults and check everything. Raises ConfigError.
    require_items=False skips the "nothing to watch" check (used when the GUI
    saves settings; starting still needs something to watch)."""
    cfg = copy.deepcopy(raw)
    cfg["_path"] = str(path)
    for k, v in TOP_DEFAULTS.items():
        cfg.setdefault(k, v)
    # The webhook URL is a secret: DISCORD_WEBHOOK in .env wins over config.json
    cfg["discord_webhook"] = os.environ.get(WEBHOOK_ENV) or cfg["discord_webhook"]
    name = str(cfg.get("webhook_username") or "").strip().lower()
    if any(w in name for w in ("discord", "clyde")):
        raise ConfigError("Webhook name can't contain \"discord\" or \"clyde\" (Discord refuses those).")
    cfg["notify"] = {**NOTIFY_DEFAULTS, **cfg.get("notify", {})}
    try:
        if float(cfg["notify"]["price_change_cooldown_seconds"] or 0) < 0:
            raise ValueError
    except (TypeError, ValueError):
        raise ConfigError("notify.price_change_cooldown_seconds must be 0 or more.") from None

    sc_raw = cfg.get("scanner", {})
    sc = {**SCANNER_DEFAULTS, **sc_raw}
    sc["cheap"] = {**SCANNER_DEFAULTS["cheap"], **sc_raw.get("cheap", {})}
    sc["rap"] = {**SCANNER_DEFAULTS["rap"], **sc_raw.get("rap", {})}
    sc["blacklist_keywords"] = [k.lower() for k in sc["blacklist_keywords"] if k.strip()]
    cfg["scanner"] = sc

    px = {**PROXY_DEFAULTS, **cfg.get("proxies", {})}
    plist = [p.strip() for p in px["list"] if p.strip()]
    if px["file"]:
        pf = Path(px["file"])
        if not pf.is_absolute():
            pf = Path(path).parent / pf
        if not pf.exists():
            raise ConfigError(f"proxies.file not found: {pf}")
        plist += [ln.strip() for ln in pf.read_text(encoding="utf-8").splitlines()
                  if ln.strip() and not ln.strip().startswith("#")]
    px["list"] = plist
    cfg["proxies"] = px

    cfg["discord_bot"] = {**DISCORD_BOT_DEFAULTS, **cfg.get("discord_bot", {})}
    try:
        cfg["discord_bot"]["owner_ids"] = [int(x) for x in cfg["discord_bot"]["owner_ids"]]
    except (TypeError, ValueError):
        raise ConfigError("discord_bot.owner_ids must be Discord user id numbers.") from None
    try:
        # Server ids live in .env (DISCORD_GUILD_IDS=123,456); config.json is the fallback
        env_guilds = parse_ids(os.environ.get(GUILD_IDS_ENV, ""))
        cfg["discord_bot"]["guild_ids"] = env_guilds or [int(x) for x in cfg["discord_bot"]["guild_ids"]]
    except (TypeError, ValueError):
        raise ConfigError(f"Server ids ({GUILD_IDS_ENV} in .env) must be Discord server id numbers, "
                          f"separated by commas.") from None

    if cfg["rap_source"] not in ("rolimons", "roblox"):
        raise ConfigError('rap_source must be "rolimons" or "roblox".')
    if cfg["max_total_spend"] <= 0:
        raise ConfigError("Set max_total_spend to a positive Robux amount (a hard cap for this run).")
    if cfg["poll_interval_seconds"] < 1:
        raise ConfigError("poll_interval_seconds must be at least 1.")
    if px["enabled"]:
        if not cfg["check_without_cookie"]:
            raise ConfigError("proxies need check_without_cookie: true (your cookie is never sent through proxies).")
        if not px["list"]:
            raise ConfigError("proxies.enabled is true but no proxies were given (list or file).")
    if sc["enabled"]:
        if sc["max_price_per_item"] <= 0 or sc["max_buys"] <= 0:
            raise ConfigError("scanner: max_price_per_item and max_buys must be positive.")
        if sc["scan_interval_seconds"] < 30:
            raise ConfigError("scanner: scan_interval_seconds must be at least 30.")
        if not (sc["cheap"]["enabled"] or sc["rap"]["enabled"]):
            raise ConfigError("scanner: enable cheap, rap, or both.")
    bot = cfg["discord_bot"]
    if bot["enabled"] and not bot["owner_ids"]:
        raise ConfigError("discord_bot: add your Discord user id to owner_ids (nobody else can use the commands).")
    if require_items and not cfg.get("items") and not sc["enabled"] and not bot["enabled"]:
        raise ConfigError("No items to watch (and the scanner and Discord bot are off).")

    items = []
    for raw_item in cfg.get("items", []):
        try:
            items.append(parse_item(raw_item))
        except ValueError as e:
            raise ConfigError(str(e)) from None
    cfg["items"] = items
    return cfg


def clean_cookie(value: str) -> str:
    cookie = (value or "").strip().strip(";")
    if cookie.startswith(".ROBLOSECURITY="):
        cookie = cookie[len(".ROBLOSECURITY="):]
    if not cookie.startswith("_|WARNING"):
        raise ConfigError("That doesn't look like a .ROBLOSECURITY cookie value.")
    return cookie


def read_cookie(env_name: str = "ROBLOSECURITY", browser: str | None = None) -> str:
    """Terminal version: cookie from a browser (if given), else an environment
    variable, else asked for (hidden). Never saved."""
    if browser:
        from . import cookies  # lazy: only needs browser-cookie3 when used
        cookie = cookies.from_browser(browser)
        log(f"Loaded your Roblox cookie from {cookies.display_name(browser)}.")
        return cookie
    cookie = os.environ.get(env_name) or getpass.getpass(
        f"Paste your .ROBLOSECURITY cookie (hidden){'' if env_name == 'ROBLOSECURITY' else f' for {env_name}'}: ")
    return clean_cookie(cookie)


def bot_token(cfg: dict) -> str:
    bot = cfg["discord_bot"]
    token = os.environ.get(bot["token_env"]) or bot["token"]
    if not token:
        raise ConfigError(f"discord_bot is on but no token: add {bot['token_env']}=your-token to the .env file "
                          f"(or paste it in the app's Settings).")
    return token
