# OWASP Top 10 LLM Assessment

Tools that prepare draft source reviews mapped to the OWASP Top 10 for LLM Applications (2025 edition). A report is not proof of compliance or deployed security. Part of the [SAAF Project](https://github.com/SAAF-Project).


## Current maintenance scope and offline checks

The tested component is `llm-owasp/owasp_llm_audit`. Other reviewers, Flask portals,
prototypes and the compliance-agent copy remain separate implementations; their
runtime or security is not established by this CI. A named maintainer has yet to accept the role.
See [LICENSE](LICENSE) for the scope of the MIT grant.

From the repository root, using Python 3.11/3.12 in an isolated environment:

```sh
python -m pip install --require-hashes -r requirements-ci.txt
python -m pip install --no-deps --no-build-isolation ./llm-owasp
python -m pip check
python -m pytest llm-owasp/tests -q
python scripts/smoke_pipeline.py
```

The smoke test uses an installed wheel outside the checkout, synthetic input and
`--dry-run`. A preview is marked **SYNTHETIC PREVIEW — NOT AN ASSESSMENT** and exits
3, including when its synthetic verdict happens to be PASS. No key is required.
CI installs packages over the network; the tests prohibit provider/network calls.
The existing dependency ranges remain for ordinary installation; the exact tested
pipeline/build dependency set is separately hash-locked in `requirements-ci.txt`.

The 0.2.0 package also retains report-string `run_audit`, `slash_audit` and
`subagent_audit` entry points, explicit text/stdin input and exact single-control
selection. They share this pipeline's source, response and citation checks. See
[the compatibility and provenance record](docs/owasp-consolidation.md) before
replacing a legacy installation. Explicit custom control directories retain their
selected text and reject missing, ambiguous or oversized definitions. Source review does not replace black-box testing.

Pipeline changes preserve the old launcher (`python llm-owasp/cli.py`) and repair
the installed `owasp-llm-audit` and `python -m owasp_llm_audit` entrypoints. Input is
read once for both model material and citation lookup. Duplicate basenames retain
distinct relative paths. Over-limit, unreadable, symlinked, invalid UTF-8 or wholly
empty selected input fails before constructing a provider client. The collector
skips `.git`, `.venv`, `venv`, `node_modules`, `__pycache__` and `reports`; filters
and supported extensions define the assessed scope, not whole-repository coverage.
Use a stable real path without symlink components.

A missing/invalid verdict, malformed or ambiguous JSON, incomplete completion or
provider failure yields `NOT_ASSESSED` and exit 3. Known FAIL (or WARN with
`--strict`) exits 2; valid proposed outcomes otherwise exit 0. Exit 0 is pipeline
execution, not a human approval or vulnerability evaluation. Consumers must handle
the new status. Reports are drafts. Existing output paths are refused to preserve prior evidence;
a previous file surviving input failure is historical and must not be accepted as fresh evidence. Model/source semantic
correctness, budget limits, region/retention and an authenticated review workflow
remain unassessed. See the security notes below and [criteria](AUDIT-CRITERIA.md).

PR #14's original standards contribution is retained and extended. Draft provider
PR #7 is not included: it changes multiple tool paths and needs its own design,
compatibility and provider validation. PR #4's bytecode-removal effect is already
present on main; that PR remains open for its maintainer to reconcile. This establishes the maintained pipeline and explicit compatibility surfaces;
source histories and original PRs remain available. No repository is archived.

## Repository structure

```
.
├── assessment-methodology.md  # PASS/WARN/FAIL criteria for all 10 controls
│
├── agent-reviewer/      # Standalone CLI + Flask web portal
│   ├── review_agent.py  # CLI: single file, multi-file, or folder review
│   ├── app.py           # Flask portal with drag-and-drop upload
│   └── owasp_llm_top10.json  # OWASP LLM category definitions
│
├── llm-owasp/           # Full audit pipeline package
│   ├── cli.py           # CLI entry point
│   ├── owasp_llm_audit/ # Core library (collector, auditor, controls, report)
│   ├── docs/            # Extended control docs (LLM01–LLM10)
│   ├── tests/           # Unit tests
│   ├── plan.md          # SAAF plan with architecture and roadmap
│   └── README.md        # Package-level docs
│
├── prototype/           # Earlier Flask/Jinja2 prototype (March 2026)
│   ├── app.py           # Flask app with Jinja2 template
│   ├── review_agent.py  # Prototype reviewer
│   ├── test_agent.py    # Intentionally insecure sample agent for testing
│   └── templates/       # HTML templates
│
├── outputs/             # Audit report outputs from prior runs
│   ├── owasp-agent-owasp-audit.md
│   ├── owasp-agent-owasp-audit-v2.md
│   ├── review-agent-owasp-audit.md
│   ├── hallucination-check-owasp-audit.md
│   └── track1-owasp-audit.md
│
└── plans/               # Hackathon planning documents
    ├── hackathon-2/
    └── hackathon-3/
```

## Quick start

### Agent Reviewer (CLI)

```bash
cd agent-reviewer
pip install anthropic flask
export ANTHROPIC_API_KEY=sk-ant-...

python review_agent.py my_agent.py              # single file
python review_agent.py --folder agents_folder   # all files in a folder
python review_agent.py --thinking my_agent.py   # show extended thinking
```

### Agent Reviewer (Web Portal)

```bash
cd agent-reviewer
python app.py    # opens http://localhost:5000
```

### LLM-OWASP Audit Pipeline

```bash
cd llm-owasp
pip install -r requirements.txt
export ANTHROPIC_API_KEY=sk-ant-...

python cli.py path/to/agent.py                  # scan a single file
python cli.py src/ --output reports/audit.md     # scan a directory
python cli.py agent.py --dry-run                 # preview without API calls
```

See [llm-owasp/README.md](llm-owasp/README.md) for full options and [llm-owasp/plan.md](llm-owasp/plan.md) for architecture details.

## Assessment methodology

See [assessment-methodology.md](assessment-methodology.md) for the full criteria used to determine PASS / WARN / FAIL / N/A verdicts per control, including:

- Verdict definitions and escalation rules
- Evidence standards (file path + line number required)
- Per-control criteria tables with 4–5 numbered checkpoints each
- Overall agent risk aggregation (Critical / High / Medium / Low)

## What it checks

All 10 OWASP LLM controls (2025 edition):

| ID | Control |
|---|---|
| LLM01 | Prompt Injection |
| LLM02 | Sensitive Information Disclosure |
| LLM03 | Supply Chain |
| LLM04 | Data and Model Poisoning |
| LLM05 | Improper Output Handling |
| LLM06 | Excessive Agency |
| LLM07 | System Prompt Leakage |
| LLM08 | Vector and Embedding Weaknesses |
| LLM09 | Misinformation |
| LLM10 | Unbounded Consumption |

## Model

All tools use the Anthropic Claude API (`claude-opus-4-6` for agent-reviewer, configurable for llm-owasp).

## Observability

- The web portal (`agent-reviewer/app.py`) appends every completed review to `audit_log.jsonl` (gitignored).
- The CLI tools print results to stdout/report files only; they keep no run log, token/cost tracking, or tracing.
- `llm-owasp` emits machine-readable findings but no structured runtime logs.

See section 7 of [AUDIT-CRITERIA.md](AUDIT-CRITERIA.md) for details and gaps.

## Prerequisites

- Python: `llm-owasp` requires Python 3.11 or later (`llm-owasp/pyproject.toml`). TODO(owner): state the supported version for `agent-reviewer/`.
- An Anthropic API key, read from the `ANTHROPIC_API_KEY` environment variable. Never put a key in code, prompts, config files or this repository; `.env` is git-ignored.

## Model and data residency

- Where data goes: the source and config files you submit for review are sent to the Anthropic API, a hosted service, along with the system prompt. The model is named in the Model section above.
- TODO(owner): state the region where the provider processes and retains the data, and whether a local or EU-hosted option is supported. Open PR #7 makes the provider configurable.

## Limitations and human review

The output is a draft for a human auditor. Review it before relying on it; it is not an audit opinion or a certification. Known limits, detailed in [AUDIT-CRITERIA.md](AUDIT-CRITERIA.md) sections 3 and 5:

- Static analysis only. Runtime behaviour, cross-file imports and infrastructure (for example vector-store access controls) are not assessed.
- Verdicts and cited line numbers are model output. They are not fully deterministic between runs.
- The human-review gate is a wording convention in the output, not an enforced workflow step.

## Guardrails

The tools follow the SAAF command allowlist (`regulatory/guardrails/allowed-commands.md` in the main SAAF-Project repo): no `rm`, `sudo`, `curl`, `wget`, `ssh`, `scp`, `chmod`, `chown` or `cron`, and no `pip install` at runtime. One exception to note: the Flask portals (`app.py`, `agent-reviewer/app.py`) run `git clone --depth 1 <url>` through `subprocess` on a URL supplied by the user. TODO(owner): confirm that this is acceptable under the allowlist, or restrict the allowed URL schemes and hosts.

## License and contact

- License: SAAF uses the [MIT licence](LICENSE) for its original work. See [coverage and exceptions](NOTICE.md) for the contributions covered here. Other authors retain their rights. Imported tools and OWASP material retain their own terms.
- Maintainer: TODO(owner): name the maintainer(s). `AUDIT-CRITERIA.md` currently says "SAAF Project".
- Plans: [`plans/hackathon-2/ellert-van-der-vecht-llm-owasp.md`](plans/hackathon-2/ellert-van-der-vecht-llm-owasp.md) and [`llm-owasp/plan.md`](llm-owasp/plan.md).

## Related repos

- [SAAF-Project/threewaysecurity](https://github.com/SAAF-Project/threewaysecurity) — parent repo with audit document reviewer and compliance agent
- [SAAF-Project/SAAF-Project](https://github.com/SAAF-Project/SAAF-Project) — main SAAF monorepo

## Security notes

The [SAAF organization security policy](https://github.com/SAAF-Project/.github/blob/main/SECURITY.md)
applies, including its reporting routes and response commitments. These technical
notes supplement that policy; repository ownership and rights outside the MIT grant remain open.

This repository contains several separate review tools. The new offline CI covers
`llm-owasp/owasp_llm_audit`, not every Flask portal, copied prototype, provider
extension or compliance-agent path. The pipeline reads source as data; it never
imports or runs the reviewed target. A real assessment sends selected source to
Anthropic. Do not submit confidential material without approving data scope,
provider terms, region, retention and budget; those policies are not enforced here.

The collector rejects selected symlinks, invalid UTF-8, empty material, read errors
and oversized input. It limits individual files to 50 KiB and the numbered material
to 500 KiB; excess input is not silently clipped. Known generated/dependency
folders are excluded and filename filters limit scope. These checks assume a
stable local copy, not an adversarial concurrent filesystem. Source selection is
not secret detection. Reports and input paths may be sensitive: store them outside
shared Git with appropriate access, retention and deletion controls.

Model/provider failures and unknown completion are `NOT_ASSESSED`. SDK retries are
disabled in the pipeline CLI; the existing rate-limit loop permits at most three
attempts with waits capped at 30 seconds. Concurrent requests may already be in
flight after an error. There is no total spend budget or durable request ledger;
this is not an idempotent paid-run platform. Citation checks are limited location
and quote heuristics, not independent validation of a vulnerability or mitigation.

The separate Flask portals accept uploads and repository URLs and have their own
remaining access/clone/output risks. Do not expose them as a production service
based on this pipeline's CI. The provider abstraction in draft PR #7, and any
consolidation with other repositories, require separate design/review. No endpoint
is switched, no source history is removed and no live security testing is performed.
