<p align="center"><img src="assets/icon.png" width="96" alt=""></p>

<h1 align="center">pancake fan club Limited-Sniper</h1>

<p align="center">Watches Roblox limiteds and buys the cheapest listing the moment it meets your price rules.<br>
Window app or terminal, Discord alerts and bot control, and your cookie is never saved to disk.</p>

![Dashboard](docs/guide/02-dashboard-running.png)

> [!WARNING]
> **Use at your own risk.** Automated buying is against Roblox's Terms of Use and can get your account banned. This project is not affiliated with or endorsed by Roblox Corporation. You are responsible for anything it buys.

## Features

- **Window app and terminal version** that run the same code, with the same safeguards
- **Dry run on by default**, plus a typed `BUY` confirmation before anything is bought for real
- **Price rules per item:** max price, % under RAP, how many to buy, stop once you own N
- **Never buys twice by accident:** every purchase is logged, and restarts pick up where they left off
- **Hard spend cap** and a minimum balance to keep
- **New UGC drops** as well as resale listings
- **Deal scanner** (optional) that checks every classic limited for cheap or under-RAP listings
- **Discord alerts** as embeds: purchases, lost races, price changes, errors and heartbeats
- **Discord bot** (optional) with slash commands to check status, add items and change prices while it runs
- **Cookie safety:** your `.ROBLOSECURITY` stays in memory only. Paste it in, or load it from Firefox
- **Secrets in `.env`**, so `config.json` is safe to share
- **Anonymous mode** for streaming or screenshots: one click hides your username, user ID, balance and Discord IDs on screen

## Quick start

1. Install **Python 3.13** (the version it's tested on) from [python.org](https://www.python.org/downloads/) or the Microsoft Store.
2. Download this repo (**Code → Download ZIP**, or the latest release) and extract it anywhere.
3. Install the requirements:
   ```powershell
   python -m pip install -r app\requirements.txt
   ```
   That's all the sniper needs. To also get the optional extras (the Discord bot and "Load cookie from browser", where Firefox works best), install everything instead:
   ```powershell
   python -m pip install -r app\requirements.txt discord.py browser-cookie3
   ```
   You can add the extras later too. The app tells you if a feature needs one.
4. Double-click **`Limited-Sniper GUI.exe`**, add your items, paste your cookie and press **Start**.
   It starts in **dry run**: it only logs what it *would* buy until you turn dry run off in Settings.

`config\config.json` and `config\.env` ship blank, with one example item. The full walkthrough of every tab and button is in **[docs/GUIDE.md](docs/GUIDE.md)**.

## Security

- Your **Roblox cookie is never written to disk.** The app refuses to save it, even to `.env`.
- Your Discord webhook URL and bot token live in `config\.env`. **Never share or upload your `.env`**, or your `config.json` if you've put an ID in it you don't want public.
- If you fork this repo and fill in your own setup, don't commit `config\.env` or `data\purchases.log`.
- The two `.exe` files are small launchers. Their source is in `launcher\`, and `launcher\build.bat` rebuilds them.

## Credits

- **pancake fan club**: Limited-Sniper
- **tenvo**: [e-z.bio/t3nv0](https://e-z.bio/t3nv0)

---

# Reference

## Window version (recommended)

Double-click **`Limited-Sniper GUI.exe`** (or run `python app\gui.py`). It opens the window without a console. Then:

1. Give it your `.ROBLOSECURITY` cookie: paste it into the box on the Dashboard, or pick a browser you're signed into Roblox on and click **Load cookie** (see [Load cookie from browser](#load-cookie-from-browser)). Either way it stays in memory only and is never saved.
2. Check the **Items** tab (add, edit or remove items; you can paste a catalog link) and the **Settings** tab.
3. Press **Start**. In live mode you have to type `BUY` in a confirmation window before anything can be bought.

- **Dashboard:** mode, balance, spend vs cap, price checks, rate limits, watched items with the current cheapest price, and the live log.
- **Pause / Resume** stops price checks and buying without logging out. **Stop** ends the run.
- **Items** changes are saved to `config\config.json`. If the sniper is running they apply right away, and the spend cap still applies.
- **Settings** are checked before saving: bad values are refused and the file is left alone. Changes take effect the next time you press Start.
- **Purchases** shows everything in `data\purchases.log`. Double-click a row to open the item.
- Closing the window while it runs asks first, then stops cleanly.

## Terminal version

Double-click **`Limited-Sniper.exe`** (or run the command below). It runs `app\sniper.py` in a console window, which stays open after it stops so you can read the last messages. Ctrl+C stops it cleanly.

```powershell
python app\sniper.py
```

It asks for your `.ROBLOSECURITY` cookie (input hidden). The cookie is never saved to disk. Both versions run the same code in `app/sniper_core/`, with the same safeguards and the same `purchases.log`, so a restart in either one never re-buys.

## Load cookie from browser

Instead of pasting your cookie, the Dashboard can read it from a browser you're already signed into Roblox on: pick the browser and click **Load cookie**. The terminal version takes `--from-browser firefox` (or `chrome`, `edge`).

This needs the optional package:

```powershell
python -m pip install browser-cookie3
```

- **Firefox is the reliable choice.** Chrome and Edge (version 127+) encrypt their cookies; reading them often fails unless the browser is fully closed, and may not work at all. If it fails, the app tells you why and you can paste the cookie instead.
- You must be **signed into roblox.com** in that browser.
- The cookie is still **never saved** by the sniper: it's read straight into memory each time.

## Secrets (`.env`)

Secrets go in `config\.env` (next to `config.json`), never in `config.json` itself, so you can share or back up your config without leaking anything. `.env.example` shows the format:

```
DISCORD_WEBHOOK=        # webhook URL for alerts
DISCORD_BOT_TOKEN=      # only if the Discord bot is on
DISCORD_GUILD_IDS=      # your server id(s) for the bot's slash commands
```

- The app's Settings tab saves the webhook URL, bot token and server ids to `.env` for you.
- **Your Roblox cookie is never saved**, not in `.env` or anywhere else. The sniper ignores any cookie put in `.env` and refuses to write one there. Paste it in the app (or the terminal prompt) each time you start.
- Non-empty values in `.env` win over Windows environment variables with the same name.
- Keep `.env` private: anyone with the webhook URL can post in your channel, and anyone with the bot token controls your bot.

## Folders

```
Limited-Sniper GUI.exe    opens the window
Limited-Sniper.exe        runs the terminal version
README.md
config/                   the files you edit
  config.json             your items and settings (no secrets)
  .env                    your secrets: webhook URL, bot token (private)
  config.example.json, .env.example
data/                     created on the first run
  purchases.log           every purchase attempt; how it avoids re-buying
app/                      the code
  gui.py, sniper.py, discord_bot.py, requirements.txt
  sniper_core/            the sniper itself, shared by both versions
assets/                   icon.png, icon.ico
docs/                     GUIDE.md (window guide) and its screenshots
launcher/                 source of the two exes (launcher\build.bat rebuilds them)
```

Keep the folders together: the exes run `app\gui.py` / `app\sniper.py`, and the code finds `config\`, `data\` and `assets\` next to `app\`.

| Code file | What it does |
|---|---|
| `app/gui.py` | Window version |
| `app/sniper.py` | Terminal version |
| `app/discord_bot.py` | Optional Discord slash-command bot |
| `app/sniper_core/engine.py` | The sniper: buying rules, purchases, main loop |
| `app/sniper_core/config.py` | Loads, checks and saves `config.json` |
| `app/sniper_core/api.py` | Roblox HTTP clients (logged-in client, optional cookie-free checker) |
| `app/sniper_core/alerts.py` | Discord webhook embeds |
| `app/sniper_core/scanner.py` | Optional deal scanner |
| `app/sniper_core/remote.py` | Commands while running (Discord bot and window) |
| `app/sniper_core/envfile.py` | Reads and writes `.env` |
| `app/sniper_core/storage.py` | `purchases.log` |
| `app/sniper_core/market.py` | Rolimons data, item pictures |
| `app/sniper_core/constants.py` | Folders, Roblox URLs, timings, defaults (edit here if Roblox changes an endpoint) |

## Config

| Key | Meaning |
|---|---|
| `dry_run` | `true` = only logs what it *would* buy. Starts on. Set `false` to buy for real. |
| `poll_interval_seconds` | Seconds between price checks (min 1). All items are checked in one request. |
| `max_total_spend` | Hard Robux cap for one run. The sniper stops when it is reached. |
| `keep_min_balance` | Never buy if it would leave you with less Robux than this. |
| `discord_webhook` | Leave empty: the webhook URL goes in `.env` as `DISCORD_WEBHOOK` (a value here is only used if `.env` has none). |
| `webhook_ping_everyone` | Add `@everyone` to purchase and error alerts (not routine ones). |
| `webhook_ping_user_id` | Your Discord user id: ping just you on purchase and error alerts (Discord → Settings → Advanced → Developer Mode, then right-click your name → Copy User ID). |
| `webhook_embeds` | `true` (default): alerts are rich embeds with a coloured bar, fields like **Reason**, the item's picture and a footer. `false` = plain text. |
| `webhook_avatar` | `true` (default): when the sniper starts, it sets the webhook's own picture to `embed_icon` (and its name to `webhook_username`). It uploads only once, and again only when the icon, name or webhook changes (it remembers in `data\webhook_avatar.json`, which holds no URL). |
| `webhook_username` | Name shown on every alert (e.g. `"pancake fan club"`). Empty = the name the webhook has in Discord. Can't contain "discord" or "clyde". |
| `embed_footer_text` | Text in the embed footer. |
| `embed_icon` | Image shown next to the footer text (PNG/JPG/GIF/WebP, looked up next to the config file, then in `assets\`; Discord can't show `.ico`). Empty = no icon. |
| `check_without_cookie` | `false` (default): price checks are sent with your cookie, which gets Roblox's more generous logged-in rate limit. `true` = checks go out without the cookie (only used to log in and buy), but Roblox then limits them by IP, which is much stricter and can cause "Rate limited" messages. Needed for proxies. |
| `max_owned` | Global limit: don't buy an item if you already own this many copies (0 = off). Can be set per item too. |
| `anonymous_mode` | Window version: `true` hides your username, user ID, balance, Discord IDs and Windows user folder on screen (for streaming/screenshots). Same as the **Anonymous** checkbox at the top of the window. Off by default. |
| `proxies` | Optional proxies for cookie-free price checks (needs `check_without_cookie: true`), off by default. See below. |
| `discord_bot` | Optional Discord bot to control the sniper with slash commands, off by default. See below. |
| `notify` | Which Discord alerts to send, see below. |
| `skip_projected` | Don't buy items whose RAP looks artificially pumped. |
| `projection_threshold` | Only used with `rap_source: "roblox"`: RAP more than this fraction above the recent median sale = projected (0.25 = 25%). |
| `rap_source` | `"rolimons"` (default: RAP, value and projected flag from rolimons.com, public data) or `"roblox"` (Roblox's own RAP, which looked out of date in testing). UGC items fall back to Roblox. |
| `cookie_env` | Optional environment variable (set for the current window only) to read the cookie from (default `ROBLOSECURITY`); if it's not set, you're asked / paste it in the app. Use a different one per alt account. Never read from `.env`. |
| `scanner` | Optional deal scanner, off by default. See below. |

Per item:

| Key | Meaning |
|---|---|
| `asset_id` | The number in the item's catalog URL. |
| `max_price` | Most Robux you'll pay. |
| `max_rap_ratio` | Only buy at or below RAP × this (0.75 = 25% under RAP). If RAP can't be loaded, it won't buy. |
| `max_quantity` | Stop watching after buying this many. |
| `max_owned` | Don't buy if you already own this many copies (overrides the global `max_owned`). |
| `mode` | `"resale"` (default: buy from resellers) or `"drop"` (buy a new UGC limited first-hand when it goes on sale). |

Set `max_price`, `max_rap_ratio`, or both (the lower limit wins). Drop items need `max_price` (use `0` for free drops).

### New UGC drops (`"mode": "drop"`)

The sniper watches the item until it's on sale with stock left, then buys it from the creator at or under `max_price`. It skips drops that can only be bought inside Roblox games (`saleLocationType` without "Shop"), since those can't be bought from here. Roblox still enforces per-user limits. The drop purchase request hasn't been tested against a real drop yet: try it in `dry_run` first, or on a cheap/free drop.

## Deal scanner (`scanner`, off by default)

Instead of only watching items you list, the scanner checks every classic limited (about 2,500, from Rolimons) and buys deals. It works off one batch of 120 items per poll, so a full scan takes about 21 polls (~42 s at 2 s) and never bursts requests. A rate limit just retries that batch.

| Key | Meaning |
|---|---|
| `enabled` | `true` to turn the scanner on. |
| `scan_interval_seconds` | Seconds between the start of each full scan (min 30). |
| `max_buys` | Stop scanning after this many scanner purchases in a run. |
| `max_price_per_item` | Hard ceiling for any single scanner purchase. |
| `blacklist_keywords` | Skip items whose name contains any of these (case-insensitive), e.g. `["egg", "fedora"]`. |
| `skip_projected` | Skip items Rolimons marks as projected (recommended: most "cheap vs RAP" listings are projected). |
| `cheap.enabled` / `cheap.max_price` | Buy anything listed at or under this price. |
| `rap.enabled` / `rap.max_rap_ratio` / `rap.min_rap` | Buy anything at or under RAP × ratio (0.7 = 30% under RAP), only for items with RAP of at least `min_rap`. |

Scanner purchases share the run's `max_total_spend`, count in `purchases.log` (never re-bought), and skip items you're already watching in `items`. With only the scanner on, `items` can be empty.

Note: at the time of writing no classic limited was listed under 50 Robux (the cheapest was about 320), so `cheap.max_price: 50` will rarely find anything.

## Alt accounts

Run one copy per account, each with its own config file and `cookie_env`:

```powershell
python app\sniper.py alt1.json   # config\alt1.json; asks for the alt's cookie (or: python app\gui.py alt1.json)
```

with `"cookie_env": "ROBLOSECURITY_ALT1"` in `alt1.json`. All copies can share `purchases.log`: each entry records the account, so one account's purchases don't block another's. Every account you add multiplies the request rate from your IP and the ban risk, and Roblox can link accounts that run from the same IP.

## Proxies (`proxies`, off by default)

Only the cookie-free price checks go through proxies; your cookie is never sent through one, and buying always uses your own connection. Each check uses the next proxy; on a rate limit or dead proxy it tries the next one, and only backs off if every proxy fails.

| Key | Meaning |
|---|---|
| `enabled` | `true` to use proxies (needs `check_without_cookie: true`). |
| `list` | Proxies as `"host:port"` or `"http://user:pass@host:port"`. |
| `file` | Or a text file with one proxy per line (`#` lines ignored), relative to the config file. |

Proxies let you check faster without hitting Roblox's limits, but a burst of checks from many IPs followed by buys from yours is a bot-like pattern: more speed, more ban risk. Use proxies you trust.

## Discord bot (`discord_bot`, off by default)

Control the sniper from Discord with slash commands: `/status`, `/items`, `/add`, `/remove`, `/price`, `/pause`, `/resume`, `/stop`, `/balance`, `/purchases`, `/scanner`, `/help`.

1. Install it once: `python -m pip install discord.py`
2. Create an application at https://discord.com/developers/applications → **Bot** → **Reset Token** and copy the token.
3. **OAuth2 → URL Generator**: tick `bot` and `applications.commands`, open the URL and add the bot to your server.
4. Put the token in `.env` as `DISCORD_BOT_TOKEN=...` (or paste it in Settings → Discord bot → Bot token, which saves it to `.env`).
5. In Settings → Discord bot: turn **Bot on** and add your Discord user ID to **Owner Discord user ids** (or in `config.json`: `"discord_bot": { "enabled": true, "owner_ids": [YOUR_DISCORD_USER_ID] }`).
6. **Add your server ID to Server ids** (saved in `.env` as `DISCORD_GUILD_IDS=YOUR_SERVER_ID`; several servers: comma-separated): the commands then appear in that server right away. Without it they're registered globally, which Discord can be slow to show. To get the ID: Discord → Settings → Advanced → turn on **Developer Mode**, then right-click your server icon → **Copy Server ID**.
7. Press **Start**. The bot only goes online once the sniper starts. The log shows `[discord] 12 commands ready in server ...`. If the commands still don't show, press Ctrl+R in Discord to reload it.

If the log says **no access to server**, the bot isn't in that server or was invited without `applications.commands`: open the step 3 invite URL again, then restart the sniper.

Only users in `owner_ids` can use the commands. `/add`, `/remove` and `/price` save the change to your config file. Turning off dry run and raising the spend cap are deliberately not possible from Discord: change those in the config and restart. With `keep_running_when_idle`, the sniper stays online for commands after everything is bought (it makes no requests while idle).

## Discord alerts (`notify`)

| Key | Default | Sends when |
|---|---|---|
| `start` | on | The sniper starts (after you type `BUY`). |
| `stop` | on | It stops normally: finished, spend cap, or Ctrl+C. |
| `purchase` | on | It buys something (pings `webhook_ping_user_id` and/or `@everyone`). |
| `lost_race` | on | Roblox rejected a purchase, usually because someone else was faster. |
| `missed_listing` | on | A cheap listing was gone before it could try (max one per item per 10 min). |
| `errors` | on | Cookie expired (it stops), unclear purchase (it stops), crash, or Roblox unreachable 5+ min, plus a message when it's back. Pings. |
| `rate_limited` | off | Roblox is slowing it down (max one per 30 min). |
| `price_change` | on | A watched item's cheapest price changed: was, now, change, your limit and RAP. Green when it drops, red when it goes up. Every change is also written to the log. |
| `price_change_cooldown_seconds` | 60 | At most one price alert per item per this many seconds (`0` = every change). The next alert still compares against the last price you were told about, so nothing is missed. |
| `heartbeat_hours` | 6 | A "still running" message with the current cheapest price every N hours. `0` = off. |

## Logs

Every purchase, failed purchase and dry-run hit is appended to `purchases.log` (one JSON object per line).

On start, successful and unclear (`purchase_unknown`) purchases in this log count toward each item's `max_quantity`, so restarting never re-buys. To buy again on purpose, delete those lines.

In live mode the sniper shows what it will buy and only starts after you type `BUY`.
