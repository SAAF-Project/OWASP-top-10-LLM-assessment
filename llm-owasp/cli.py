"""Compatibility launcher; the installed CLI lives in owasp_llm_audit.cli."""
from owasp_llm_audit.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
