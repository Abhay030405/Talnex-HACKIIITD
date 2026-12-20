import pytest

from talnex_ai import settings

MINIMAL = {
    "DATABASE_URL": "postgres://talnex@localhost/talnex",
    "S3_ENDPOINT": "http://localhost:9000/",
    "S3_REGION": "auto",
    "S3_BUCKET": "talnex",
    "S3_ACCESS_KEY": "access",
    "S3_SECRET_KEY": "secret",
    "XAI_BASE_URL": "https://api.x.ai/v1/",
    "TINYFISH_AGENT_BASE_URL": "https://agent.tinyfish.test",
    "TINYFISH_BROWSER_BASE_URL": "https://browser.tinyfish.test",
    "TINYFISH_FETCH_BASE_URL": "https://fetch.tinyfish.test",
}


def test_minimal_env_loads_with_defaults():
    s = settings.load(MINIMAL)
    assert s.s3.endpoint == "http://localhost:9000"
    assert s.llm.primary.base_url == "https://api.x.ai/v1"
    assert s.llm.primary.name == "xai" and s.llm.fallback is None
    assert s.limits.max_tries_per_claim == 3
    assert s.limits.max_agent_runs_per_project == 30


def test_every_missing_value_is_named_at_once():
    with pytest.raises(settings.SettingsError) as err:
        settings.load({})
    message = str(err.value)
    for name in MINIMAL:
        assert name in message


def test_the_fallback_is_all_or_nothing():
    full = dict(MINIMAL, TRUEFOUNDRY_BASE_URL="https://gateway.test/", TRUEFOUNDRY_API_KEY="k",
                TRUEFOUNDRY_MODEL="tfy-managed/sonnet")
    s = settings.load(full)
    assert s.llm.fallback.base_url == "https://gateway.test" and s.llm.fallback.model == "tfy-managed/sonnet"
    with pytest.raises(settings.SettingsError, match="TRUEFOUNDRY_MODEL"):
        settings.load(dict(full, TRUEFOUNDRY_MODEL=""))


@pytest.mark.parametrize("name, value", [
    ("MAX_TRIES_PER_CLAIM", "0"),
    ("MAX_TRIES_PER_CLAIM", "-2"),
    ("RUNNER_MAX_ACTIONS", "five"),
    ("LLM_TEMPERATURE", "3"),
    ("LLM_TEMPERATURE", "warm"),
    ("LLM_MAX_RETRIES", "many"),
])
def test_bad_values_are_rejected(name, value):
    with pytest.raises(settings.SettingsError, match=name):
        settings.load(dict(MINIMAL, **{name: value}))


def test_secrets_never_appear_in_errors():
    with pytest.raises(settings.SettingsError) as err:
        settings.load(dict(MINIMAL, S3_SECRET_KEY="", XAI_API_KEY="xai-very-secret", TRUEFOUNDRY_API_KEY="tfy-very-secret", MAX_TRIES_PER_CLAIM="x"))
    assert "very-secret" not in str(err.value)


def test_model_free_steps_can_be_switched_off_and_on():
    assert settings.load(MINIMAL).runner.model_free_steps is True
    assert settings.load(dict(MINIMAL, RUNNER_MODEL_FREE_STEPS="0")).runner.model_free_steps is False
    with pytest.raises(settings.SettingsError, match="RUNNER_MODEL_FREE_STEPS"):
        settings.load(dict(MINIMAL, RUNNER_MODEL_FREE_STEPS="2"))
