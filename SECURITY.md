# Security and reporting

Follow the [SAAF organization security reporting guidance](https://github.com/SAAF-Project/SAAF-Project/security/policy).
Do not publish real credentials, confidential reviewed code or customer findings
in issues. An accepted repository maintainer, response SLA and root licence have
not yet been established; dependency licences do not license this repository.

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
