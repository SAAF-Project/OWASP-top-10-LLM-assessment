"""Synthetic provider-boundary tests only; fake SDKs and no target assessment."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from owasp_llm_audit import auditor, cli, providers
from owasp_llm_audit.controls import Control

VALID = '{"verdict":"PASS","findings":[],"remediation":[]}'
CONTROL = Control("LLM01", "Synthetic control", "Synthetic definition")


def fake_sdk(monkeypatch, *, text=VALID, finish="stop", count=1, index=0, **message_fields):
    class FakeError(Exception):
        pass
    message = SimpleNamespace(role="assistant", content=text, tool_calls=None,
                              function_call=None, refusal=None)
    for key, value in message_fields.items():
        setattr(message, key, value)
    response = SimpleNamespace(choices=[SimpleNamespace(index=index, finish_reason=finish, message=message)] * count)
    client = Mock()
    client.chat.completions.create.return_value = response
    sdk = SimpleNamespace(OpenAIError=FakeError, OpenAI=Mock(return_value=client),
                          DefaultHttpxClient=Mock(return_value=Mock()))
    monkeypatch.setattr(providers.importlib, "import_module", lambda name: sdk)
    return sdk, client


def configured_openai(**overrides):
    options = dict(provider="openai", model="synthetic-model", env={"OPENAI_API_KEY": "synthetic-key"})
    options.update(overrides)
    return providers.resolve_config(**options)


def test_default_anthropic_binding_ignores_generic_routing_and_key():
    config = providers.resolve_config(env={
        "ANTHROPIC_API_KEY": "synthetic-native", "SAAF_LLM_API_KEY": "synthetic-other",
        "SAAF_LLM_PROVIDER": "openai",
    })
    assert (config.provider, config.model, config.base_url, config.key_env) == (
        "anthropic", auditor.MODEL, "https://api.anthropic.com", "ANTHROPIC_API_KEY")
    assert config.api_key == "synthetic-native"
    assert "synthetic-native" not in repr(config)


def test_legacy_endpoint_requires_explicit_choice():
    env = {"ANTHROPIC_BASE_URL": "https://tenant.invalid", "ANTHROPIC_API_KEY": "synthetic-native"}
    with pytest.raises(providers.ProviderConfigurationError, match="destination explicitly"):
        providers.resolve_config(env=env)
    config = providers.resolve_config(env=env, base_url="https://api.anthropic.com")
    assert config.base_url == "https://api.anthropic.com"


def test_anthropic_bearer_is_not_inherited_by_the_selected_sdk(monkeypatch):
    cfg = providers.resolve_config(env={"ANTHROPIC_API_KEY": "synthetic-api-key"})
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "synthetic-bearer")
    with pytest.raises(providers.ProviderConfigurationError, match="ambient Anthropic bearer token"):
        providers.create_client(cfg)


@pytest.mark.parametrize("options", [
    {"provider": "unsupported"}, {"provider": "openai"}, {"model": " "},
    {"base_url": "http://api.anthropic.com"},
    {"base_url": "https://synthetic-user:synthetic-secret@api.anthropic.com"},
    {"base_url": "https://api.anthropic.com?key=synthetic-secret"},
    {"base_url": "https://api.anthropic.com#synthetic-secret"},
    {"base_url": "https://api.anthropic.com:8443"},
    {"base_url": "https://api.anthropic.com:invalid"},
    {"base_url": "https://[invalid"}, {"base_url": " https://api.anthropic.com"},
    {"base_url": "https://tenant.invalid/v1"}, {"key_env": "not a variable"},
])
def test_ambiguous_binding_fails_without_echoing_credentials(options):
    with pytest.raises(providers.ProviderConfigurationError) as error:
        providers.resolve_config(env={"ANTHROPIC_API_KEY": "synthetic-key"}, **options)
    assert "synthetic-secret" not in str(error.value)


@pytest.mark.parametrize("env", [
    {}, {"SAAF_LLM_API_KEY": "synthetic-other"},
    {"ANTHROPIC_API_KEY": "synthetic-key", "ANTHROPIC_CUSTOM_HEADERS": "secret: synthetic-secret"},
])
def test_missing_native_key_or_ambient_headers_are_refused(env):
    with pytest.raises(providers.ProviderConfigurationError):
        providers.resolve_config(env=env)


def test_custom_endpoint_binds_only_the_explicit_key_and_transport(monkeypatch):
    sdk, client = fake_sdk(monkeypatch)
    config = configured_openai(base_url="https://tenant.invalid/v1", key_env="TENANT_KEY", env={
        "TENANT_KEY": "synthetic-tenant", "OPENAI_API_KEY": "synthetic-native",
    })
    adapter = providers.create_client(config)
    sdk.DefaultHttpxClient.assert_called_once_with(follow_redirects=False, trust_env=False)
    sdk.OpenAI.assert_called_once_with(
        api_key="synthetic-tenant", base_url="https://tenant.invalid/v1", timeout=60.0,
        max_retries=0, http_client=sdk.DefaultHttpxClient.return_value, organization="", project="",
    )
    result = auditor.assess("Synthetic material only", CONTROL, adapter, model=config.model)
    assert result.verdict == "PASS"
    request = client.chat.completions.create.call_args.kwargs
    assert request["model"] == "synthetic-model" and request["max_completion_tokens"] == 2048
    assert request["messages"][0]["role"] == "system"
    assert "stream" not in request and "tools" not in request


@pytest.mark.parametrize("changes", [
    {"finish": None}, {"finish": "length"}, {"finish": "content_filter"},
    {"count": 0}, {"count": 2}, {"content": None}, {"role": "tool"},
    {"tool_calls": ["synthetic tool marker"]}, {"refusal": "synthetic refusal"},
    {"function_call": "synthetic function marker"},
    {"index": False}, {"tool_calls": {}}, {"function_call": {}}, {"refusal": False},
    {"text": '{"verdict":"FAIL","verdict":"PASS","findings":[],"remediation":[]}'},
    {"text": '{"verdict":"PASS","findings":[],"remediation":[],"extra":NaN}'},
    {"text": '{"verdict":"UNKNOWN","findings":[],"remediation":[]}'},
])
def test_openai_outcomes_retain_canonical_not_assessed(monkeypatch, changes):
    fake_sdk(monkeypatch, **changes)
    result = auditor.assess("Synthetic material only", CONTROL, providers.create_client(configured_openai()))
    assert result.verdict == "NOT_ASSESSED"


@pytest.mark.parametrize("control_id", ["LLM03", "LLM09", "LLM10"])
def test_openai_never_na_uses_the_canonical_guard(monkeypatch, control_id):
    fake_sdk(monkeypatch, text='{"verdict":"N-A","findings":[],"remediation":[]}')
    result = auditor.assess("Synthetic material only", Control(control_id, "Synthetic", "Synthetic"),
                            providers.create_client(configured_openai()))
    assert result.verdict == "WARN" and "can never be N-A" in result.findings[-1]


def test_openai_failure_is_unknown_redacted_and_not_retried(monkeypatch):
    sdk, client = fake_sdk(monkeypatch)
    client.chat.completions.create.side_effect = sdk.OpenAIError("synthetic-secret")
    result = auditor.assess("Synthetic material only", CONTROL, providers.create_client(configured_openai()))
    assert result.verdict == "NOT_ASSESSED" and "synthetic-secret" not in str(result)
    assert client.chat.completions.create.call_count == 1


def test_missing_sdk_is_a_configuration_failure(monkeypatch):
    def missing(name):
        raise ImportError("synthetic detail")
    monkeypatch.setattr(providers.importlib, "import_module", missing)
    with pytest.raises(providers.ProviderConfigurationError, match="unavailable"):
        providers.create_client(configured_openai())


def test_canonical_cli_provider_selection_keeps_citations_and_snapshot(monkeypatch, tmp_path):
    payload = {"verdict": "WARN", "findings": ["provided-description.txt:2 synthetic observation"],
               "remediation": ["Review synthetic evidence"]}
    sdk, client = fake_sdk(monkeypatch, text=json.dumps(payload))
    monkeypatch.setenv("TENANT_KEY", "synthetic-tenant")
    output = tmp_path / "synthetic.md"
    assert cli.main(["Synthetic single-line description", "--text", "--control", "LLM01",
                     "--provider", "openai", "--model", "synthetic-model",
                     "--base-url", "https://tenant.invalid/v1", "--api-key-env", "TENANT_KEY",
                     "--strict", "--output", str(output)]) == 2
    assert "citation unverified" in output.read_text()
    assert "1| Synthetic single-line description" in client.chat.completions.create.call_args.kwargs["messages"][1]["content"]
    assert client.chat.completions.create.call_count == 1
    client.close.assert_called_once()


def test_incomplete_openai_cli_result_keeps_exit_three(monkeypatch, tmp_path):
    fake_sdk(monkeypatch, finish="length")
    monkeypatch.setenv("OPENAI_API_KEY", "synthetic-key")
    output = tmp_path / "synthetic-incomplete.md"
    assert cli.main(["Synthetic description", "--text", "--control", "LLM01", "--provider", "openai",
                     "--model", "synthetic-model", "--output", str(output)]) == 3
    assert "NOT_ASSESSED" in output.read_text()
