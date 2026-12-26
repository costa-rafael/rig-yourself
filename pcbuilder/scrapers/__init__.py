"""Auto-imports every scraper module in this package so @register runs."""
import importlib
import logging
import pkgutil

from .base import REGISTRY, Scraper, register, parse_price  # noqa: F401

for _m in pkgutil.iter_modules(__path__):
    if _m.name != "base":
        try:
            importlib.import_module(f"{__name__}.{_m.name}")
        except Exception as e:  # a broken scraper must not break the app
            logging.getLogger("pcbuilder.scrapers").error("load %s: %s", _m.name, e)
