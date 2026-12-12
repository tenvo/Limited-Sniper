"""Roblox endpoints, timings and config defaults, kept in one place so they are
easy to fix if Roblox changes something."""

from pathlib import Path

# Folders. The sniper folder looks like:
#   app/      the code (this file is app/sniper_core/constants.py)
#   config/   config.json, .env and their examples
#   data/     purchases.log
#   assets/   icon.png, icon.ico
APP_DIR = Path(__file__).resolve().parent.parent
ROOT = APP_DIR.parent
CONFIG_DIR = ROOT / "config"
DATA_DIR = ROOT / "data"
ASSETS_DIR = ROOT / "assets"
HERE = APP_DIR  # kept for older imports

# --------------------------------------------------------------------------
# Roblox endpoints
# --------------------------------------------------------------------------
AUTH_USER = "https://users.roblox.com/v1/users/authenticated"
CURRENCY = "https://economy.roblox.com/v1/users/{uid}/currency"
CATALOG_DETAILS = "https://catalog.roblox.com/v1/catalog/items/details"
RESALE_DATA = "https://economy.roblox.com/v1/assets/{aid}/resale-data"
RESELLERS = "https://apis.roblox.com/marketplace-sales/v1/item/{cid}/resellers"
PURCHASE_RESALE = "https://apis.roblox.com/marketplace-sales/v1/item/{cid}/purchase-resale"
PURCHASE_ITEM = "https://apis.roblox.com/marketplace-sales/v1/item/{cid}/purchase-item"
MARKETPLACE_ITEM_DETAILS = "https://apis.roblox.com/marketplace-items/v1/items/details"
INVENTORY_ITEM = "https://inventory.roblox.com/v1/users/{uid}/items/Asset/{aid}"
ASSET_THUMBNAIL = "https://thumbnails.roblox.com/v1/assets"
# Public RAP / value / projected data for every classic limited (no login, no
# account data sent).
ROLIMONS_ITEMS = "https://api.rolimons.com/items/v1/itemdetails"

# --------------------------------------------------------------------------
# Timings
# --------------------------------------------------------------------------
ROLIMONS_REFRESH_SECONDS = 600
DETAILS_BATCH = 120               # max items per catalog details call
RAP_REFRESH_SECONDS = 600         # how often RAP / projection data is refreshed
MISSED_NOTICE_SECONDS = 600       # at most one "missed listing" alert per item per 10 min
RATE_LIMIT_NOTICE_SECONDS = 1800  # at most one rate-limit alert per 30 min
NET_DOWN_ALERT_SECONDS = 300      # alert if Roblox is unreachable this long
SLEEP_STEP = 0.25                 # waits are split into steps so Stop / commands react quickly

# --------------------------------------------------------------------------
# Config defaults
# --------------------------------------------------------------------------
NOTIFY_DEFAULTS = {
    "start": True,           # sniper started
    "stop": True,            # sniper stopped (finished, Ctrl+C, spend cap)
    "purchase": True,        # bought something
    "lost_race": True,       # Roblox rejected our purchase (someone was faster)
    "missed_listing": True,  # a cheap listing was gone before we could try
    "errors": True,          # cookie expired, unclear purchase, crash, long outage
    "rate_limited": False,   # Roblox slowed us down
    "price_change": True,    # a watched item's cheapest price changed
    "price_change_cooldown_seconds": 60,  # at most one price alert per item per N seconds (0 = every change)
    "heartbeat_hours": 6,    # "still running" message every N hours (0 = off)
}

SCANNER_DEFAULTS = {
    "enabled": False,             # scan ALL classic limiteds for deals
    "scan_interval_seconds": 120, # one full scan (~21 requests) every N seconds
    "max_buys": 3,                # stop scanning after this many scanner purchases
    "max_price_per_item": 50,     # hard ceiling for any single scanner purchase
    "blacklist_keywords": [],     # skip items whose name contains any of these
    "skip_projected": True,       # skip items Rolimons marks as projected
    "cheap": {"enabled": True, "max_price": 50},                       # buy anything at/under this
    "rap": {"enabled": False, "max_rap_ratio": 0.7, "min_rap": 1000},  # buy at/under RAP x ratio
}

PROXY_DEFAULTS = {
    "enabled": False,  # route cookie-free price checks through these proxies
    "list": [],        # "host:port" or "http://user:pass@host:port"
    "file": "",        # or a text file with one proxy per line
}

DISCORD_BOT_DEFAULTS = {
    "enabled": False,
    "token_env": "DISCORD_BOT_TOKEN",  # read the bot token from this env var...
    "token": "",                       # ...or from here
    "owner_ids": [],                   # Discord user ids allowed to use commands (required)
    "guild_ids": [],                   # server ids: commands appear there instantly (empty = global, can be slow)
    "keep_running_when_idle": True,    # stay online for commands after everything is bought
}

TOP_DEFAULTS = {
    "dry_run": True,
    "poll_interval_seconds": 2.0,
    "max_total_spend": 0,
    "keep_min_balance": 0,
    "discord_webhook": "",
    "webhook_ping_everyone": False,
    "webhook_ping_user_id": "",
    "webhook_embeds": True,
    "embed_footer_text": "pancake fan club: discord.gg/QrJV3HcJDP",
    "webhook_avatar": True,          # set the webhook's picture to embed_icon (uploaded once)
    "webhook_username": "pancake fan club",  # name shown on alerts (empty = the webhook's own name in Discord)
    "embed_icon": "icon.png",
    "skip_projected": True,
    "projection_threshold": 0.25,
    "rap_source": "rolimons",
    "cookie_env": "ROBLOSECURITY",
    "check_without_cookie": False,
    "max_owned": 0,
    "anonymous_mode": False,      # GUI: hide account info on screen
}

# Embed colours per alert
COLORS = {
    "start": 0x5865F2, "purchase": 0x57F287, "lost_race": 0xED4245, "missed_listing": 0xFEE75C,
    "errors": 0xED4245, "stop": 0x99AAB5, "heartbeat": 0x5865F2, "rate_limited": 0xFEE75C, "ok": 0x57F287,
    "price_change": 0x5865F2, "price_down": 0x57F287, "price_up": 0xED4245,
}
