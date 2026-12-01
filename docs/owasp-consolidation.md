# OWASP pipeline consolidation and compatibility

`llm-owasp/owasp_llm_audit` is the maintained source-assessment implementation.
It is distinct from the separate Flask/prototype paths in this repository and
from OWASP black-box testing. Topic similarity does not establish equivalent
behaviour or test evidence.

## Source revisions and credit

- Provider-selection proposal: huisman's draft [PR #7](https://github.com/SAAF-Project/OWASP-top-10-LLM-assessment/pull/7),
  exact original `983ef97f8a5534d9ca8fe01dad8a4a20bc01af34`.
  The provider-selection intent is ported into the maintained CLI and a small
  package-local adapter. Its older shared root client and changes to standalone
  reviewer/Flask paths are not applied. The canonical snapshot, citation, strict
  response-validation and NEVER_NA implementation is retained. The source draft
  and original authorship remain available; the ancestry-preserving local merge
  retains the safe current tree instead of reviving those historical paths.
  See `llm-owasp/README.md` for the integrated CLI paths and the unchanged legacy APIs.
- Legacy repository: [`SAAF-Project/llm_owasp`](https://github.com/SAAF-Project/llm_owasp),
  default `c362effbfdf63e210b30d4dd6e2cd60804061a8c`.
- Original single-control contribution: [PR #1](https://github.com/SAAF-Project/llm_owasp/pull/1),
  `ef51227c0fa36c3d1eb7a1da6ebc68fec4dd3430`, author `lubbers-agent`.
  Its original commits and report remain in that repository; this change does
  not close the source PR or copy its historical report.
- Existing assessment standards contribution: [PR #14](https://github.com/SAAF-Project/OWASP-top-10-LLM-assessment/pull/14),
  original `c79f8479f1e67b6d3a47311c8d14ff05b907e02b`, retained in ancestry.
  The reviewed pipeline baseline is `cb836712400c5704611dc5d2553efa80ae62ebd3`.
- The legacy plan and root contributions credit Ellert van der Vecht; its plan
  metadata spells the author as `Evan de Rvecht`. Preserve both source records;
  do not silently resolve that identity difference from similarity alone.

The legacy `auditor.py`, `controls.py`, `collector.py`, `claude_code.py` and
report helper are already present under assessment's outer `llm-owasp/` tree.
They use incompatible imports/signatures relative to the nested maintained
package. They remain historical source; importing them directly is not a
supported integration. The new package-level adapter implements the documented
entry points using the same maintained assessment functions and original model
arguments. No runtime downloads or automatic provider/model fallback are added.

## Retained surfaces and deliberate boundaries

| Surface | Maintained behaviour | Synthetic evidence |
|---|---|---|
| `from owasp_llm_audit import run_audit` and `auditor.run_audit` | Returns Markdown; existing path uses the complete bounded snapshot; a non-path string retains legacy description detection and is labelled as supplied description, not verified source. | Path, description, incomplete-result and original-model request tests |
| `claude_code.slash_audit` / `subagent_audit` | Retain argument names, report-string result and explicit model argument/default; wrappers call the same adapter. | Report-file equality, both wrappers and model propagation |
| `--control LLM01` | One exact control; lowercase API IDs normalized. Prefixes such as LLM0/LLM1 and unknown IDs are rejected before provider construction. | Selected control and seven invalid-ID cases |
| CLI `-` / `--text` | Explicit stdin or description; bounded, nonempty UTF-8 text with numbered source identity. Normal path input still fails when missing. | Synthetic one-control CLI previews, exit 3 |
| `--model` / API `model` | Exactly the selected identifier is sent. No fallback if unavailable. | Fake provider records the requested identifier |
| Output report | New file only, including for previews; existing evidence is never overwritten. Markdown uses canonical NOT_ASSESSED outcomes. | Existing-output refusal before provider work |
| Custom legacy `docs_dir` | An explicit directory accepts exact LLM01.md or LLM01_Name.md definitions, retaining their text. Missing, ambiguous, empty, oversized or symlinked definitions are refused before provider work. | Fake provider verifies selected custom text; five negative cases |

Legacy report formatting and the model's return JSON are not the new report
contract. Callers must accept canonical Markdown and NOT_ASSESSED. CLI preview
and incomplete results exit 3; an API report string does not mean approval.
No model accuracy, provider availability, region, rights or maintainer acceptance
is inferred from offline compatibility checks.

Both old packages previously advertised `owasp-llm-audit` 0.1.0 despite different
APIs. This package is 0.2.0. Install one selected repository revision per isolated
environment; record its immutable commit and built wheel hash. Do not install the
legacy and maintained trees into the same environment or rely on the package
name alone to identify the implementation.

## Integration and rollback

Run `python -m pytest llm-owasp/tests -q`; compatibility tests are in
`test_legacy_compat.py`. The installed-wheel smoke also checks imports and stdin
outside the checkout. These use synthetic input and mocked providers only.
Original control definitions, historical plans, report files and source history
are retained. Repository-specific security notes use the inherited SAAF policy.

The legacy single-control PR is not closed: its original dry-run result and
control-prefix selection need separate review. Tested compatibility in this
package does not by itself merge that source contribution. Keep the legacy entry point and original PR accessible until every caller
has an accepted destination. Rights and accepted ownership remain release gates;
this work does not grant a licence or archive a repository.

Revert the integration merge with `git revert -m 1 <merge-commit>` after reviewing
later dependent changes. Revert the legacy redirect first if that points to a
removed contract. Full pre-change Git bundles were verified by restore and tree
comparison; their private locations are retained in the local execution audit.

Thank you for your contribution. In preparation for the SAAF symposium on
8 December 2026, we are completing the quality standards and checking related
implementations. This follow-up was prepared without prior individual
coordination; the source links above preserve authorship and make the maintained
implementation, remaining exceptions and rollback path explicit.
