"""Builds the model client the rest of TalNex uses: Grok first, TrueFoundry when Grok fails.

Grok on xAI answers every call. When a call to it still fails after its own retries (an outage,
a rate limit that won't clear, a refused key), the same call goes to the TrueFoundry model
instead, if one is set. Callers only see `chat(role, messages, ...)` and never know which answered;
the usage log records which service it was.
"""
from __future__ import annotations

import logging
from typing import Any, Mapping, Optional, Sequence

from talnex_ai.llm.client import ChatClient, ChatResult, ModelError, UsageLogger
from talnex_ai.settings import Settings

log = logging.getLogger("talnex.llm")


class FallbackClient:
    def __init__(self, primary: ChatClient, fallback: Optional[ChatClient] = None):
        self.primary = primary
        self.fallback = fallback

    def chat(self, role: str, messages: Sequence[Mapping[str, Any]], **options: Any) -> ChatResult:
        try:
            return self.primary.chat(role, messages, **options)
        except ModelError as err:
            if self.fallback is None:
                raise
            log.warning("%s failed, asking %s instead: %s", self.primary.service.label,
                        self.fallback.service.label, err)
            return self.fallback.chat(role, messages, **options)


def build_llm_client(cfg: Settings, usage_logger: Optional[UsageLogger] = None) -> FallbackClient:
    llm = cfg.llm
    primary = ChatClient(llm.primary, llm, usage_logger)
    fallback = ChatClient(llm.fallback, llm, usage_logger) if llm.fallback else None
    return FallbackClient(primary, fallback)
