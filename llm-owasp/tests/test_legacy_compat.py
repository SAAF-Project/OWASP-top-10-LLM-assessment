"""Synthetic tests of retained legacy surfaces against the shared assessment engine."""
import io
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from owasp_llm_audit import run_audit, claude_code, cli, compat, collector


def provider(monkeypatch, payload=None):
    client = Mock()
    client.messages.create.return_value = SimpleNamespace(stop_reason="end_turn", content=[
        SimpleNamespace(text=json.dumps(payload or {"verdict": "PASS", "findings": [], "remediation": []}))])
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-not-a-key")
    monkeypatch.setattr(compat.anthropic, "Anthropic", lambda **kw: client)
    return client


def test_report_string_uses_selected_control_and_explicit_model(monkeypatch):
    client = provider(monkeypatch)
    result = run_audit("Synthetic agent description", control_id="llm01", model="synthetic-selected-model")
    assert isinstance(result, str)
    assert "| LLM01 |" in result and "| LLM02 |" not in result
    assert "Supplied description" in result
    assert client.messages.create.call_count == 1
    request = client.messages.create.call_args.kwargs
    assert request["model"] == "synthetic-selected-model"
    assert "provided-description.txt" in request["messages"][0]["content"]


def test_wrappers_keep_model_choice_and_report_output(monkeypatch, tmp_path):
    client = provider(monkeypatch)
    output = tmp_path / "report.md"
    result = claude_code.slash_audit("Synthetic description", str(output), "synthetic-model")
    assert output.read_text() == result
    assert client.messages.create.call_count == 10
    assert all(c.kwargs["model"] == "synthetic-model" for c in client.messages.create.call_args_list)
    assert isinstance(claude_code.subagent_audit("Synthetic description", "synthetic-model"), str)


def test_legacy_nonexistent_target_is_labelled_as_description(tmp_path):
    report = run_audit(str(tmp_path / "does-not-exist.py"), dry_run=True)
    assert "Supplied description (not verified repository source)" in report
    assert report.startswith("# SYNTHETIC PREVIEW")
    assert "10 NOT ASSESSED" in report


def test_existing_path_and_unknown_outcome_stay_distinct(monkeypatch, tmp_path):
    target = tmp_path / "synthetic.py"
    target.write_text("value = 1")
    provider(monkeypatch, {"verdict": "UNKNOWN", "findings": [], "remediation": []})
    result = run_audit(str(target), control_id="LLM01")
    assert str(target) in result
    assert "NOT_ASSESSED" in result
    assert "0 PASS" in result


@pytest.mark.parametrize("control", ["LLM", "LLM0", "LLM1", "LLM11", "", [], True])
def test_invalid_or_prefix_control_never_reaches_provider(monkeypatch, control):
    constructor = Mock(side_effect=AssertionError("provider must not be constructed"))
    monkeypatch.setattr(compat.anthropic, "Anthropic", constructor)
    with pytest.raises(ValueError):
        run_audit("Synthetic description", control_id=control)
    constructor.assert_not_called()


@pytest.mark.parametrize("text", ["", " ", "x" * (collector.FILE_LIMIT + 1)])
def test_empty_or_oversized_description_is_not_assessed(text):
    with pytest.raises(ValueError):
        run_audit(text, dry_run=True)


def test_custom_legacy_controls_are_refused_not_silently_replaced(tmp_path):
    with pytest.raises(ValueError, match="reviewed mapping"):
        run_audit("Synthetic description", docs_dir=tmp_path, dry_run=True)


def test_existing_output_preserved_before_any_provider_call(monkeypatch, tmp_path):
    output = tmp_path / "prior.md"
    output.write_text("original evidence")
    constructor = Mock(side_effect=AssertionError("provider must not be constructed"))
    monkeypatch.setattr(compat.anthropic, "Anthropic", constructor)
    with pytest.raises(FileExistsError):
        run_audit("Synthetic", output_path=str(output))
    assert output.read_text() == "original evidence"
    assert cli.main(["Synthetic", "--text", "--dry-run", "--output", str(output)]) == 3
    assert output.read_text() == "original evidence"
    constructor.assert_not_called()


@pytest.mark.parametrize("mode", ["stdin", "text"])
def test_cli_description_and_stdin_preview_are_explicit_and_nonzero(monkeypatch, tmp_path, mode):
    output = tmp_path / "preview.md"
    if mode == "stdin":
        monkeypatch.setattr(sys, "stdin", io.StringIO("Synthetic source description"))
        arguments = ["-"]
    else:
        arguments = ["Synthetic source description", "--text"]
    assert cli.main(arguments + ["--dry-run", "--control", "LLM01", "--output", str(output)]) == 3
    text = output.read_text()
    assert text.startswith("# SYNTHETIC PREVIEW")
    assert "Supplied description" in text
    assert "| LLM01 |" in text and "| LLM02 |" not in text
