class StopSniper(Exception):
    """Stop the whole run (e.g. a purchase whose outcome is unknown)."""


class ConfigError(Exception):
    """Something in config.json (or the cookie) isn't usable."""


class RateLimited(Exception):
    def __init__(self, retry_after: float):
        super().__init__(f"rate limited, retry after {retry_after}s")
        self.retry_after = retry_after
