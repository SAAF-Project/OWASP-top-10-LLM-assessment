"""Exercise the installed package from outside the checkout using synthetic data."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile

with tempfile.TemporaryDirectory() as directory:
    root = Path(directory).resolve()
    target = root / "synthetic.py"
    target.write_text("# synthetic fixture only\nvalue = 1\n")
    output = root / "preview.md"
    env = dict(os.environ)
    for name in ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "SAAF_LLM_API_KEY"):
        env.pop(name, None)
    command = [sys.executable, "-I", "-m", "owasp_llm_audit", str(target),
               "--dry-run", "--output", str(output)]
    result = subprocess.run(command, cwd=root, env=env, capture_output=True, text=True, timeout=20)
    assert result.returncode == 3 and output.exists(), (result.returncode, result.stderr)
    report = output.read_text()
    assert report.startswith("# SYNTHETIC PREVIEW — NOT AN ASSESSMENT")
    assert "LLM01" in report and "LLM10" in report
    console = Path(sys.executable).with_name("owasp-llm-audit" + (".exe" if os.name == "nt" else ""))
    result = subprocess.run([str(console), "--help"], cwd=root, env=env, capture_output=True, timeout=20)
    assert result.returncode == 0, result.stderr
    compatibility = subprocess.run([sys.executable, "-I", "-c",
        "from owasp_llm_audit import run_audit; from owasp_llm_audit.claude_code import slash_audit, subagent_audit; "
        "report=run_audit('Synthetic description', dry_run=True, control_id='LLM01'); "
        "assert isinstance(report,str) and 'NOT_ASSESSED' in report"],
        cwd=root, env=env, capture_output=True, text=True, timeout=20)
    assert compatibility.returncode == 0, compatibility.stderr
    stdin_output = root / "stdin-preview.md"
    stdin_result = subprocess.run([sys.executable, "-I", "-m", "owasp_llm_audit", "-",
        "--dry-run", "--output", str(stdin_output)], input="Synthetic supplied description",
        cwd=root, env=env, capture_output=True, text=True, timeout=20)
    assert stdin_result.returncode == 3 and "Supplied description" in stdin_output.read_text()
print("Installed module/console CLI and bundled control definitions work; synthetic preview exits 3.")
