"""HTTP clients: the logged-in client (your cookie, used to buy) and the
cookie-free checker (price checks, optionally through proxies)."""

from __future__ import annotations

import requests

from .errors import RateLimited

BROWSER_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
    "Accept": "application/json",
}


def _csrf_request(session: requests.Session, method: str, url: str, timeout: float, **kw) -> requests.Response:
    resp = None
    for _ in range(3):
        resp = session.request(method, url, timeout=timeout, **kw)
        token = resp.headers.get("x-csrf-token")
        # Roblox answers a POST with 403 + a fresh token when ours is missing
        # or stale; store it and retry.
        if resp.status_code == 403 and token and token != session.headers.get("X-CSRF-TOKEN"):
            session.headers["X-CSRF-TOKEN"] = token
            continue
        if resp.status_code == 429:
            retry = resp.headers.get("retry-after")
            raise RateLimited(float(retry) if retry and retry.isdigit() else 5.0)
        return resp
    return resp


class RobloxClient:
    """Logged-in client (your cookie). Used for buying and account info."""

    def __init__(self, cookie: str, timeout: float = 10.0):
        self.s = requests.Session()
        self.s.cookies.set(".ROBLOSECURITY", cookie, domain=".roblox.com")
        self.s.headers.update(BROWSER_HEADERS)
        self.timeout = timeout

    def request(self, method: str, url: str, **kw) -> requests.Response:
        return _csrf_request(self.s, method, url, self.timeout, **kw)

    def get_json(self, url: str, **kw):
        resp = self.request("GET", url, **kw)
        resp.raise_for_status()
        return resp.json()

    def post_json(self, url: str, body: dict):
        return self.request("POST", url, json=body)


class Checker:
    """Cookie-free client for price checks. Optionally rotates through proxies:
    on a rate limit or connection error it tries the next proxy before giving
    up. Your cookie is never sent through here."""

    # Answers that mean "this proxy/exit is blocked or broken", not "the item request is wrong"
    BLOCKED_STATUSES = (403, 407, 502, 503, 504)

    def __init__(self, proxies: list[str] | None = None, timeout: float = 10.0):
        self.s = requests.Session()
        self.s.headers.update(BROWSER_HEADERS)
        self.proxies = [p if "://" in p else f"http://{p}" for p in (proxies or [])]
        self.idx = 0
        self.timeout = timeout

    def post_json(self, url: str, body: dict) -> requests.Response:
        if not self.proxies:
            return _csrf_request(self.s, "POST", url, self.timeout, json=body)
        last_exc: Exception | None = None
        for _ in range(len(self.proxies)):
            proxy = self.proxies[self.idx % len(self.proxies)]
            self.idx += 1
            try:
                resp = _csrf_request(self.s, "POST", url, self.timeout, json=body,
                                     proxies={"http": proxy, "https": proxy})
            except (RateLimited, requests.ConnectionError, requests.Timeout) as e:
                last_exc = e
                continue
            if resp.status_code in self.BLOCKED_STATUSES:
                last_exc = requests.HTTPError(f"{resp.status_code} through proxy {proxy}", response=resp)
                continue
            return resp
        raise last_exc  # every proxy failed this round
