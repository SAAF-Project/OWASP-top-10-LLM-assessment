"""Compatibility adapters for the original llm_owasp report-string API.

Only orchestration is adapted. Collection, controls, model response validation,
citations and report formatting use the maintained implementation.
"""
import os
from pathlib import Path

import anthropic

from .auditor import Assessment, assess_all
from .collector import collect_snapshot, collect_text_snapshot
from .controls import CONTROL_IDS, load_controls
from .report import format_report


def run_audit(target, docs_dir=None, model="claude-sonnet-4-6", output_path=None,
              dry_run=False, control_id=None):
    """Return canonical Markdown for an existing path or a supplied description.

    Legacy auto-detection is preserved: nonexistent paths are descriptions. New
    callers should use the explicit path/text CLI. Reports label description
    inputs accordingly, and NOT_ASSESSED is never replaced by a passing result.
    Custom legacy control directories are refused, not silently substituted.
    """
    if docs_dir is not None:
        raise ValueError("Custom legacy control directories need a reviewed mapping; use packaged definitions.")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("Select an explicit non-empty model identifier")
    if not isinstance(target, str) or not target.strip():
        raise ValueError("A non-empty target or description is required")
    selected = control_id.upper() if isinstance(control_id, str) else control_id
    if selected is not None and selected not in CONTROL_IDS:
        raise ValueError("Unknown control ID; use LLM01 through LLM10")
    output = Path(output_path) if output_path is not None else None
    if output is not None and (output.exists() or output.is_symlink()):
        raise FileExistsError("Choose a new report path to preserve prior evidence")
    try:
        is_path = Path(target).exists() or Path(target).is_symlink()
    except OSError:
        is_path = False
    if is_path:
        material, sources = collect_snapshot(target)
        label = target
    else:
        material, sources = collect_text_snapshot(target)
        label = "Supplied description (not verified repository source)"
    controls = [c for c in load_controls() if selected is None or c.id == selected]
    if dry_run:
        results = [Assessment(c.id, c.name, "NOT_ASSESSED", ["Synthetic preview only"], []) for c in controls]
    else:
        key = os.environ.get("ANTHROPIC_API_KEY")
        if not key:
            raise EnvironmentError("ANTHROPIC_API_KEY is not set")
        client = anthropic.Anthropic(api_key=key, max_retries=0, timeout=60.0)
        results = assess_all(material, controls, client, max_workers=2, sources=sources, model=model)
    report = format_report(label, results)
    if dry_run:
        report = "# SYNTHETIC PREVIEW — NOT AN ASSESSMENT\n\n" + report
    if output is not None:
        with output.open("x", encoding="utf-8") as stream:
            stream.write(report)
    return report
