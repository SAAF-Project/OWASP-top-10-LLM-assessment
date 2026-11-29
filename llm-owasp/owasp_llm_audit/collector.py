"""Collect one bounded, complete snapshot of explicitly selected audit material."""
from __future__ import annotations

import fnmatch
import os
from pathlib import Path

SUPPORTED = {".py", ".js", ".ts", ".json", ".yaml", ".yml", ".txt", ".md"}
FILE_LIMIT = 50 * 1024
TOTAL_LIMIT = 500 * 1024
SKIP_DIRS = {".git", ".venv", "venv", "node_modules", "__pycache__", "reports"}


def _check_path(path: Path) -> None:
    if any(p.is_symlink() for p in (path.absolute(), *path.absolute().parents)):
        raise ValueError("Symlinked input is not supported; select a stable regular copy")


def _gather(path: Path, filter_glob: str | None) -> list[Path]:
    """Gather supported files without following symlinks or ignoring read failures."""
    _check_path(path)
    if path.is_file():
        return [path] if path.suffix.lower() in SUPPORTED else []
    if not path.is_dir():
        raise ValueError("Input must be a regular file or directory")
    files = []

    def fail(error):
        raise error

    for root, dirs, names in os.walk(path, followlinks=False, onerror=fail):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in dirs:
            _check_path(Path(root) / name)
        for name in sorted(names):
            fp = Path(root) / name
            if fp.suffix.lower() not in SUPPORTED:
                continue
            if filter_glob and not fnmatch.fnmatch(fp.name, filter_glob):
                continue
            _check_path(fp)
            if not fp.is_file():
                raise ValueError("Supported input must be a regular file")
            files.append(fp)
    return files


def number_lines(text: str) -> str:
    return "\n".join(f"{i}| {line}" for i, line in enumerate(text.splitlines(), 1))


def _resolve(targets: str | list[str], filter_glob: str | None) -> list[Path]:
    if isinstance(targets, str):
        targets = [targets]
    files = []
    for target in targets:
        path = Path(target).absolute()
        _check_path(path)
        if not path.exists():
            raise FileNotFoundError("Selected target does not exist")
        selected = _gather(path, filter_glob)
        if not selected:
            raise ValueError("No supported files found in a selected target")
        files.extend(selected)
    if not files:
        raise ValueError("No supported files found")
    return sorted(set(files))


def _read(fp: Path) -> str:
    _check_path(fp)
    if not fp.is_file():
        raise ValueError("Input must remain a regular file")
    with fp.open("rb") as source:
        data = source.read(FILE_LIMIT + 1)
    if len(data) > FILE_LIMIT:
        raise ValueError("Input exceeds the per-file limit; narrow the selected scope")
    return data.decode("utf-8")


def collect_snapshot(targets: str | list[str], filter_glob: str | None = None) -> tuple[str, dict[str, str]]:
    """Return model material and citation sources from the same complete bounded reads.

    Unique basenames retain their historical labels; collisions use distinct paths
    relative to the common input parent. No file is silently clipped or omitted.
    """
    files = _resolve(targets, filter_glob)
    common = Path(os.path.commonpath([str(fp.parent) for fp in files]))
    counts = {fp.name: sum(other.name == fp.name for other in files) for fp in files}
    sources = {}
    parts = []
    total = 0
    for fp in files:
        label = fp.name if counts[fp.name] == 1 else fp.relative_to(common).as_posix()
        if label in sources:
            raise ValueError("Ambiguous source identity")
        text = _read(fp)
        chunk = f"### {label}\n```\n{number_lines(text)}\n```\n"
        total += len(chunk.encode("utf-8")) + (1 if parts else 0)
        if total > TOTAL_LIMIT:
            raise ValueError("Input exceeds the total limit; narrow the selected scope")
        sources[label] = text
        parts.append(chunk)
    if not any(text.strip() for text in sources.values()):
        raise ValueError("Selected files contain no audit material")
    return "\n".join(parts), sources


def collect_sources(targets: str | list[str], filter_glob: str | None = None) -> dict[str, str]:
    return collect_snapshot(targets, filter_glob)[1]


def collect(targets: str | list[str], filter_glob: str | None = None) -> str:
    return collect_snapshot(targets, filter_glob)[0]


def collect_text_snapshot(text: str) -> tuple[str, dict[str, str]]:
    """Explicit description/stdin input, labelled as supplied text rather than code."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("No description material supplied")
    if len(text.encode("utf-8")) > FILE_LIMIT:
        raise ValueError("Description exceeds the per-file limit")
    label = "provided-description.txt"
    material = f"### {label} (supplied description, not verified repository source)\n```\n{number_lines(text)}\n```\n"
    if len(material.encode("utf-8")) > TOTAL_LIMIT:
        raise ValueError("Numbered description exceeds the total limit")
    return material, {label: text}
