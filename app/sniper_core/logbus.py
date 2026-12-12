"""Console log that other parts (the GUI) can also listen to."""

from __future__ import annotations

import sys
import threading
from datetime import datetime

_sinks: list = []
_lock = threading.Lock()


def add_sink(fn) -> None:
    """fn(line) is called for every log line, from whatever thread logged it."""
    with _lock:
        _sinks.append(fn)


def remove_sink(fn) -> None:
    with _lock:
        if fn in _sinks:
            _sinks.remove(fn)


def log(msg: str) -> None:
    line = f"[{datetime.now():%H:%M:%S}] {msg}"
    if sys.stdout is not None:  # None when run with pythonw (no console)
        try:
            print(line, flush=True)
        except (OSError, ValueError, UnicodeEncodeError):
            pass
    with _lock:
        sinks = list(_sinks)
    for fn in sinks:
        try:
            fn(line)
        except Exception:
            pass
