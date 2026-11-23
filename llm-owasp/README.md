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
