"""OWASP LLM Top 10 audit pipeline.

Usage:
    python cli.py <target> [<target> ...] [--filter GLOB] [--output FILE]
                  [--control ID] [--strict] [--dry-run]

Examples:
    python cli.py review_agent.py
    python cli.py plans/hackathon-2 --filter "frank-van-dissel-uc*.md"
    python cli.py src/ tests/ --output reports/audit.md --strict
    python cli.py agent.py --control LLM01
    python cli.py agent.py --dry-run
"""
from __future__ import annotations
import argparse
import itertools
import sys
import threading
from pathlib import Path

import anthropic
from owasp_llm_audit.collector import collect_snapshot, collect_text_snapshot, FILE_LIMIT
from owasp_llm_audit.controls import load_controls, CONTROL_IDS
from owasp_llm_audit.auditor import Assessment, assess, assess_all, MODEL
from owasp_llm_audit.report import format_report
from owasp_llm_audit.providers import ProviderConfigurationError, resolve_config, create_client

_print_lock = threading.Lock()

# Fix 3: dry-run cycles through varied verdicts so the report format is meaningful
_DRY_RUN_VERDICTS = itertools.cycle(["PASS", "WARN", "FAIL", "N-A", "PASS", "WARN", "PASS", "PASS", "WARN", "PASS"])


def _on_result(a: Assessment) -> None:
    with _print_lock:
        print(f"      {a.control_id} [{a.verdict}]")


def _dry_run_assessment(control_id: str, control_name: str) -> Assessment:
    verdict = next(_DRY_RUN_VERDICTS)
    findings = ["[dry-run] synthetic finding for demonstration"] if verdict in ("FAIL", "WARN") else []
    remediation = ["[dry-run] synthetic remediation advice"] if verdict in ("FAIL", "WARN") else []
    return Assessment(
        control_id=control_id,
        control_name=control_name,
        verdict=verdict,
        findings=findings,
        remediation=remediation,
    )


def _default_output(targets: list[str], filter_glob: str | None) -> Path:
    """Fix 4: derive a meaningful default output path from the target."""
    base = Path(targets[0])
    stem = base.stem if base.is_file() else base.name
    if filter_glob:
        stem = filter_glob.replace("*", "").replace("?", "").strip("-_. ") or stem
    return Path(f"{stem}_owasp_audit.md")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(
        description="OWASP LLM Top 10 audit pipeline for AI agents",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("target", nargs="+", help="Path(s) to audit — files or directories")
    parser.add_argument("--filter", metavar="GLOB", default=None,
                        help="Filename glob filter when walking directories")
    parser.add_argument("--output", default=None,
                        help="Output report path (default: <target>_owasp_audit.md)")
    # Fix 7: --control for single-control re-runs
    parser.add_argument("--control", metavar="ID", default=None,
                        choices=CONTROL_IDS,
                        help="Assess a single control only (e.g. LLM01)")
    parser.add_argument("--strict", action="store_true",
                        help="Exit non-zero on WARN as well as FAIL (useful for CI)")
    parser.add_argument("--dry-run", action="store_true",
                        help="Skip API calls and generate a synthetic report")
    parser.add_argument("--text", action="store_true", help="Treat the single target argument as a description")
    parser.add_argument("--model", default=None, help="Explicit model; required for OpenAI, no fallback")
    parser.add_argument("--provider", choices=("anthropic", "openai"), default="anthropic")
    parser.add_argument("--base-url", help="Explicit HTTPS API endpoint; defaults to the selected provider")
    parser.add_argument("--api-key-env", help="Credential variable name; required for a custom endpoint")
    args = parser.parse_args(argv)
    if (args.text or "-" in args.target) and (len(args.target) != 1 or args.filter):
        parser.error("Description/stdin input requires one target and no filename filter")
    if args.model is not None and not args.model.strip():
        parser.error("Model identifier must not be empty")

    config = None
    if not args.dry_run:
        try:
            config = resolve_config(args.provider, args.model, args.base_url, args.api_key_env,
                                    default_model=MODEL)
        except ProviderConfigurationError as error:
            print(f"Provider not configured: {error}", file=sys.stderr)
            return 3

    out_path = Path(args.output) if args.output else (
        Path("description_owasp_audit.md") if args.text or args.target == ["-"]
        else _default_output(args.target, args.filter)
    )
    if out_path.exists() or out_path.is_symlink():
        print("Output already exists; choose a new path to preserve evidence.", file=sys.stderr)
        return 3

    label = ", ".join(args.target) + (f" [filter={args.filter}]" if args.filter else "")

    print(f"[1/4] Collecting audit material from: {label}")
    try:
        if args.text or args.target == ["-"]:
            text = args.target[0] if args.text else sys.stdin.read(FILE_LIMIT + 1)
            material, sources = collect_text_snapshot(text)
            label = "Supplied description (not verified repository source)"
        else:
            material, sources = collect_snapshot(args.target, filter_glob=args.filter)
    except (OSError, UnicodeError, ValueError):
        print("Input not assessed: invalid, incomplete or over the declared size limits.", file=sys.stderr)
        return 3
    print(f"      {len(material):,} bytes collected")

    print("[2/4] Loading OWASP LLM control definitions")
    try:
        all_controls = load_controls()
    except (OSError, ValueError, IndexError):
        print("Control definitions unavailable or invalid; not assessed.", file=sys.stderr)
        return 3
    controls = [c for c in all_controls if c.id == args.control] if args.control else all_controls
    print(f"      {len(controls)} control(s) loaded" + (f" [{args.control}]" if args.control else ""))

    print("[3/4] Assessing controls" + (" [dry-run]" if args.dry_run else ""))
    if args.dry_run:
        assessments = [_dry_run_assessment(c.id, c.name) for c in controls]
    else:
        try:
            client = create_client(config)
        except ProviderConfigurationError as error:
            print(f"Provider not configured: {error}", file=sys.stderr)
            return 3
        try:
            if args.control:
                a = assess(material, controls[0], client, sources=sources, model=config.model)
                _on_result(a)
                assessments = [a]
            else:
                assessments = assess_all(material, controls, client, on_result=_on_result, max_workers=2,
                                        sources=sources, model=config.model)
        finally:
            client.close()

    print("[4/4] Generating report")
    # Fix 4: sensible default output path
    report_text = format_report(label, assessments)
    if args.dry_run:
        report_text = "# SYNTHETIC PREVIEW — NOT AN ASSESSMENT\n\n" + report_text
    try:
        with out_path.open("x", encoding="utf-8") as output:
            output.write(report_text)
    except OSError:
        print("Output could not be created; no completed report published.", file=sys.stderr)
        return 3
    print(f"      Saved: {out_path.resolve()}")

    counts = {v: sum(1 for a in assessments if a.verdict == v)
              for v in ("FAIL", "WARN", "PASS", "N-A", "NOT_ASSESSED")}
    print(f"\nResult: {counts['FAIL']} FAIL  {counts['WARN']} WARN  "
          f"{counts['PASS']} PASS  {counts['N-A']} N/A  {counts['NOT_ASSESSED']} NOT ASSESSED")

    if args.dry_run or counts["NOT_ASSESSED"]:
        return 3
    if counts["FAIL"] > 0 or (args.strict and counts["WARN"] > 0):
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
