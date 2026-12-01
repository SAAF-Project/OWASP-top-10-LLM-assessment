# OWASP LLM Top 10 Audit Pipeline

Assesses any AI agent codebase, plan, or configuration against all 10 OWASP LLM controls (LLM01–LLM10, 2025 edition) via the Claude API.

## Verified scope and outcome contract

The repository-root hash lock and offline CI cover Python 3.11/3.12, synthetic
collector/model-response tests and the installed wheel's CLI/control files. No
provider was called. `--dry-run` is an explicitly marked preview and returns 3;
never use a synthetic PASS as real assessment evidence.

New status `NOT_ASSESSED` means missing/invalid model evidence or provider failure.
CLI exit 3 also covers incomplete/over-limit input and previews; exit 2 denotes a
known FAIL (or WARN with `--strict`), while 0 only means valid pipeline execution.
The 50 KiB/file and 500 KiB numbered-input bounds now reject excess scope rather
than clip or omit evidence. Duplicate basenames use relative source paths. The
CLI uses one snapshot for its prompt and citations, assuming a stable local tree.

The machine-readable finding blocks retain this repository's local schema and
`F-LLMxx` identifiers. They are tested against that existing schema, not claimed to
satisfy every current SAAF catalog contract. Citation locations/quotes are limited
heuristics; a matching line does not establish the model's substantive conclusion.

## Quick start

```bash
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...

# Scan a single file
python cli.py path/to/agent.py

# Scan a directory, filtered by filename glob
python cli.py ../plans/hackathon-2 --filter "*.md"

# Multiple targets, custom output, strict mode (WARN also fails)
python cli.py src/ config/ --output reports/audit.md --strict

# Scan one specific control only
python cli.py agent.py --control LLM01

# Dry run — no API calls, synthetic report to preview output format
python cli.py agent.py --dry-run
```

## Options

| Flag | Description |
|---|---|
| `--filter GLOB` | Filename glob applied when walking directories |
| `--output FILE` | Output path (default: `<target>_owasp_audit.md`) |
| `--control ID` | Assess a single control only (e.g. `LLM01`) |
| `--strict` | Exit non-zero on WARN as well as FAIL (CI/CD) |
| `--dry-run` | Skip API calls; generate synthetic report |
| `--provider anthropic\|openai` | Canonical CLI only; defaults to Anthropic |
| `--model ID` | Exact requested identifier; Anthropic retains its default, OpenAI requires a value |
| `--base-url URL` | Explicit HTTPS API endpoint; defaults to the selected provider's official endpoint |
| `--api-key-env NAME` | Credential variable name; mandatory for a custom endpoint, without native-key fallback |

If a legacy provider SDK base URL is set, pass the intended destination with `--base-url`.
Use an explicitly bound key and leave ambient SDK custom headers and Anthropic bearer credentials unset.

## Provider-selection candidate

The maintained `owasp-llm-audit` console entry point, `python -m owasp_llm_audit`
and the compatibility launcher `python cli.py` share this provider selection.
It ports huisman's draft PR #7 to the canonical package; it does not activate
the historical reviewer/Flask tools. The legacy `run_audit` and Claude Code
report-string adapters retain their existing Anthropic behavior and model defaults.

Anthropic still defaults to `claude-opus-4-6` and `ANTHROPIC_API_KEY`. OpenAI needs
an explicit model and uses `OPENAI_API_KEY` only at its official endpoint. A
custom endpoint requires an explicitly selected credential variable. Ambient
provider/base-URL variables and generic `SAAF_LLM_API_KEY` are not routing inputs;
SDK custom-header variables must be unset. HTTPS, standard port, no URL credentials,
query or fragment are required. The constructed CLI clients disable redirects,
proxy-environment inheritance and SDK automatic retries. No fallback model or
provider is chosen. Existing bounded Anthropic rate-limit handling is retained.

The OpenAI adapter accepts only one completed visible assistant message without
tool/function calls or a refusal. Its text goes through the same strict JSON,
citation and NEVER_NA checks. An incomplete, ambiguous or failed response remains
`NOT_ASSESSED`. Collection and source snapshots are unchanged.

This candidate was exercised with deterministic fake SDKs only. The optional
OpenAI SDK was not installed or verified; selecting it without that SDK fails
closed with CLI exit 3. Dependency declarations are unchanged. A reviewed SDK
environment and endpoint compatibility remain release requirements; these tests
do not establish provider availability, model accuracy or permission to send data.

## Output

Produces a Markdown report with:
- Scorecard table (PASS / WARN / FAIL / N-A per control)
- Per-control findings and remediation advice
- SAAF finding schema JSON (machine-readable, maps to `outputs/schemas/finding-schema.json`)

## Running tests

```bash
python -m pytest tests/ -v
```

## Architecture

```
owasp_llm_audit/
  collector.py   — collects & normalises audit material from files/dirs
  controls.py    — loads LLM01–LLM10 control definitions from docs/
  auditor.py     — calls Claude API (parallel, with retry/backoff)
  report.py      — renders Markdown scorecard + SAAF finding schema JSON
  docs/          — OWASP LLM control definition files (LLM01.md … LLM10.md)
cli.py           — CLI entry point
requirements.txt — Python dependencies
tests/           — unit tests
```
