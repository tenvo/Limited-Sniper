"""Core of the limited sniper, shared by the terminal version (sniper.py) and
the window version (gui.py).

  constants.py  Roblox endpoints, timings, config defaults
  errors.py     StopSniper, ConfigError, RateLimited
  logbus.py     log() that prints and also feeds the GUI
  api.py        HTTP clients (logged-in buyer, cookie-free checker)
  market.py     Rolimons data, item pictures, purchase error reasons
  storage.py    purchases.log (remembers what was bought)
  config.py     load / check / save config.json, read the cookie
  alerts.py     Discord webhook embeds
  scanner.py    optional deal scanner
  remote.py     commands while running (Discord bot, GUI)
  engine.py     the Sniper: rules, buying, main loop
"""

from .config import Item, build_config, clean_cookie, load_config, parse_item, read_cookie
from .engine import Sniper
from .errors import ConfigError, RateLimited, StopSniper

__all__ = ["Item", "Sniper", "ConfigError", "RateLimited", "StopSniper", "build_config", "clean_cookie",
           "load_config", "parse_item", "read_cookie"]
