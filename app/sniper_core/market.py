"""Public market data: Rolimons RAP/values and item pictures (no cookie sent)."""

from __future__ import annotations

import requests

from .constants import ASSET_THUMBNAIL, ROLIMONS_ITEMS

_thumb_cache: dict[int, str | None] = {}


def fetch_rolimons() -> dict[int, dict]:
    """asset_id -> {name, rap, value, projected} for every classic limited."""
    r = requests.get(ROLIMONS_ITEMS, timeout=20)
    r.raise_for_status()
    out = {}
    for sid, v in r.json().get("items", {}).items():
        # [name, acronym, rap, value, default_value, demand, trend, projected, hyped, rare]
        out[int(sid)] = {"name": v[0], "rap": v[2] if v[2] and v[2] > 0 else None,
                         "value": v[3] if v[3] and v[3] > 0 else None, "projected": v[7] == 1}
    return out


def fetch_thumbnail(asset_id: int) -> str | None:
    """Public item picture URL for embeds (no cookie sent); cached."""
    if asset_id in _thumb_cache:
        return _thumb_cache[asset_id]
    url = None
    try:
        r = requests.get(ASSET_THUMBNAIL, params={"assetIds": asset_id, "size": "150x150", "format": "Png",
                                                  "isCircular": "false", "returnPolicy": "PlaceHolder"}, timeout=10)
        if r.ok:
            url = (r.json().get("data") or [{}])[0].get("imageUrl")
    except (requests.RequestException, ValueError):
        pass
    _thumb_cache[asset_id] = url
    return url


def purchase_reason(result, status: int) -> str:
    """Short reason from a Roblox purchase reply, e.g. 'InvalidArguments'."""
    if isinstance(result, dict):
        for key in ("errorMessage", "purchaseResult", "message"):
            if result.get(key):
                return str(result[key])
        errs = result.get("errors")
        if isinstance(errs, list) and errs and isinstance(errs[0], dict) and errs[0].get("message"):
            return str(errs[0]["message"])
    return f"HTTP {status}"
