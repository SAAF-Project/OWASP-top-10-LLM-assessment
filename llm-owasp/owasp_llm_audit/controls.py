"""Load OWASP LLM Top 10 (2025) control definitions from docs/."""
from __future__ import annotations
import os
from pathlib import Path
from dataclasses import dataclass
from .collector import _check_path, _read

DOCS_DIR = Path(__file__).parent / "docs"

CONTROL_IDS = [
    "LLM01", "LLM02", "LLM03", "LLM04", "LLM05",
    "LLM06", "LLM07", "LLM08", "LLM09", "LLM10",
]


@dataclass
class Control:
    id: str
    name: str
    description: str


def load_controls(docs_dir=None, control_ids=None) -> list[Control]:
    """Read exact selected definitions from a packaged or explicit reviewed tree.

    Custom trees accept canonical LLM01.md or legacy LLM01_Name.md filenames;
    ambiguous alternatives are refused instead of silently choosing one.
    """
    selected = CONTROL_IDS if control_ids is None else list(control_ids)
    if not selected or len(set(selected)) != len(selected) or any(cid not in CONTROL_IDS for cid in selected):
        raise ValueError("Controls must be distinct known IDs")
    directory = DOCS_DIR if docs_dir is None else Path(docs_dir)
    _check_path(directory)
    if not directory.is_dir():
        raise ValueError("Control definitions must be a regular directory")
    controls = []
    for cid in selected:
        candidates = [directory / f"{cid}.md"]
        if docs_dir is not None:
            candidates.extend(sorted(directory.glob(cid + "_*.md")))
        candidates = [path for path in candidates if path.exists() or path.is_symlink()]
        if not candidates:
            raise FileNotFoundError(f"Missing control definition: {cid}")
        if len(candidates) != 1:
            raise ValueError(f"Ambiguous control definition: {cid}")
        path = candidates[0]
        text = _read(path)
        if not text.strip():
            raise ValueError(f"Empty control definition: {cid}")
        first_line = text.splitlines()[0].lstrip("# ").strip()
        name = first_line.split("—", 1)[-1].strip() if "—" in first_line else first_line
        controls.append(Control(id=cid, name=name or cid, description=text))
    return controls
