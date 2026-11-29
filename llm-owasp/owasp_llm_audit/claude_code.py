"""Preserved slash/subagent interfaces from llm_owasp; use the shared pipeline."""
from .auditor import run_audit


def slash_audit(target=".", output=None, model="claude-sonnet-4-20250514"):
    return run_audit(target, model=model, output_path=output)


def subagent_audit(target, model="claude-sonnet-4-20250514"):
    return run_audit(target, model=model)
