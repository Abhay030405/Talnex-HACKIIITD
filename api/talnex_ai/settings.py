"""Settings for the TalNex API.

This is the only module that reads environment variables. Everything else is handed a
Settings object. If anything is missing or malformed, loading stops with one message that
lists every problem, so a bad .env is fixed in one go instead of one restart per mistake.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Mapping, Optional

# Every model call names one of these fixed jobs. The model itself is chosen in .env, never in code.
MODEL_ROLES = ("claim_reader", "test_planner", "agent", "proof_checker", "chat")


class SettingsError(RuntimeError):
    """Raised when the environment is missing a required value or has a bad one."""


@dataclass(frozen=True)
class S3Settings:
    endpoint: str
    region: str
    bucket: str
    access_key: str
    secret_key: str


@dataclass(frozen=True)
class ModelService:
    """One model service with an OpenAI-style chat address, and the one model it uses for every job."""

    name: str       # short name for the usage log: "xai" or "truefoundry"
    label: str      # name shown in errors and logs
    base_url: str
    api_key: str
    model: str


@dataclass(frozen=True)
class LLMSettings:
    primary: ModelService              # Grok on xAI: answers every call
    fallback: Optional[ModelService]   # TrueFoundry: used only when the primary fails; None when not set
    temperature: float
    max_retries: int
    timeout_seconds: float
    max_tokens: int = 16384            # sent on every call without its own cap
    # After the primary refuses for an account reason (no credits, bad key), skip it this long
    primary_cooldown_seconds: int = 600


@dataclass(frozen=True)
class LimitSettings:
    """Hard caps that keep testing a live site polite and cheap."""

    max_tries_per_claim: int
    max_agent_runs_per_project: int
    sleeping_host_wait_seconds: int
    extra_tests_per_claim: int = 1


@dataclass(frozen=True)
class TinyFishKey:
    label: str  # a short name used in logs and the usage log, never the key itself
    key: str


@dataclass(frozen=True)
class TinyFishSettings:
    """TinyFish: one or more API keys (each account has its own credit), addresses, prices and the spending limit."""

    keys: tuple[TinyFishKey, ...]
    agent_base_url: str
    browser_base_url: str
    fetch_base_url: str
    session_timeout_seconds: int
    parallel_runs: int
    budget_usd: float           # credit we may use per key
    reserve_usd: float          # kept back per key: paid calls stop before touching it
    agent_step_usd: float
    browser_minute_usd: float
    search_base_url: str = ""   # empty means web search is off, and checks that need it say so


@dataclass(frozen=True)
class RunnerSettings:
    """Caps on one browser test run, so a confused model can't wander off or keep a session billing."""

    max_actions: int
    max_actions_per_step: int
    max_seconds: int
    snapshot_chars: int
    uploads_dir: str
    screen_fps: float = 2.0     # live view: frames of the remote browser per second (0 turns the live screen off)
    screen_quality: int = 50    # live view: JPEG quality of those frames
    screen_width: int = 960     # live view: widest frame in pixels
    seconds_per_step: int = 60  # a longer plan gets more time: the limit is the larger of max_seconds and this per step
    model_free_steps: bool = True  # steps that name one clear action are done by plain code, with no model call


@dataclass(frozen=True)
class Settings:
    database_url: str
    s3: S3Settings
    llm: LLMSettings
    limits: LimitSettings
    tinyfish: TinyFishSettings
    runner: RunnerSettings
    # A Chrome-over-CDP endpoint used as a backup browser when TinyFish is unavailable. Hosted Browserless /stealth also
    # solves CAPTCHAs during the test; a self-hosted container cannot. Empty: off.
    browserless_cdp_url: str = ""
    browserless_token: str = ""


class _Env:
    """Reads typed values from the environment and collects problems instead of failing on the first."""

    def __init__(self, source: Mapping[str, str]):
        self._source = source
        self.problems: list[str] = []

    def _raw(self, name: str) -> str:
        return self._source.get(name, "").strip()

    def required(self, name: str) -> str:
        value = self._raw(name)
        if not value:
            self.problems.append(f"{name} is missing")
        return value

    def optional(self, name: str, default: str = "") -> str:
        return self._raw(name) or default

    def url(self, name: str, required: bool = True) -> str:
        value = self.required(name) if required else self.optional(name)
        return value.rstrip("/")

    def whole(self, name: str, default: int) -> int:
        raw = self._raw(name)
        if not raw:
            return default
        if raw.isdigit() and int(raw) > 0:
            return int(raw)
        self.problems.append(f"{name} must be a positive whole number (got {raw!r})")
        return default

    def decimal(self, name: str, default: float, low: float, high: float) -> float:
        value = self.decimal_or_none(name, low, high)
        return default if value is None else value

    def decimal_or_none(self, name: str, low: float, high: float) -> Optional[float]:
        raw = self._raw(name)
        if not raw:
            return None
        try:
            value = float(raw)
        except ValueError:
            value = None
        if value is None or not low <= value <= high:
            self.problems.append(f"{name} must be a number between {low:g} and {high:g} (got {raw!r})")
            return None
        return value

    def one_of(self, name: str, default: str, options: tuple[str, ...]) -> str:
        value = self._raw(name).lower() or default
        if value not in options:
            self.problems.append(f"{name} must be one of {', '.join(options)} (got {value!r})")
            return default
        return value

    def stop_if_bad(self) -> None:
        if self.problems:
            raise SettingsError("Bad settings, see .env.example:\n  - " + "\n  - ".join(self.problems))


def parse_tinyfish_keys(pool: str, single: str = "") -> tuple[TinyFishKey, ...]:
    """Read TINYFISH_API_KEYS: a comma-separated list of `label=key` or bare `key` entries (bare ones are
    labelled k1, k2, ...). Falls back to TINYFISH_API_KEY. No key at all is allowed: only calls that
    actually need TinyFish will fail."""
    keys = []
    for number, entry in enumerate((e.strip() for e in pool.split(",") if e.strip()), start=1):
        label, sep, key = entry.partition("=")
        label, key = (label.strip(), key.strip()) if sep else (f"k{number}", entry)
        if not label or not key or not all(c.isalnum() or c == "-" for c in label):
            raise SettingsError(f"TINYFISH_API_KEYS entry {number} needs a label of letters, digits or dashes, and a key")
        keys.append(TinyFishKey(label, key))
    if not keys and single.strip():
        keys.append(TinyFishKey("main", single.strip()))
    labels = [k.label for k in keys]
    if len(set(labels)) != len(labels):
        raise SettingsError("TINYFISH_API_KEYS uses the same label twice")
    return tuple(keys)


def load(source: Optional[Mapping[str, str]] = None) -> Settings:
    """Build Settings from the environment (or from `source`, which tests use)."""
    env = _Env(os.environ if source is None else source)

    s3 = S3Settings(
        endpoint=env.url("S3_ENDPOINT"),
        region=env.required("S3_REGION"),
        bucket=env.required("S3_BUCKET"),
        access_key=env.required("S3_ACCESS_KEY"),
        secret_key=env.required("S3_SECRET_KEY"),
    )
    # The primary key and model may be empty here so the settings still load; the model client
    # stops with a clear message when it is built without them. The fallback is all or nothing.
    fallback_values = {name: env.optional(name) for name in ("TRUEFOUNDRY_BASE_URL", "TRUEFOUNDRY_API_KEY", "TRUEFOUNDRY_MODEL")}
    fallback = None
    if any(fallback_values.values()):
        missing = [name for name, value in fallback_values.items() if not value]
        if missing:
            env.problems.append(f"the TrueFoundry fallback is half set; also set {', '.join(missing)} (or clear all three)")
        fallback = ModelService("truefoundry", "TrueFoundry", fallback_values["TRUEFOUNDRY_BASE_URL"].rstrip("/"),
                                fallback_values["TRUEFOUNDRY_API_KEY"], fallback_values["TRUEFOUNDRY_MODEL"])
    llm = LLMSettings(
        primary=ModelService("xai", "Grok (xAI)", env.url("XAI_BASE_URL"), env.optional("XAI_API_KEY"),
                             env.optional("XAI_MODEL")),
        fallback=fallback,
        temperature=env.decimal("LLM_TEMPERATURE", 0.1, 0.0, 2.0),
        max_retries=env.whole("LLM_MAX_RETRIES", 3),
        timeout_seconds=float(env.whole("LLM_TIMEOUT_SECONDS", 120)),
        max_tokens=env.whole("LLM_MAX_TOKENS", 16384),
        primary_cooldown_seconds=env.whole("LLM_PRIMARY_COOLDOWN_SECONDS", 600),
    )
    limits = LimitSettings(
        max_tries_per_claim=env.whole("MAX_TRIES_PER_CLAIM", 3),
        max_agent_runs_per_project=env.whole("MAX_AGENT_RUNS_PER_PROJECT", 30),
        sleeping_host_wait_seconds=env.whole("SLEEPING_HOST_WAIT_SECONDS", 60),
        extra_tests_per_claim=env.whole("EXTRA_TESTS_PER_CLAIM", 1),
    )
    try:
        tinyfish_keys = parse_tinyfish_keys(env.optional("TINYFISH_API_KEYS"), env.optional("TINYFISH_API_KEY"))
    except SettingsError as err:
        env.problems.append(str(err))
        tinyfish_keys = ()
    tinyfish = TinyFishSettings(
        keys=tinyfish_keys,
        agent_base_url=env.url("TINYFISH_AGENT_BASE_URL"),
        browser_base_url=env.url("TINYFISH_BROWSER_BASE_URL"),
        fetch_base_url=env.url("TINYFISH_FETCH_BASE_URL"),
        session_timeout_seconds=env.whole("TINYFISH_SESSION_TIMEOUT_SECONDS", 300),
        parallel_runs=env.whole("TINYFISH_PARALLEL_RUNS", 5),
        budget_usd=env.decimal("TINYFISH_BUDGET_USD", 10.0, 0.0, 100_000.0),
        reserve_usd=env.decimal("TINYFISH_BUDGET_RESERVE_USD", 2.0, 0.0, 100_000.0),
        agent_step_usd=env.decimal("TINYFISH_AGENT_STEP_USD", 0.016, 0.0, 10.0),
        browser_minute_usd=env.decimal("TINYFISH_BROWSER_MINUTE_USD", 0.002, 0.0, 10.0),
        search_base_url=env.url("TINYFISH_SEARCH_BASE_URL", required=False),
    )
    runner = RunnerSettings(
        max_actions=env.whole("RUNNER_MAX_ACTIONS", 40),
        max_actions_per_step=env.whole("RUNNER_MAX_ACTIONS_PER_STEP", 6),
        max_seconds=env.whole("RUNNER_MAX_SECONDS", 240),
        seconds_per_step=env.whole("RUNNER_SECONDS_PER_STEP", 60),
        snapshot_chars=env.whole("RUNNER_SNAPSHOT_CHARS", 6000),
        model_free_steps=env.one_of("RUNNER_MODEL_FREE_STEPS", "1", ("0", "1")) == "1",
        screen_fps=env.decimal("LIVE_SCREEN_FPS", 2.0, 0.0, 5.0),
        screen_quality=env.whole("LIVE_SCREEN_QUALITY", 50),
        screen_width=env.whole("LIVE_SCREEN_WIDTH", 960),
        uploads_dir=env.optional("TEST_FILES_DIR", "testdata"),
    )
    database_url = env.required("DATABASE_URL")

    env.stop_if_bad()
    return Settings(database_url=database_url, s3=s3, llm=llm, limits=limits, tinyfish=tinyfish, runner=runner,
                    browserless_cdp_url=env.url("BROWSERLESS_CDP_URL", required=False),
                    browserless_token=env.optional("BROWSERLESS_TOKEN"))
