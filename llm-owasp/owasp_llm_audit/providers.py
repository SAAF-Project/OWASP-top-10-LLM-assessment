"""Explicit provider binding for the maintained CLI; no routing/model fallback.

Port of huisman's provider-selection proposal in PR #7. The historical shared
wrapper is not imported: canonical response validation remains in auditor.py.
"""
from __future__ import annotations

import importlib
import os
import re
from dataclasses import dataclass, field
from types import SimpleNamespace
from urllib.parse import urlsplit, urlunsplit


class ProviderConfigurationError(ValueError):
    """The selected provider cannot be safely constructed; no request was made."""


class ProviderFailure(RuntimeError):
    """Provider outcome is unknown; never retry implicitly or expose its text."""


@dataclass(frozen=True)
class ProviderConfig:
    provider: str
    model: str
    base_url: str
    key_env: str
    api_key: str = field(repr=False)


_DEFAULTS = {
    "anthropic": ("https://api.anthropic.com", "ANTHROPIC_API_KEY"),
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY"),
}


def resolve_config(provider="anthropic", model=None, base_url=None, key_env=None,
                   *, env=None, default_model="claude-opus-4-6") -> ProviderConfig:
    env = os.environ if env is None else env
    if provider not in _DEFAULTS:
        raise ProviderConfigurationError("Unsupported provider")
    official, native_key = _DEFAULTS[provider]
    sdk_prefix = provider.upper()
    if base_url is None and env.get(f"{sdk_prefix}_BASE_URL", "").strip():
        raise ProviderConfigurationError("Select the destination explicitly with --base-url")
    if provider == "anthropic" and env.get("ANTHROPIC_AUTH_TOKEN"):
        raise ProviderConfigurationError("Unset the ambient Anthropic bearer token to use an explicitly bound key")
    model = default_model if provider == "anthropic" and model is None else model
    if not isinstance(model, str) or not model.strip():
        raise ProviderConfigurationError("Select an explicit non-empty model for this provider")
    endpoint = official if base_url is None else base_url
    try:
        if not isinstance(endpoint, str) or any(c.isspace() or ord(c) < 32 for c in endpoint):
            raise ValueError
        parts = urlsplit(endpoint)
        if (parts.scheme != "https" or not parts.hostname or parts.port not in (None, 443)
                or "@" in parts.netloc or parts.query or parts.fragment
                or not re.fullmatch(r"[A-Za-z0-9.-]+", parts.hostname)):
            raise ValueError
        endpoint = urlunsplit(("https", parts.hostname.lower(), parts.path.rstrip("/"), "", ""))
    except ValueError:
        raise ProviderConfigurationError("Use an unambiguous HTTPS endpoint without credentials, query or fragment") from None
    if endpoint != official and key_env is None:
        raise ProviderConfigurationError("A custom endpoint requires an explicit --api-key-env binding")
    key_env = native_key if key_env is None else key_env
    if not isinstance(key_env, str) or not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key_env):
        raise ProviderConfigurationError("Select a valid credential environment-variable name")
    key = env.get(key_env)
    if not isinstance(key, str) or not key or any(c.isspace() or ord(c) < 32 for c in key):
        raise ProviderConfigurationError("The selected credential environment variable is missing or invalid")
    if env.get(f"{sdk_prefix}_CUSTOM_HEADERS"):
        raise ProviderConfigurationError("Ambient SDK custom headers must be unset for explicit credential binding")
    return ProviderConfig(provider, model, endpoint, key_env, key)


class _OpenAIMessages:
    """Adapt only a completed single visible message to the canonical validator."""

    def __init__(self, client, sdk):
        self.client, self.sdk = client, sdk
        self.messages = self

    def close(self):
        self.client.close()

    def create(self, *, model, max_tokens, system, messages):
        try:
            response = self.client.chat.completions.create(
                model=model, max_completion_tokens=max_tokens,
                messages=[{"role": "system", "content": system}, *messages],
            )
        except self.sdk.OpenAIError:
            raise ProviderFailure("Provider failure; outcome not assessed") from None
        incomplete = SimpleNamespace(stop_reason=None, content=[])
        choices = getattr(response, "choices", None)
        if not isinstance(choices, list) or len(choices) != 1:
            return incomplete
        choice = choices[0]
        message = getattr(choice, "message", None)
        index = getattr(choice, "index", None)
        tools = getattr(message, "tool_calls", None)
        if (type(index) is not int or index != 0 or getattr(choice, "finish_reason", None) != "stop"
                or getattr(message, "role", None) != "assistant"
                or (tools is not None and (not isinstance(tools, list) or tools))
                or getattr(message, "function_call", None) is not None
                or getattr(message, "refusal", None) is not None
                or not isinstance(getattr(message, "content", None), str)):
            return incomplete
        return SimpleNamespace(stop_reason="end_turn", content=[SimpleNamespace(text=message.content)])


def create_client(config: ProviderConfig):
    """Construct the selected SDK only; no request, auto-retry or redirect."""
    if config.provider == "anthropic" and os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        raise ProviderConfigurationError("Unset the ambient Anthropic bearer token to use an explicitly bound key")
    if os.environ.get(f"{config.provider.upper()}_CUSTOM_HEADERS"):
        raise ProviderConfigurationError("Ambient SDK custom headers must be unset for explicit credential binding")
    try:
        sdk = importlib.import_module(config.provider)
    except ImportError:
        raise ProviderConfigurationError("The selected provider SDK is unavailable in this environment") from None
    if not hasattr(sdk, "DefaultHttpxClient"):
        raise ProviderConfigurationError("Selected SDK lacks the required explicit transport controls")
    try:
        transport = sdk.DefaultHttpxClient(follow_redirects=False, trust_env=False)
    except (TypeError, ValueError):
        raise ProviderConfigurationError("Selected SDK lacks the required explicit transport controls") from None
    options = dict(api_key=config.api_key, base_url=config.base_url, timeout=60.0,
                   max_retries=0, http_client=transport)
    try:
        if config.provider == "anthropic":
            return sdk.Anthropic(**options)
        # Do not let ambient account identifiers accompany an explicitly bound key.
        client = sdk.OpenAI(**options, organization="", project="")
    except Exception:
        transport.close()
        raise ProviderConfigurationError("Selected SDK could not be configured") from None
    return _OpenAIMessages(client, sdk)
