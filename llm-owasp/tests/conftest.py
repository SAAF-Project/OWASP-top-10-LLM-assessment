"""Provider/network access is forbidden in ordinary synthetic tests."""
import socket
import pytest


@pytest.fixture(autouse=True)
def offline_only(monkeypatch):
    def reject(*args, **kwargs):
        raise AssertionError("No network or provider calls in offline tests")
    monkeypatch.setattr(socket.socket, "connect", reject)
    monkeypatch.setattr(socket, "create_connection", reject)
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "SAAF_LLM_API_KEY"):
        monkeypatch.delenv(name, raising=False)
