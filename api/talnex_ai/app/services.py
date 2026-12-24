"""The outside services the app uses, built once when the API starts.

Tests build a Services with stand-ins instead, so no test needs the network.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

from psycopg_pool import ConnectionPool

from talnex_ai import settings as settings_module
from talnex_ai.testing.runner import driver as driver_module

log = logging.getLogger("talnex.services")


@dataclass
class Services:
    cfg: Any                                   # settings.Settings
    pool: ConnectionPool
    model: Any                                 # chat client (Grok first, TrueFoundry as the fallback)
    tinyfish: Any                              # TinyFishClient: page fetches
    browser: Any                               # remote browser sessions: TinyFish, or Browserless when TinyFish is out
    files: Any                                 # storage.Store
    uploads_root: Path                         # the only folder the agent may upload test files from
    connect: Callable = driver_module.connect  # how Playwright attaches to a remote browser


def build_services(pool: ConnectionPool, cfg: settings_module.Settings) -> Services:
    """Every real client, from the settings."""
    from talnex_ai.db.usage import log_usage
    from talnex_ai.llm.provider import build_llm_client
    from talnex_ai.storage import Store
    from talnex_ai.tinyfish.budget import Budget, BudgetExceeded
    from talnex_ai.tinyfish.client import TinyFishClient, TinyFishError

    model = build_llm_client(cfg, lambda **usage: log_usage(pool, **usage))
    tinyfish = TinyFishClient(cfg.tinyfish, Budget(cfg.tinyfish, pool))
    browser: Any = tinyfish
    if cfg.browserless_cdp_url:
        from talnex_ai.browser import BrowserlessProvider, FallbackBrowser
        backup = BrowserlessProvider(cfg.browserless_cdp_url, cfg.browserless_token)
        browser = FallbackBrowser(tinyfish, backup, errors=(TinyFishError, BudgetExceeded))
        log.info("browser fallback is on: TinyFish, then Browserless if it is unavailable")
    files = Store(cfg.s3)
    files.ensure_bucket()
    return Services(cfg, pool, model, tinyfish, browser, files, Path(cfg.runner.uploads_dir))
