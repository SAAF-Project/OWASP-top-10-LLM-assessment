"""Maintained OWASP source-assessment pipeline and legacy report-string adapter."""
from .auditor import run_audit

__all__ = ["run_audit"]
