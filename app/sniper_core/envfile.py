"""Secrets live in .env (next to config.json), not in config.json:

    DISCORD_WEBHOOK=...      webhook URL for alerts
    DISCORD_BOT_TOKEN=...    Discord bot token

Your Roblox cookie is never saved: it's not read from .env and can't be
written to it. Paste it in the app (or the terminal prompt) each time.

Non-empty values in .env win over Windows environment variables of the same
name. No extra package needed.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from .constants import CONFIG_DIR

ENV_FILE = CONFIG_DIR / ".env"

_LINE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$")


def is_cookie(key: str, value: str = "") -> bool:
    """Anything that is (or is named like) a .ROBLOSECURITY cookie."""
    return key.upper().startswith("ROBLOSECURITY") or (value or "").lstrip().startswith("_|WARNING")


def _unquote(v: str) -> str:
    if len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        return v[1:-1]
    return v


def read(path: Path | None = None) -> dict[str, str]:
    p = Path(path or ENV_FILE)
    if not p.is_file():
        return {}
    out = {}
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        m = _LINE.match(line)
        if m:
            key, value = m.group(1), _unquote(m.group(2))
            if not is_cookie(key, value):  # cookies are never read from disk
                out[key] = value
    return out


def load(path: Path | None = None) -> dict[str, str]:
    """Put the .env values into os.environ (empty ones are ignored)."""
    values = read(path)
    for k, v in values.items():
        if v:
            os.environ[k] = v
    return values


def save(key: str, value: str, path: Path | None = None) -> None:
    """Set KEY=value in .env (adds the line if it isn't there) and in os.environ."""
    p = Path(path or ENV_FILE)
    value = (value or "").replace("\r", "").replace("\n", "").strip()
    if is_cookie(key, value):
        raise ValueError("The Roblox cookie is never saved to disk.")
    text = f'"{value}"' if any(c in value for c in " #'\"") else value
    lines = p.read_text(encoding="utf-8-sig").splitlines() if p.is_file() else []
    for i, line in enumerate(lines):
        m = _LINE.match(line)
        if m and m.group(1) == key and not line.lstrip().startswith("#"):
            lines[i] = f"{key}={text}"
            break
    else:
        lines.append(f"{key}={text}")
    tmp = p.with_suffix(".tmp")
    tmp.write_text("\n".join(lines) + "\n", encoding="utf-8")
    os.replace(tmp, p)
    if value:
        os.environ[key] = value
    else:
        os.environ.pop(key, None)
