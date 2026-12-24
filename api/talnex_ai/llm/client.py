"""One model service with an OpenAI-style chat address (Grok on xAI, or TrueFoundry).

- Temperature defaults low, so the same project gets nearly the same answer on every run.
- Rate limits, server hiccups and network drops are retried with growing waits. Mistakes on
  our side (a bad key, a bad request) are not retried, because retrying won't fix them.
- Every successful call is logged with its service, model, time, tokens and cost.
"""
from __future__ import annotations

import logging
import time
from dataclasses import dataclass
from typing import Any, Callable, Mapping, Optional, Sequence

import httpx

from talnex_ai.llm.models import check_role
from talnex_ai.settings import LLMSettings, ModelService, SettingsError

log = logging.getLogger("talnex.llm")

# Worth another try: timeouts, conflicts, rate limits and server-side failures.
RETRY_STATUS = {408, 409, 425, 429, 500, 502, 503, 504}
MAX_RETRY_AFTER_SECONDS = 60.0
USD_PER_XAI_TICK = 1e-10  # xAI reports cost in ticks of one ten-billionth of a dollar

UsageLogger = Callable[..., Any]


class ModelError(RuntimeError):
    def __init__(self, message: str, status: Optional[int] = None, retryable: bool = False,
                 wait: Optional[float] = None):
        super().__init__(message)
        self.status = status
        self.retryable = retryable
        self.wait = wait  # seconds the server asked us to wait before trying again, if it said


@dataclass(frozen=True)
class ChatResult:
    text: str
    model: str
    tokens_in: Optional[int]
    tokens_out: Optional[int]
    cost_usd: Optional[float]
    duration_ms: int
    # True when the model stopped because it hit max_tokens: the answer is cut off, and
    # cut-off JSON can't be parsed, so callers can raise the limit instead of guessing why.
    truncated: bool = False


class ChatClient:
    def __init__(
        self,
        service: ModelService,
        cfg: LLMSettings,
        usage_logger: Optional[UsageLogger] = None,
        *,
        http: Optional[httpx.Client] = None,
        sleep: Callable[[float], None] = time.sleep,
        base_delay: float = 1.0,
    ):
        missing = [name for name, value in (("API key", service.api_key), ("model", service.model),
                                            ("address", service.base_url)) if not value]
        if missing:
            prefix = service.name.upper()
            raise SettingsError(f"{service.label} is missing its {', '.join(missing)} "
                                f"(the {prefix}_* settings in .env)")
        self.service = service
        self.cfg = cfg
        self.usage_logger = usage_logger
        self.http = http or httpx.Client(timeout=cfg.timeout_seconds)
        self.sleep = sleep
        self.base_delay = base_delay

    def chat(
        self,
        role: str,
        messages: Sequence[Mapping[str, Any]],
        *,
        job_id: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None,
        response_format: Optional[Mapping[str, Any]] = None,
    ) -> ChatResult:
        """Send one conversation to the model and return its answer."""
        check_role(role)  # one model serves every job, but a typo in a job name is still a bug
        body: dict[str, Any] = {
            "model": self.service.model,
            "messages": list(messages),
            "temperature": self.cfg.temperature if temperature is None else temperature,
            "max_tokens": self.cfg.max_tokens if max_tokens is None else max_tokens,
        }
        if response_format is not None:
            body["response_format"] = dict(response_format)

        started = time.monotonic()
        data = self._post_with_retries(body)
        result = self._read_answer(data, started)
        self._log_usage(result, job_id)
        return result

    def _post_with_retries(self, body: Mapping[str, Any]) -> Mapping[str, Any]:
        attempts = self.cfg.max_retries + 1
        for attempt in range(1, attempts + 1):
            try:
                return self._post_once(body)
            except ModelError as err:
                if not err.retryable or attempt == attempts:
                    raise
                wait = err.wait or self.base_delay * (2 ** (attempt - 1))
                log.warning("%s call failed (try %d of %d), retrying in %.1fs: %s",
                            self.service.label, attempt, attempts, wait, err)
                self.sleep(wait)
        raise AssertionError("unreachable")

    def _post_once(self, body: Mapping[str, Any]) -> Mapping[str, Any]:
        label = self.service.label
        try:
            response = self.http.post(f"{self.service.base_url}/chat/completions", json=body,
                                      headers={"Authorization": f"Bearer {self.service.api_key}"})
        except httpx.TransportError as err:  # timeouts, refused connections, dropped sockets
            raise ModelError(f"could not reach {label}: {err}", retryable=True) from err

        if response.status_code != 200:
            raise ModelError(f"{label} answered {response.status_code}: {_snippet(response.text)}",
                             status=response.status_code, retryable=response.status_code in RETRY_STATUS,
                             wait=_retry_after(response))
        try:
            data = response.json()
        except ValueError as exc:
            raise ModelError(f"{label} sent a reply that is not JSON", retryable=True) from exc
        # Some upstream failures come back as 200 with an "error" object and no answer.
        if isinstance(data, dict) and data.get("error") and not data.get("choices"):
            raise ModelError(f"{label} reported an error: {_snippet(str(data['error']))}", retryable=True)
        return data

    def _read_answer(self, data: Mapping[str, Any], started: float) -> ChatResult:
        try:
            choice = data["choices"][0]
            text = choice["message"].get("content") or ""
        except (KeyError, IndexError, TypeError, AttributeError) as exc:
            raise ModelError(f"{self.service.label} reply was not in the expected shape: {exc!r}") from exc
        usage = data.get("usage") or {}
        return ChatResult(
            text=text,
            model=data.get("model") or self.service.model,
            tokens_in=usage.get("prompt_tokens"),
            tokens_out=usage.get("completion_tokens"),
            cost_usd=_cost(usage),
            duration_ms=int((time.monotonic() - started) * 1000),
            truncated=choice.get("finish_reason") == "length",
        )

    def _log_usage(self, result: ChatResult, job_id: Optional[str]) -> None:
        if self.usage_logger is None:
            return
        try:
            self.usage_logger(service=self.service.name, model=result.model, job_id=job_id,
                              tokens_in=result.tokens_in, tokens_out=result.tokens_out,
                              duration_ms=result.duration_ms, cost_usd=result.cost_usd)
        except Exception:  # the answer is already paid for; bookkeeping trouble must not lose it
            log.exception("could not write the usage log")


def _cost(usage: Mapping[str, Any]) -> Optional[float]:
    """What the call cost, in dollars, as the service reported it; None when it didn't say."""
    if usage.get("cost_in_usd_ticks") is not None:      # xAI
        return float(usage["cost_in_usd_ticks"]) * USD_PER_XAI_TICK
    for key in ("costInUSD", "cost"):                   # TrueFoundry, and others
        if usage.get(key) is not None:
            return float(usage[key])
    return None


def _retry_after(response: httpx.Response) -> Optional[float]:
    """The server's own "try again in N seconds", capped so one call can't stall a test for long."""
    raw = response.headers.get("retry-after", "")
    try:
        return min(float(raw), MAX_RETRY_AFTER_SECONDS) if raw else None
    except ValueError:
        return None


def _snippet(text: str, limit: int = 200) -> str:
    return " ".join(text.split())[:limit]
