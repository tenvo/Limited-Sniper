# pancake fan club Limited Sniper: window guide

This guide covers every part of the sniper window: what each part shows, how to use it, and what happens behind the scenes. The screenshots use example data (a test account and balance), not yours.

- [Quick start](#quick-start)
- [Opening the app](#opening-the-app)
- [The top bar](#the-top-bar)
- [Dashboard tab](#dashboard-tab)
- [Starting the sniper](#starting-the-sniper)
- [Items tab](#items-tab)
- [Settings tab](#settings-tab)
- [Purchases tab](#purchases-tab)
- [Pausing, stopping and closing](#pausing-stopping-and-closing)
- [How it works](#how-it-works)
- [Safeguards](#safeguards)
- [Discord alerts and the bot](#discord-alerts-and-the-bot)
- [Troubleshooting](#troubleshooting)
- [Files in the folder](#files-in-the-folder)

---

## Quick start

1. Double-click **`Limited-Sniper GUI.exe`**.
2. Paste your `.ROBLOSECURITY` cookie into the **Roblox cookie** box.
3. Check the **Items** tab shows what you want to buy and your max price.
4. Untick **Dry run** if you want it to buy for real (leave it ticked to test).
5. Press **Start**. In live mode, type `BUY` in the window that pops up.
6. Leave it running. You'll get a Discord alert when it buys something or stops.

---

## Opening the app

Double-click **`Limited-Sniper GUI.exe`** in the sniper folder. It opens the window without a black console window. Keep the exe in that folder: it runs `app\gui.py`. To put it on your Desktop, right-click it and choose **Send to → Desktop (create shortcut)**.

Other ways to open it:

| Command | Opens |
|---|---|
| `python app\gui.py` | The window, using `config\config.json` |
| `python app\gui.py alt1.json` | The window, using a different config file (looked up in `config\`) |
| `Limited-Sniper.exe` or `python app\sniper.py` | The terminal version (console window, same sniper). The console stays open after it stops; Ctrl+C stops it. |

If the window doesn't appear, the launcher shows a message: either Python isn't installed, or the app closed right away (usually a missing package; run `python -m pip install -r app\requirements.txt`).

**Run only one copy at a time.** Two copies watching the same item could both try to buy it.

---

## The top bar

![Dashboard before starting](guide/01-dashboard-stopped.png)

**Left side:** the app name, and under it the current status: "Not running", "Logged in as YourUsername", or "Stopped: \<reason\>" after a run ends.

**Status badge:** shows what the sniper is doing right now:

| Badge | Meaning |
|---|---|
| **STOPPED** (grey) | Not running. You can change anything and press Start. |
| **STARTING** (blue) | Logging in, looking up your items and their RAP. |
| **WAITING FOR BUY** (red) | Live mode: waiting for you to type `BUY` in the confirmation window. |
| **LIVE** (green) | Running and will buy for real. |
| **DRY RUN** (yellow) | Running, but only pretends to buy. Nothing is spent. |
| **PAUSED** (yellow) | Logged in, but not checking prices or buying. |
| **STOPPING** (grey) | Finishing the current check, then stopping (usually under a second). |

**Buttons:**

- **Start:** starts the sniper. Greyed out while it's running.
- **Pause / Resume:** pauses or resumes price checks and buying. You stay logged in.
- **Stop:** ends the run.

### Anonymous mode

![Anonymous mode](guide/09-anonymous.png)

Tick **Anonymous** in the top bar before you stream, record or share a screenshot. It hides, with `•••••`:

- your Roblox username and user ID (top bar, log, Purchases → Account column)
- your Robux balance (Balance card, log, and the BUY confirmation window)
- your Discord IDs in Settings (ping user id, owner ids, server ids) and in the BUY confirmation window
- your Windows user folder (the status bar shows only `config.json`, and paths in error messages in the log are hidden)

While it's on, the cookie box's **Show** option is turned off, so the cookie can't be revealed by accident. Prices, items, RAP and your spend cap still show. Untick it and everything comes back. The choice is saved, so the app opens in anonymous mode next time. It's also under Settings → Advanced.

It only changes what's on screen. Discord alerts aren't changed, since they go to your own channel.

---

## Dashboard tab

![Dashboard while running](guide/02-dashboard-running.png)

### Roblox cookie box

Paste your `.ROBLOSECURITY` cookie here. It's hidden as dots; tick **Show** to check you pasted it right.

- **Your cookie is never saved.** It's kept in memory while the window is open and is gone when you close it, so paste it each time you open the app.
- **Or load from browser:** pick a browser you're signed into Roblox on and click **Load cookie**, instead of pasting. Needs `python -m pip install browser-cookie3`. **Firefox works best** — Chrome and Edge (127+) encrypt their cookies and often won't read unless fully closed. If it can't, it tells you why and you can still paste. The cookie is read into memory only, never saved.
- The box is locked while the sniper runs.
- If the box is empty and a `ROBLOSECURITY` environment variable is set for that window, that's used instead.

### Dry run checkbox

- **Ticked:** the sniper does everything except the purchase itself. The log says `[DRY RUN] would buy ...`. Use this to test.
- **Unticked:** it buys for real. You still have to type `BUY` when you press Start.

Changing it saves straight to `config.json`. It's locked while the sniper runs: stop first to change it.

### Stat cards

| Card | Shows |
|---|---|
| **Mode** | Dry run (yellow) or Live (green). |
| **Balance** | Your Robux balance, updated at login and after every purchase. |
| **Spent / cap** | Robux spent this run / the most it's allowed to spend this run. |
| **Price checks** | How many times it has checked prices this run. |
| **Rate limits** | Times Roblox said "slow down". It turns yellow if this is above 0. A few is fine; a lot means raise the check interval in Settings. |
| **Running for** | How long it's been running. |

### Watching table

The items the sniper is checking right now.

| Column | Meaning |
|---|---|
| **Item** | Item name. `[projected]` means Rolimons thinks its RAP is fake-inflated. |
| **Type** | Resale (buys from sellers) or New drop (buys first-hand from the creator). |
| **Your limit** | The most it will pay right now. "skipped" means it won't buy this item at the moment (for example it's projected and "Skip projected items" is on). |
| **Cheapest now** | The cheapest listing on the last check. |
| **RAP** | Recent average price (from Rolimons). |
| **Bought** | Bought so far / how many you want. |

A row turns **green** when the cheapest listing is at or under your limit, which means it's buying (or trying to). Double-click a row to open the item on Roblox. Items disappear from the table once they're bought.

### Log

Everything the sniper does, newest at the bottom, colour-coded:

| Colour | Examples |
|---|---|
| **Green** | `BOUGHT Example Limited for R$290`, connection back, Discord bot online |
| **Red** | Purchase rejected / failed, `STOPPED: ...`, cookie rejected (401), crashes |
| **Yellow** | Rate limited, network error, a listing was gone before buying, dry run messages, skipped items |
| **White** | Normal progress (logged in, watching 1 item, RAP loaded, `cheapest R$320 -> R$300` price changes) |

**Clear** empties the log panel (it doesn't delete anything else). You can select text and press Ctrl+C to copy it, which is handy for sending an error message.

---

## Starting the sniper

1. Paste your cookie.
2. Press **Start**. The badge shows **STARTING** while it:
   - logs in and reads your balance,
   - looks up each item and skips any you've already bought (from `purchases.log`) or already own enough of,
   - loads RAP from Rolimons.
3. **Live mode only:** a confirmation window lists what it will buy and the spend cap:

   ![Live mode confirmation](guide/08-buy-confirm.png)

   Type `BUY` (capitals) and press **Start buying** or Enter. The button stays locked until you've typed `BUY`. **Cancel**, Escape or closing that window stops the sniper with nothing bought.
4. The badge turns **LIVE** or **DRY RUN**, the stat cards start counting, and a "Sniper started" alert goes to Discord.

If it can't start, a message tells you why: no cookie, a cookie Roblox rejected, a setting that isn't valid, or nothing to watch.

---

## Items tab

![Items tab](guide/03-items.png)

The list of items to snipe, saved in `config.json`.

| Column | Meaning |
|---|---|
| **Item / Asset ID** | Name and the number from the item's catalog link. |
| **Type** | Resale or New drop. |
| **Max price** | Most Robux it will pay for one. |
| **Max % of RAP** | Optional second limit (e.g. 80% = never more than 80% of RAP). If both are set, the lower one wins. |
| **Buy** | How many to buy. |
| **Max owned** | Stops once you own this many copies (counts what's already in your inventory). |
| **Status** | **Ready** (not running yet), **Watching** (being checked now), **Done (bought N)** (finished, won't buy again), **Not watched (see log)** (the sniper skipped it, and the log says why). |

### Buttons

- **+ Add item:** add a new item (opens the item window).
- **Edit:** change the selected item (or double-click it).
- **Open on Roblox:** opens the selected item's page in your browser.
- **Remove:** stops sniping the selected item (asks first).

### Item window

![Item window](guide/04-item-dialog.png)

| Field | What to enter |
|---|---|
| **Item link or ID** | Paste the catalog link (e.g. `https://www.roblox.com/catalog/1365767/Item-Name`) or just the number. |
| **Type** | **Resale (buy from sellers)** for existing limiteds. **New drop (buy first-hand)** for a new UGC limited that's about to go on sale. |
| **Max price (R$)** | The most you'll pay for one. Required for new drops (use 0 for free items). |
| **Max % of RAP** | Optional. Leave empty to use only Max price. |
| **How many to buy** | Usually 1. |
| **Stop once I own** | 0 = off. For example, 1 means it won't buy if you already have one. |

### Changing items while it's running

You don't need to stop. Changes are saved to `config.json` right away and also applied to the running sniper, which re-checks the item first. The spend cap still applies. Items that were already bought stay in the list as **Done** and won't be bought again unless you raise **How many to buy**.

---

## Settings tab

![Settings tab](guide/05-settings.png)

Every option, grouped into cards. Scroll with the mouse wheel. Hover text on the right explains each one.

- **Save settings:** checks everything first. If a value isn't valid (for example a spend cap of 0, or text where a number goes), you get a message and **nothing is saved**.
- **Undo changes:** reloads what's currently saved.
- **Settings take effect the next time you press Start.** If you save while it's running, it says so.

### Buying

| Setting | What it does |
|---|---|
| Dry run | Same as the Dashboard checkbox. |
| Check every (seconds) | How often prices are checked. 2 is a good balance; minimum 1. Lower is faster but risks rate limits. |
| Spend cap per run (R$) | Hard limit: it never spends more than this between pressing Start and stopping. |
| Never go below this balance (R$) | It won't buy anything that would drop your balance under this. 0 = off. |
| Stop once I own this many of an item | Default for all items (each item can override it). 0 = off. |
| Skip projected items | Don't buy items whose RAP looks fake-inflated. |
| RAP source | Rolimons (more accurate) or Roblox's own numbers. |

### Discord alerts

| Setting | What it does |
|---|---|
| Webhook URL | Your Discord webhook. Saved in `.env`, not `config.json`. Empty = no alerts. |
| Ping @everyone / Also ping this Discord user id | Who gets pinged on purchases and errors. |
| Rich embeds | On: coloured cards with the item picture and your icon. Off: plain text. |
| Use my icon as the webhook's picture | On (default): sets the webhook's picture to your icon when the sniper starts (once; again only if the icon or name changes). |
| Webhook name | The name alerts are posted under (e.g. "pancake fan club"). Empty = the name the webhook has in Discord. |
| Embed footer text / icon | The text and picture at the bottom of each alert. |
| Alert: ... | Turn each kind of alert on or off. |
| "Still running" alert every (hours) | A heartbeat so you know it's alive. 0 = off. |

### Deal scanner

Off by default. When on, it also checks **every classic limited** (about 2,500 items) for deals: anything under a price you set, or under a share of its RAP, with a hard max per item and a limit on how many it buys. Your watched items work the same with it off.

### Discord bot

Off by default. Lets you control the sniper with slash commands from Discord. It needs a bot token (saved in `.env`), your Discord user ID in **Owner Discord user ids**, and (recommended) your server's ID in **Server ids** (saved in `.env`) so the commands appear right away (Developer Mode on, then right-click your server → Copy Server ID). See [Discord alerts and the bot](#discord-alerts-and-the-bot).

### Advanced

| Setting | What it does |
|---|---|
| Anonymous mode | Hides your account details on screen. Same as the **Anonymous** checkbox in the top bar (see [Anonymous mode](#anonymous-mode)). |
| Price checks without your cookie | Off (default): price checks use your cookie, which gets a higher rate limit. On: checks don't use your cookie, but Roblox then limits them by your IP, which is stricter and causes more "Rate limited" messages. Needed for proxies. |
| Use proxies / Proxy list file | Off by default. Sends the cookie-free price checks through your own proxies. Never your cookie. |
| Cookie environment variable | Only used when the cookie box is empty. |
| Projected if RAP is this far over recent sales | Only matters with RAP source "roblox". |

---

## Purchases tab

![Purchases tab](guide/06-purchases.png)

Your purchase history from `purchases.log`, newest first. The line at the top shows how many items were bought and the total spent.

| Result | Meaning |
|---|---|
| **Bought** (green) | Bought successfully. |
| **Failed / lost race (code)** (red) | Roblox refused it, usually because someone else bought the listing first. Nothing was spent. |
| **Unclear: check inventory** (yellow) | The connection dropped mid-purchase so the result is unknown. The sniper stopped to be safe. Check your Roblox inventory and transactions. |
| **Dry run (not bought)** (grey) | A pretend purchase from dry run mode. |

- **Show failed attempts and dry runs** shows or hides the red and grey rows.
- **Refresh** reloads the list (it also updates by itself).
- **Double-click** a row to open the item on Roblox.

---

## Pausing, stopping and closing

![Paused](guide/07-paused.png)

| Action | What happens |
|---|---|
| **Pause** | Stops checking prices and buying, but stays logged in. The badge shows PAUSED and the button becomes **Resume**. Item changes and Discord commands still work. |
| **Resume** | Carries on where it left off. |
| **Stop** | Finishes the current check (it never stops halfway through a purchase), then ends the run. Usually under a second. A "Sniper stopped" alert goes to Discord. |
| **Close the window while running** | Asks "Stop it and close?". If you say yes, it stops cleanly first, then closes. |
| **It stops by itself** | When everything is bought, when the spend cap is reached, if Roblox rejects the cookie, or after an unclear purchase. The reason shows under the app name, in the log and in Discord. |

After it stops you can press **Start** again. It remembers what it already bought, so it won't buy those again.

---

## How it works

### The check loop

While running, the sniper repeats this every **2 seconds** (your "Check every" setting):

```
1. Ask Roblox for the cheapest price of each watched item   (one request for all items)
2. Is the cheapest at or under your limit?
      no  -> wait 2 seconds, go to 1
      yes -> 3
3. Get the actual listings and pick the cheapest one that isn't yours
4. Still at or under your limit, within the spend cap and balance floor?
      no  -> "listing was gone before buying", keep watching
      yes -> 5
5. Buy it with your cookie                     (dry run: only pretend)
6. Write the result to purchases.log, update balance, send a Discord alert
7. Bought as many as you wanted? Stop watching that item.
   Nothing left to watch? Stop.
```

- **Lost races:** if someone else buys the listing first, Roblox refuses the purchase, nothing is spent, and it keeps watching.
- **Rate limits:** if Roblox says "slow down", it waits longer each time (up to 60 seconds) and then goes back to normal.
- **Wi-Fi drops:** it keeps retrying and sends a Discord alert if Roblox is unreachable for 5 minutes.
- **Rolimons RAP** is refreshed every 10 minutes.

### Two parts working together

The app runs as two parts at the same time:

- **The window** shows everything and handles your clicks. It refreshes the numbers twice a second.
- **The sniper** runs the check loop in the background, so the window never freezes while waiting for Roblox.

When you click something that changes the sniper (pause, stop, add an item), the window passes the request to the sniper, which handles it between checks, so nothing changes in the middle of a purchase. The Discord bot sends its commands the same way.

The terminal version (`sniper.py`) runs exactly the same sniper code from `sniper_core/`, with the same safeguards and the same `purchases.log`.

---

## Safeguards

| Safeguard | Protects against |
|---|---|
| **Type `BUY` to start** live mode | Starting a live run by accident. |
| **Spend cap** per run | Spending more than you planned. |
| **Balance floor** (optional) | Your balance going too low. |
| **Buy quantity / max owned** | Buying more copies than you wanted. |
| **purchases.log memory** | Re-buying after a restart: it counts what was already bought. |
| **Unclear result = stop** | Buying twice when a connection drops mid-purchase. |
| **Price checks with your cookie** (default) | Getting rate limited: logged-in checks get a higher limit than cookie-free ones. |
| **Cookie never saved** | Your cookie being stolen from a file. |
| **Projected-item skip** (optional) | Paying for an item with a fake-inflated RAP. |

---

## Discord alerts and the bot

**Alerts** (webhook): coloured cards in your Discord channel with the item picture and your icon:

| Alert | When |
|---|---|
| **Sniper started** (blue) | After you press Start (and type `BUY`). |
| **Bought \<item\>** (green, pings you) | A purchase went through: price, balance, spent this run. |
| **Failed to buy \<item\>** (red) | Roblox refused it, with the **Reason**. Nothing was spent. |
| **Missed \<item\>** (yellow) | A cheap listing was gone before it could buy. |
| **Rate limited** (yellow) | Off by default. |
| **\<item\>: cheapest dropped / went up** (green / red) | A watched item's cheapest price changed: was, now, change and your limit. At most one per item per minute (Settings: "Price alert cooldown"); the log shows every change. |
| **Can't reach Roblox / Connection back** | Internet trouble for 5+ minutes, and when it recovers. |
| **Still running** (blue) | Every few hours (Settings). |
| **Sniper stopped** | When it stops and why. It pings you if it stopped because of a problem. |

**Bot** (optional): slash commands from Discord: `/status`, `/items`, `/add`, `/remove`, `/price`, `/pause`, `/resume`, `/stop`, `/balance`, `/purchases`, `/scanner`, `/help`. Only the user IDs in **Owner Discord user ids** can use them. Turning off dry run and raising the spend cap aren't possible from Discord, on purpose. The bot starts when you first press Start and stays online while the window is open. If the commands don't appear in Discord, add your server ID in Settings → Discord bot → **Server ids**, restart the sniper, and press Ctrl+R in Discord. While the sniper is stopped, commands reply that it isn't running.

---

## Troubleshooting

| You see | What it means / what to do |
|---|---|
| "Paste your .ROBLOSECURITY cookie in the box first." | The cookie box is empty. |
| "That doesn't look like a .ROBLOSECURITY cookie value." | You pasted something else. The cookie starts with `_|WARNING`. |
| "Roblox rejected the cookie (401)" | The cookie expired or you logged out of that session. Copy a fresh cookie and paste it. |
| "Can't start: Set max_total_spend ..." or another setting message | A setting isn't valid. Fix it in Settings. The message says which one. |
| "Nothing to watch." | Every item is already bought (Done) and the scanner and bot are off. Add an item or raise **How many to buy**. |
| Lots of yellow "Rate limited" lines | Raise **Check every (seconds)** in Settings (e.g. 3). |
| "listing at R$... was gone before buying" | Someone else was faster. It keeps watching. |
| "Purchase rejected (400)" / "Failed to buy" alert | Lost the race or the listing changed. Nothing was spent. It keeps watching. |
| "STOPPED: Purchase result unknown ..." | The connection dropped mid-purchase. Check your Roblox inventory and transactions. If it wasn't bought, delete that line from `purchases.log` before starting again. |
| An item shows "Not watched (see log)" | The log says why: not a limited, not found, already bought, or you already own enough. |
| "Webhook failed (...)" in the log | The webhook URL is wrong or was deleted. Paste a new one in Settings. |
| "discord_bot is on but no token" | Add `DISCORD_BOT_TOKEN=...` to `.env` or paste it in Settings → Discord bot. |
| The window doesn't open from Limited-Sniper GUI.exe | Read the launcher's message. Or open PowerShell in the folder and run `python app\gui.py` to see the error. |

When asking for help, copy the red lines from the log (select them, Ctrl+C). **Never share your cookie, `.env` or bot token.**

---

## Files in the folder

| File | What it is |
|---|---|
| `Limited-Sniper GUI.exe` | Opens the window. |
| `Limited-Sniper.exe` | Runs the terminal version in a console. |
| `config\config.json` | Your items and settings (no secrets). Changed by the Items and Settings tabs. |
| `config\.env` | Secrets: webhook URL, bot token and Discord server ids. **Keep it private.** Your cookie is never in it. |
| `data\purchases.log` | Every purchase attempt. This is how it avoids re-buying. Don't delete it. |
| `app\` | The code: `gui.py` (window), `sniper.py` (terminal), `discord_bot.py`, and `sniper_core\` (the sniper itself). |
| `assets\` | The app and alert icon. |
| `docs\GUIDE.md` | This guide. |
| `README.md` | Every config option in detail. |
| `launcher\` | Source of the two exes. |
