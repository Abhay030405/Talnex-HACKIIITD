"""Builds the model client the rest of TalNex uses: Grok first, TrueFoundry when Grok fails.

Grok on xAI answers every call. When a call to it still fails after its own retries (an outage,
a rate limit that won't clear, a refused key), the same call goes to the TrueFoundry model
instead, if one is set. Callers only see `chat(role, messages, ...)` and never know which answered;
the usage log records which service it was.
"""
from __future__ import annotations

import logging
import threading
import time
from typing import Any, Callable, Mapping, Optional, Sequence

from talnex_ai.llm.client import ChatClient, ChatResult, ModelError, UsageLogger
from talnex_ai.settings import Settings

log = logging.getLogger("talnex.llm")

# The primary said no for a reason that won't clear in seconds: no credits, a bad or blocked key.
ACCOUNT_PROBLEM = {401, 402, 403}


class FallbackClient:
    def __init__(self, primary: ChatClient, fallback: Optional[ChatClient] = None, *,
                 cooldown_seconds: float = 600, clock: Callable[[], float] = time.monotonic):
        self.primary = primary
        self.fallback = fallback
        self.cooldown_seconds = cooldown_seconds
        self.clock = clock
        self._skip_primary_until = 0.0
        self._lock = threading.Lock()

    def chat(self, role: str, messages: Sequence[Mapping[str, Any]], **options: Any) -> ChatResult:
        if self.fallback is not None and self.clock() < self._skip_primary_until:
            return self.fallback.chat(role, messages, **options)
        try:
            return self.primary.chat(role, messages, **options)
        except ModelError as err:
            if self.fallback is None:
                raise
            if err.status in ACCOUNT_PROBLEM:
                with self._lock:
                    self._skip_primary_until = self.clock() + self.cooldown_seconds
                log.warning("%s refused (%s); using %s only for the next %.0fs: %s", self.primary.service.label,
                            err.status, self.fallback.service.label, self.cooldown_seconds, err)
            else:
                log.warning("%s failed, asking %s instead: %s", self.primary.service.label,
                            self.fallback.service.label, err)
            return self.fallback.chat(role, messages, **options)


def build_llm_client(cfg: Settings, usage_logger: Optional[UsageLogger] = None) -> FallbackClient:
    llm = cfg.llm
    primary = ChatClient(llm.primary, llm, usage_logger)
    fallback = ChatClient(llm.fallback, llm, usage_logger) if llm.fallback else None
    return FallbackClient(primary, fallback, cooldown_seconds=llm.primary_cooldown_seconds)
