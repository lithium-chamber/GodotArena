"""Path resolution: repo root, the pinned Godot binary, problem directories."""

from __future__ import annotations

import os
from pathlib import Path

GODOT_VERSION = "4.7.1-stable"
GODOT_BIN_NAME = f"Godot_v{GODOT_VERSION}_linux.x86_64"


def repo_root() -> Path:
    """Repo root: $ARENA_ROOT if set, else the nearest ancestor with the
    `arena` wrapper and a `problems/` directory."""
    env = os.environ.get("ARENA_ROOT")
    if env:
        return Path(env).resolve()
    p = Path.cwd().resolve()
    for cand in (p, *p.parents):
        if (cand / "arena").exists() and (cand / "problems").is_dir():
            return cand
    return p


def godot_bin() -> Path | None:
    """The pinned Godot binary, or None. $ARENA_GODOT wins; a binary on $PATH
    is deliberately ignored — an unpinned Godot would invalidate comparability."""
    env = os.environ.get("ARENA_GODOT")
    if env:
        p = Path(env)
        return p if p.is_file() and os.access(p, os.X_OK) else None
    local = repo_root() / "tools" / "godot" / GODOT_BIN_NAME
    if local.is_file() and os.access(local, os.X_OK):
        return local
    return None


def problems_root() -> Path:
    return repo_root() / "problems"


def find_problem_dir(slug: str) -> Path | None:
    """Find a problem directory by slug anywhere under problems/ (the examples
    live in problems/examples/). _template is never a match. The slug is
    compared against directory names exactly — never treated as a glob."""
    root = problems_root()
    if not root.is_dir():
        return None
    for cand in sorted(root.rglob("*")):
        if (cand.is_dir() and cand.name == slug and cand.name != "_template"
                and (cand / "problem.toml").is_file()):
            return cand
    return None


def runs_root() -> Path:
    return repo_root() / "runs"
