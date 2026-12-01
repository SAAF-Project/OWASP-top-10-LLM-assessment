"""Synthetic incomplete-evidence, response, packaging and exit-code regressions."""
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent))
from owasp_llm_audit import auditor, cli, collector
from owasp_llm_audit.controls import Control
from owasp_llm_audit.report import format_report

CONTROL = Control("LLM01", "Prompt Injection", "Synthetic definition")
VALID = {"verdict": "PASS", "findings": [], "remediation": []}


def fake_client(payload=VALID, stop="end_turn"):
    client = Mock()
    client.messages.create.return_value = SimpleNamespace(
        content=[SimpleNamespace(text=json.dumps(payload))], stop_reason=stop,
    )
    return client


@pytest.mark.parametrize("payload", [None, [], {}, VALID | {"verdict": "UNKNOWN"},
    VALID | {"control_id": "LLM02"}, VALID | {"findings": "text"},
    VALID | {"findings": [None]}, VALID | {"remediation": [42]},
    VALID | {"findings": [{"location": 42}]}])
def test_malformed_response_is_not_assessed(payload):
    result = auditor.assess("synthetic material", CONTROL, fake_client(payload))
    assert result.verdict == "NOT_ASSESSED"
    assert result.control_id == CONTROL.id
    assert result.assessment_error


@pytest.mark.parametrize("stop", [None, "max_tokens", "tool_use", "refusal"])
def test_incomplete_response_is_not_assessed(stop):
    assert auditor.assess("material", CONTROL, fake_client(stop=stop)).verdict == "NOT_ASSESSED"


@pytest.mark.parametrize("raw", ['{"verdict":"FAIL","verdict":"PASS","findings":[],"remediation":[]}',
    '{"verdict":"PASS","findings":[],"remediation":[],"extra":NaN}',
    '{"verdict":"PASS","findings":[],"remediation":[],"extra":1e999}',
    '```json\n{"verdict":"PASS","findings":[],"remediation":[]}\n``` extra'])
def test_ambiguous_json_is_not_assessed(raw):
    client = fake_client()
    client.messages.create.return_value.content[0].text = raw
    assert auditor.assess("material", CONTROL, client).verdict == "NOT_ASSESSED"


def test_provider_error_is_redacted_and_not_retried():
    client = fake_client()
    client.messages.create.side_effect = auditor.anthropic.AnthropicError("private synthetic context")
    result = auditor.assess("material", CONTROL, client)
    assert result.verdict == "NOT_ASSESSED"
    assert "private" not in str(result)
    assert client.messages.create.call_count == 1


def test_empty_material_does_not_call_provider():
    client = fake_client()
    assert auditor.assess(" \n", CONTROL, client).verdict == "NOT_ASSESSED"
    client.messages.create.assert_not_called()


@pytest.mark.parametrize("payload", [b"\xff", b" ", b"x" * (collector.FILE_LIMIT + 1)])
def test_incomplete_source_never_reaches_provider(tmp_path, monkeypatch, payload):
    target = tmp_path / "agent.py"
    target.write_bytes(payload)
    output = tmp_path / "report.md"
    output.write_text("historical report")
    constructor = Mock(side_effect=AssertionError("provider must not start"))
    monkeypatch.setattr(cli.anthropic, "Anthropic", constructor)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-key")
    assert cli.main([str(target), "--output", str(output)]) == 3
    assert output.read_text() == "historical report"
    constructor.assert_not_called()


@pytest.mark.parametrize("kind", ["file", "directory", "parent"])
def test_symlink_input_rejected(tmp_path, kind):
    actual = tmp_path / "actual"
    actual.mkdir()
    (actual / "agent.py").write_text("pass")
    link = tmp_path / "link"
    link.symlink_to(actual if kind != "file" else actual / "agent.py", target_is_directory=kind != "file")
    target = link / "agent.py" if kind == "parent" else link
    with pytest.raises(ValueError, match="Symlink"):
        collector.collect(str(target))


def test_same_basename_preserves_both_sources_and_disambiguates_citations(tmp_path):
    for name, code in [("a", "alpha = 1"), ("b", "beta = 2")]:
        directory = tmp_path / name
        directory.mkdir()
        (directory / "agent.py").write_text(code)
    material, sources = collector.collect_snapshot(str(tmp_path))
    assert sources == {"a/agent.py": "alpha = 1", "b/agent.py": "beta = 2"}
    assert "### a/agent.py" in material and "### b/agent.py" in material
    findings, checked = auditor.verify_findings(["a/agent.py:1 alpha", "agent.py:1 ambiguous"], sources)
    assert checked == 1
    assert "unverified" not in findings[0]
    assert "unverified" in findings[1]


def test_snapshot_reads_each_source_once(tmp_path, monkeypatch):
    target = tmp_path / "agent.py"
    target.write_text("version = 1")
    original = collector._read
    calls = []
    def read(path):
        calls.append(path)
        return original(path)
    monkeypatch.setattr(collector, "_read", read)
    material, sources = collector.collect_snapshot(str(target))
    assert len(calls) == 1
    assert sources["agent.py"] in material


@pytest.mark.parametrize("citation", ["missing/agent.py:1", "../agent.py:1", r"missing\agent.py:1"])
def test_explicit_wrong_path_cannot_borrow_same_basename(citation):
    sources = {"real/agent.py": "value = 1"}
    findings, checked = auditor.verify_findings([citation + " observation"], sources)
    assert "citation unverified" in findings[0]
    valid, checked = auditor.verify_findings(["agent.py:1 observation"], sources)
    assert checked == 1 and "unverified" not in valid[0]


def test_mixed_missing_or_unsupported_target_fails(tmp_path):
    target = tmp_path / "agent.py"
    target.write_text("pass")
    empty = tmp_path / "empty"
    empty.mkdir()
    with pytest.raises(ValueError):
        collector.collect([str(target), str(empty)])


def test_dry_run_is_explicitly_synthetic_and_nonzero(tmp_path, monkeypatch):
    target = tmp_path / "agent.py"
    target.write_text("pass")
    output = tmp_path / "preview.md"
    monkeypatch.setattr(cli.anthropic, "Anthropic", Mock(side_effect=AssertionError("no provider")))
    assert cli.main([str(target), "--dry-run", "--control", "LLM01", "--output", str(output)]) == 3
    assert output.read_text().startswith("# SYNTHETIC PREVIEW — NOT AN ASSESSMENT")


def test_cli_incomplete_reply_writes_unknown_and_returns_three(tmp_path, monkeypatch):
    target = tmp_path / "agent.py"
    target.write_text("pass")
    output = tmp_path / "unknown.md"
    constructor = Mock(return_value=fake_client(stop=None))
    transport = Mock()
    monkeypatch.setattr(cli.anthropic, "DefaultHttpxClient", Mock(return_value=transport))
    monkeypatch.setattr(cli.anthropic, "Anthropic", constructor)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "synthetic-key")
    assert cli.main([str(target), "--control", "LLM01", "--output", str(output)]) == 3
    assert "NOT_ASSESSED" in output.read_text()
    assert "Informational" not in output.read_text()
    assert constructor.call_args.kwargs == {
        "api_key": "synthetic-key", "max_retries": 0, "timeout": 60.0,
        "base_url": "https://api.anthropic.com", "http_client": transport,
    }


def test_report_unknown_and_local_finding_schema():
    import jsonschema
    schema = json.loads((Path(__file__).parents[2] / "outputs/schemas/finding-schema.json").read_text())
    unknown = auditor.Assessment("LLM02", "x", "NOT_ASSESSED", [], [], "Incomplete response")
    fail = auditor.Assessment("LLM01", "x", "FAIL", ["synthetic"], ["review"])
    report = format_report("synthetic", [unknown, fail])
    assert "1 NOT ASSESSED" in report and "Risk rating:** Not assessed" in report
    payload = json.loads(report.split("```json\n", 1)[1].split("```", 1)[0])
    assert len(payload) == 1
    jsonschema.Draft202012Validator(schema).validate(payload[0])


@pytest.mark.parametrize("controls", [[], [CONTROL, CONTROL]])
def test_empty_or_duplicate_controls_are_refused(controls):
    with pytest.raises(ValueError):
        auditor.assess_all("material", controls, fake_client())
