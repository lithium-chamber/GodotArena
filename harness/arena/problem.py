"""Problem and attempt manifests (TOML, stdlib tomllib)."""

from __future__ import annotations

import datetime as _dt
import re
import shutil
from dataclasses import dataclass, field
from pathlib import Path

MANIFEST_NAME = "problem.toml"
ATTEMPT_MANIFEST_NAME = "attempt.toml"


class ProblemError(Exception):
    pass


@dataclass
class Manifest:
    path: Path
    id: str
    title: str
    one_liner: str
    backend_allowed: list[str] = field(default_factory=lambda: ["any"])
    backend_entry: str = "run.sh"
    backend_notes: str = ""
    godot_required: bool = False
    godot_project: str = "viz/"
    build_s: int = 600
    run_s: int = 300
    sandbox: str = "none"
    grader: str = "grader/grade.sh"
    raw: dict = field(default_factory=dict)


def _load_toml(path: Path) -> dict:
    import tomllib

    try:
        with path.open("rb") as f:
            return tomllib.load(f)
    except tomllib.TOMLDecodeError as e:
        raise ProblemError(f"{path}: invalid TOML: {e}") from e
    except UnicodeDecodeError as e:
        # tomllib decodes the file itself; a UTF-16 manifest or a stray
        # Latin-1 byte raises this, not TOMLDecodeError
        raise ProblemError(f"{path}: not valid UTF-8: {e}") from e
    except OSError as e:
        raise ProblemError(f"{path}: unreadable: {e}") from e


def load(problem_dir: str | Path) -> Manifest:
    problem_dir = Path(problem_dir)
    mf = problem_dir / MANIFEST_NAME
    if not mf.is_file():
        raise ProblemError(f"no {MANIFEST_NAME} in {problem_dir}")
    raw = _load_toml(mf)

    try:
        backend = raw.get("backend", {})
        fg = raw.get("frontend", {}).get("godot", {})
        limits = raw.get("limits", {})
        allowed = backend.get("allowed", ["any"])
        if isinstance(allowed, str):  # bare string must not explode into characters
            allowed = [allowed]
        m = Manifest(
            path=mf,
            id=str(raw.get("id", "")),
            title=str(raw.get("title", "")),
            one_liner=str(raw.get("one_liner", "")),
            backend_allowed=[str(x) for x in allowed],
            backend_entry=str(backend.get("entry", "run.sh")),
            backend_notes=str(backend.get("notes", "")),
            godot_required=bool(fg.get("required", False)),
            godot_project=str(fg.get("project", "viz/")),
            build_s=int(limits.get("build_s", 600)),
            run_s=int(limits.get("run_s", 300)),
            sandbox=str(raw.get("sandbox", "none")),
            grader=str(raw.get("grader", "grader/grade.sh")),
            raw=raw,
        )
    except (TypeError, ValueError, AttributeError) as e:
        # int("fast"), .get on a non-dict section, ...
        raise ProblemError(f"{mf}: invalid value in manifest: {e}") from e

    for name in ("id", "title", "one_liner"):
        if not getattr(m, name):
            raise ProblemError(f"{mf}: missing required key '{name}'")
    # The id is interpolated into the run-directory path — no path separators,
    # no traversal.
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", m.id):
        raise ProblemError(f"{mf}: id must match [A-Za-z0-9][A-Za-z0-9._-]*, got {m.id!r}")
    if m.sandbox not in ("none", "no-network"):
        raise ProblemError(f"{mf}: sandbox must be 'none' or 'no-network', got {m.sandbox!r}")
    if m.build_s <= 0 or m.run_s <= 0:
        raise ProblemError(f"{mf}: limits must be positive")
    return m


_KNOWN_TOP = {"id", "title", "one_liner", "backend", "frontend", "limits", "sandbox", "grader"}
_KNOWN_TABLE_KEYS = {
    "backend": {"allowed", "entry", "notes"},
    "limits": {"build_s", "run_s"},
}


def _unknown_key_warnings(raw: dict) -> list[tuple[str, str]]:
    """Unknown keys are usually TOML misplacement: a top-level key written
    after a [table] header silently belongs to that table instead."""
    out: list[tuple[str, str]] = []
    hint = "top-level keys must precede all [table] headers in TOML"
    for key in raw:
        if key not in _KNOWN_TOP:
            out.append(("warn", f"unknown top-level key {key!r} in problem.toml"))
    for table, known in _KNOWN_TABLE_KEYS.items():
        section = raw.get(table, {})
        if isinstance(section, dict):
            for key in section:
                if key not in known:
                    out.append(("warn", f"key [{table}].{key} is not recognized — {hint}"))
    frontend = raw.get("frontend", {})
    if isinstance(frontend, dict):
        for key in frontend:
            if key != "godot":
                out.append(("warn", f"key [frontend].{key} is not recognized"))
        godot = frontend.get("godot", {})
        if isinstance(godot, dict):
            for key in godot:
                if key not in ("required", "project"):
                    out.append(("warn", f"key [frontend.godot].{key} is not recognized"))
    return out


def validate(problem_dir: str | Path) -> list[tuple[str, str]]:
    """Static validation. Returns a list of (level, message) with level in
    ok|warn|red."""
    out: list[tuple[str, str]] = []
    problem_dir = Path(problem_dir)
    try:
        m = load(problem_dir)
    except ProblemError as e:
        return [("red", str(e))]

    out.append(("ok", f"manifest parses: id={m.id!r}"))
    if m.id != problem_dir.name:
        out.append(("warn", f"id {m.id!r} != directory name {problem_dir.name!r}"))
    for level, msg in _unknown_key_warnings(m.raw):
        out.append((level, msg))
    # Path-shaped manifest values resolve against the problem (grader, godot
    # project) or attempt (entry) directory — absolute paths or traversal
    # would silently execute/read outside it.
    for label, rel in (("grader", m.grader), ("backend.entry", m.backend_entry),
                       ("frontend.godot.project", m.godot_project)):
        p = Path(rel)
        if p.is_absolute() or ".." in p.parts:
            out.append(("warn", f"{label} = {rel!r} is absolute or escapes the directory it resolves against"))
    if not (problem_dir / "problem.md").is_file():
        out.append(("red", "problem.md missing (the spec is mandatory)"))
    else:
        out.append(("ok", "problem.md present"))

    grader_path = problem_dir / m.grader
    if not grader_path.is_file():
        out.append(("red", f"grader script missing: {m.grader}"))
    elif not _is_exec(grader_path):
        out.append(("red", f"grader script not executable: {m.grader} (chmod +x)"))
    else:
        out.append(("ok", f"grader contract script present: {m.grader}"))

    if m.godot_required:
        if not m.godot_project.strip("/"):
            out.append(("red", "frontend.godot.required = true but project path is empty"))
        else:
            out.append(("ok", f"Godot frontend required at {m.godot_project}"))
        starter = problem_dir / "scaffold" / "viz_starter"
        if starter.is_dir():
            out.append(("ok", "scaffold/viz_starter provided for attempts"))
        else:
            out.append(("warn", "no scaffold/viz_starter — attempts must build the Godot project from scratch"))

    ref = problem_dir / "reference"
    if ref.is_dir():
        entry = ref / m.backend_entry
        if entry.is_file() and _is_exec(entry):
            out.append(("ok", f"reference solution present with entry {m.backend_entry}"))
        elif entry.is_file():
            out.append(("warn", f"reference entry {m.backend_entry} exists but is not executable"))
        else:
            out.append(("warn", "reference/ exists but lacks the declared entry script"))
    else:
        out.append(("warn", "no reference/ solution — a grader that has never passed against your own reference is unproven"))
    return out


def new_from_template(slug: str) -> Path:
    from .paths import problems_root

    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", slug):
        raise ProblemError(f"invalid slug {slug!r}: must match [A-Za-z0-9][A-Za-z0-9._-]*")
    root = problems_root()
    template = root / "_template"
    if not template.is_dir():
        raise ProblemError(f"template missing: {template}")
    dest = root / slug
    if dest.exists():
        raise ProblemError(f"already exists: {dest}")
    shutil.copytree(template, dest)
    mf = dest / MANIFEST_NAME
    text = mf.read_text().replace('id = "TEMPLATE"', f'id = "{slug}"')
    mf.write_text(text)
    return dest


# ---- attempts ----------------------------------------------------------------


def load_attempt_meta(attempt_dir: str | Path) -> dict:
    attempt_dir = Path(attempt_dir)
    mf = attempt_dir / ATTEMPT_MANIFEST_NAME
    if not mf.is_file():
        return {}
    data = _load_toml(mf)
    return {k: (str(v) if not isinstance(v, (list, dict)) else v) for k, v in data.items()}


def new_attempt(slug: str, name: str | None = None) -> Path:
    from .paths import find_problem_dir, repo_root

    problem_dir = find_problem_dir(slug)
    if problem_dir is None:
        raise ProblemError(f"no problem named {slug!r} under problems/")
    m = load(problem_dir)
    name = name or "attempt-1"
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
        raise ProblemError(f"invalid attempt name {name!r}: must match [A-Za-z0-9][A-Za-z0-9._-]*")
    dest = repo_root() / "attempts" / m.id / name
    if dest.exists():
        raise ProblemError(f"already exists: {dest}")
    dest.mkdir(parents=True)
    (dest / ATTEMPT_MANIFEST_NAME).write_text(
        _ATTEMPT_TOML.format(problem=m.id, name=name, date=_dt.date.today().isoformat())
    )
    entry = dest / m.backend_entry
    entry.parent.mkdir(parents=True, exist_ok=True)
    entry.write_text(_ENTRY_STUB)
    entry.chmod(0o755)
    return dest


def _is_exec(p: Path) -> bool:
    import os

    return p.is_file() and os.access(p, os.X_OK)


_ATTEMPT_TOML = """\
# Metadata for this attempt. Fill it in honestly — it is shown on the report.
problem = "{problem}"
name = "{name}"
model = ""                  # e.g. "gpt-5.4", "claude-sonnet-4.5"
agent = ""                  # harness used, e.g. "zcode", "claude-code", "human"
prompt = ""                 # the verbatim prompt that produced this attempt
date = "{date}"
notes = ""
"""

_ENTRY_STUB = """\
#!/usr/bin/env bash
# The arena executes exactly this script (bash, from the attempt directory,
# under the problem's run_s wall-clock budget; the whole process tree is
# SIGKILLed on timeout). Put your build+run steps here.
#
# Useful environment:
#   $ARENA_GODOT        absolute path to the pinned Godot 4.7.1 binary
#   $ARENA_EVIDENCE_DIR directory for screenshots/artifacts (collected into the run)
#   $ARENA_RUN_DIR      this run's output directory (logs land here)
#
# If the problem requires a Godot frontend, launch it here too, e.g.:
#   "$ARENA_GODOT" --path viz/ --rendering-method gl_compatibility --rendering-driver opengl3
set -euo pipefail
echo "attempt entry not implemented" >&2
exit 1
"""
