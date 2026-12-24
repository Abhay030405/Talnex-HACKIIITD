import json

import httpx
import pytest

from talnex_ai import settings
from talnex_ai.llm.client import ChatClient, ModelError
from talnex_ai.llm.provider import FallbackClient, build_llm_client

ENV = {
    "DATABASE_URL": "postgres://x", "S3_ENDPOINT": "http://s3:9000", "S3_REGION": "auto", "S3_BUCKET": "b",
    "S3_ACCESS_KEY": "a", "S3_SECRET_KEY": "s",
    "XAI_BASE_URL": "https://x.test/v1", "XAI_API_KEY": "xai-test", "XAI_MODEL": "grok-test", "LLM_MAX_RETRIES": "2",
    "TINYFISH_AGENT_BASE_URL": "https://agent.tf.test", "TINYFISH_BROWSER_BASE_URL": "https://browser.tf.test",
    "TINYFISH_FETCH_BASE_URL": "https://fetch.tf.test",
}
FALLBACK = {"TRUEFOUNDRY_BASE_URL": "https://tf.test/", "TRUEFOUNDRY_API_KEY": "tfy-test",
            "TRUEFOUNDRY_MODEL": "tfy-managed/sonnet-test"}


def answer(text="{}", *, usage=None, finish="stop", model="grok-test"):
    return {"model": model, "choices": [{"message": {"content": text}, "finish_reason": finish}],
            "usage": {"prompt_tokens": 100, "completion_tokens": 20, **(usage or {})}}


class FakeServer:
    """Plays a model service: hands back the queued replies in order and records every request."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.requests = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        status, body, headers = reply if len(reply) == 3 else (*reply, {})
        return httpx.Response(status, json=body, headers=headers)


def client(server, env=None, logged=None, which="primary"):
    cfg = settings.load(dict(ENV, **(env or {}))).llm
    waits = []
    c = ChatClient(getattr(cfg, which), cfg, (lambda **row: logged.append(row)) if logged is not None else None,
                   http=httpx.Client(transport=httpx.MockTransport(server)), sleep=waits.append)
    return c, waits


def test_a_call_sends_the_model_and_logs_usage():
    server, logged = FakeServer((200, answer('{"ok": true}', usage={"cost_in_usd_ticks": 20_000_000}))), []
    c, _ = client(server, logged=logged)
    result = c.chat("test_planner", [{"role": "user", "content": "plan it"}], job_id="j1")

    sent = json.loads(server.requests[0].content)
    assert server.requests[0].url == "https://x.test/v1/chat/completions"
    assert server.requests[0].headers["authorization"] == "Bearer xai-test"
    assert sent["model"] == "grok-test" and sent["temperature"] == 0.1 and sent["max_tokens"] == 16384
    assert result.text == '{"ok": true}' and result.cost_usd == pytest.approx(0.002) and not result.truncated
    assert logged == [{"service": "xai", "model": "grok-test", "job_id": "j1", "tokens_in": 100,
                       "tokens_out": 20, "duration_ms": result.duration_ms, "cost_usd": result.cost_usd}]


def test_truefoundry_cost_is_read_too():
    c, _ = client(FakeServer((200, answer(usage={"costInUSD": 0.0004}))), env=FALLBACK, which="fallback")
    assert c.chat("chat", []).cost_usd == 0.0004


def test_per_call_overrides():
    server = FakeServer((200, answer()))
    c, _ = client(server)
    c.chat("test_planner", [], temperature=0.0, max_tokens=500, response_format={"type": "json_object"})
    sent = json.loads(server.requests[0].content)
    assert sent["temperature"] == 0.0 and sent["max_tokens"] == 500
    assert sent["response_format"] == {"type": "json_object"}


def test_rate_limit_is_retried_using_the_servers_wait():
    server = FakeServer((429, {"error": "slow down"}, {"retry-after": "7"}), (200, answer()))
    c, waits = client(server)
    assert c.chat("test_planner", []).text == "{}"
    assert waits == [7.0]


def test_server_errors_back_off_then_give_up():
    server = FakeServer((503, {}), (502, {}), (500, {"oops": 1}))
    c, waits = client(server)
    with pytest.raises(ModelError) as err:
        c.chat("test_planner", [])
    assert err.value.status == 500
    assert waits == [1.0, 2.0]
    assert len(server.requests) == 3


def test_network_drop_is_retried():
    server = FakeServer(httpx.ConnectError("no route"), (200, answer()))
    c, waits = client(server)
    assert c.chat("test_planner", []).text == "{}"
    assert waits == [1.0]


def test_our_own_mistakes_are_not_retried():
    server = FakeServer((401, {"error": "bad key"}))
    c, waits = client(server)
    with pytest.raises(ModelError, match="401"):
        c.chat("test_planner", [])
    assert waits == [] and len(server.requests) == 1


def test_an_error_hidden_in_a_200_is_retried():
    server = FakeServer((200, {"error": {"message": "upstream overloaded"}}), (200, answer()))
    c, waits = client(server)
    assert c.chat("test_planner", []).text == "{}"
    assert len(waits) == 1


def test_cut_off_answers_are_marked():
    c, _ = client(FakeServer((200, answer('{"steps": [', finish="length"))))
    assert c.chat("test_planner", []).truncated


def test_a_broken_usage_log_does_not_lose_the_answer():
    def broken(**row):
        raise RuntimeError("db down")

    cfg = settings.load(ENV).llm
    c = ChatClient(cfg.primary, cfg, broken, http=httpx.Client(transport=httpx.MockTransport(FakeServer((200, answer())))))
    assert c.chat("test_planner", []).text == "{}"


def test_missing_key_or_model_is_a_clear_settings_error():
    with pytest.raises(settings.SettingsError, match="XAI_"):
        client(FakeServer(), env={"XAI_API_KEY": ""})
    with pytest.raises(settings.SettingsError, match="model"):
        client(FakeServer(), env={"XAI_MODEL": ""})
    c, _ = client(FakeServer())
    with pytest.raises(ValueError, match="unknown model role"):
        c.chat("poet", [])


def test_the_fallback_answers_when_grok_fails():
    grok, _ = client(FakeServer((401, {"error": "bad key"})))
    tf_server, logged = FakeServer((200, answer("from sonnet", model="sonnet"))), []
    tf, _ = client(tf_server, env=FALLBACK, logged=logged, which="fallback")
    result = FallbackClient(grok, tf).chat("chat", [{"role": "user", "content": "hi"}], job_id="j2")
    assert result.text == "from sonnet"
    assert tf_server.requests[0].url == "https://tf.test/chat/completions"
    assert json.loads(tf_server.requests[0].content)["model"] == "tfy-managed/sonnet-test"
    assert logged[0]["service"] == "truefoundry" and logged[0]["job_id"] == "j2"


def test_the_fallback_is_not_asked_when_grok_answers():
    grok, _ = client(FakeServer((200, answer("from grok"))))
    tf_server = FakeServer()
    tf, _ = client(tf_server, env=FALLBACK, which="fallback")
    assert FallbackClient(grok, tf).chat("chat", []).text == "from grok"
    assert tf_server.requests == []


def test_without_a_fallback_the_grok_error_is_raised():
    grok, _ = client(FakeServer((400, {"error": "bad request"})))
    with pytest.raises(ModelError, match="400"):
        FallbackClient(grok).chat("chat", [])


def test_build_uses_the_fallback_only_when_set():
    assert build_llm_client(settings.load(ENV)).fallback is None
    built = build_llm_client(settings.load(dict(ENV, **FALLBACK)))
    assert built.fallback.service.model == "tfy-managed/sonnet-test"
    assert built.fallback.service.base_url == "https://tf.test"


def test_an_account_refusal_skips_grok_for_a_while():
    now = [100.0]
    grok_server = FakeServer((402, {"error": "out of credits"}), (200, answer("grok is back")))
    grok, _ = client(grok_server)
    tf_server = FakeServer((200, answer("one")), (200, answer("two")))
    tf, _ = client(tf_server, env=FALLBACK, which="fallback")
    both = FallbackClient(grok, tf, cooldown_seconds=600, clock=lambda: now[0])
    assert both.chat("chat", []).text == "one"
    assert both.chat("chat", []).text == "two"          # Grok is not asked again while it is out
    assert len(grok_server.requests) == 1
    now[0] += 601
    assert both.chat("chat", []).text == "grok is back"  # after the wait, Grok is tried again


def test_a_passing_error_does_not_skip_grok():
    grok_server = FakeServer((400, {"error": "bad request"}), (200, answer("grok")))
    grok, _ = client(grok_server)
    tf, _ = client(FakeServer((200, answer("tf"))), env=FALLBACK, which="fallback")
    both = FallbackClient(grok, tf)
    assert both.chat("chat", []).text == "tf"
    assert both.chat("chat", []).text == "grok"
