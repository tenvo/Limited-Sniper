"""Read the .ROBLOSECURITY cookie from a browser you're already logged into,
so you don't have to paste it. Your own account, your own machine. The cookie
is only kept in memory (it's never written to disk by the sniper).

Uses the optional `browser-cookie3` package; if it isn't installed, we say so.
Chrome/Edge 127+ encrypt cookies in a way this often can't read, so Firefox
is the reliable choice."""

from __future__ import annotations

from .config import clean_cookie
from .errors import ConfigError

BROWSERS = ("firefox", "chrome", "edge", "brave", "opera", "chromium", "librewolf", "vivaldi")
NICE = {"firefox": "Firefox", "chrome": "Chrome", "edge": "Edge", "brave": "Brave",
        "opera": "Opera", "chromium": "Chromium", "librewolf": "LibreWolf", "vivaldi": "Vivaldi"}


def display_name(browser: str) -> str:
    return NICE.get(browser.lower(), browser.title())


def from_browser(browser: str) -> str:
    """Return the cleaned .ROBLOSECURITY cookie from the given browser's Roblox
    session. Raises ConfigError (with a readable message) if it can't."""
    key = (browser or "").strip().lower()
    if key not in BROWSERS:
        raise ConfigError(f"Unknown browser '{browser}'. Try one of: {', '.join(NICE[b] for b in BROWSERS)}.")
    try:
        import browser_cookie3 as bc
    except ImportError:
        raise ConfigError("Reading the cookie from a browser needs the browser-cookie3 package:\n"
                          "    python -m pip install browser-cookie3") from None

    getter = getattr(bc, key, None)
    if getter is None:
        raise ConfigError(f"This browser-cookie3 version can't read {display_name(key)}. "
                          f"Update it, or use Firefox.")
    name = display_name(key)
    try:
        jar = getter(domain_name="roblox.com")
    except Exception as e:  # browser not installed, locked DB, can't decrypt, no profile...
        raise ConfigError(_why(name, e)) from None

    value = next((c.value for c in jar if c.name == ".ROBLOSECURITY" and c.value), "")
    if not value:
        raise ConfigError(f"No Roblox login found in {name}. Open roblox.com in {name}, sign in, then try again.")
    try:
        return clean_cookie(value)
    except ConfigError:
        raise ConfigError(f"The cookie {name} returned didn't look valid. Sign in to Roblox again in {name}.") from None


def _why(name: str, e: Exception) -> str:
    text = str(e).lower()
    if "profile" in text or "not find" in text or "could not find" in text or "no such" in text:
        return f"Couldn't find a {name} profile. Is {name} installed and have you opened roblox.com in it?"
    if "decrypt" in text or "crypt" in text or "key" in text or "dpapi" in text:
        return (f"Couldn't decrypt {name}'s cookies (newer Chrome/Edge protect them). "
                f"Close {name} completely and try again, or use Firefox, or paste the cookie.")
    if "lock" in text or "being used" in text or "permission" in text:
        return f"{name}'s cookie database is locked. Close {name} completely, then try again."
    return f"Couldn't read the cookie from {name}: {str(e)[:150]}. Try closing {name}, use Firefox, or paste it."
