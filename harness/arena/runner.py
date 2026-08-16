"""Attempt execution: budgeted runs with whole-process-tree teardown.

The spawn/wait-kill primitives live in .proc (start_new_session + os.killpg —
subprocess's own timeout only kills the direct child, leaving e.g. a backend
solver spawned by run.sh — or a Godot window — running forever).
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import re
import shutil
import time
from pathlib import Path

from . import problem as prob
from .evidence import xvfb_wrap
from .paths import godot_bin, repo_root, runs_root
from .proc import spawn, wait_kill


class RunError(Exception):
    pass


def _slugify(s: str) -> str:
    """Flatten a free-form attempt name into a safe single path component."""
    s = re.sub(r"[^A-Za-z0-9._-]+", "_", s).strip("._")
    return s or "attempt"


def _wrapped(cmd: list[str], manifest: prob.Manifest) -> list[str]:
    """Apply the problem's sandbox to a phase command — both build and main;
    only wrapping the main phase would let build.sh fetch/exfiltrate freely."""
    if manifest.sandbox == "no-network":
        return ["unshare", "--map-root-user", "--net", *cmd]
    return cmd


def _run_env(problem_dir: Path, attempt_dir: Path, run_dir: Path, manifest: prob.Manifest) -> dict:
    env = dict(os.environ)
    env["ARENA_ROOT"] = str(repo_root())
    env["ARENA_RUN_DIR"] = str(run_dir)
    env["ARENA_PROBLEM_DIR"] = str(problem_dir)
    env["ARENA_ATTEMPT_DIR"] = str(attempt_dir)
    env["ARENA_EVIDENCE_DIR"] = str(run_dir / "evidence")
    g = godot_bin()
    if g is not None:
        env["ARENA_GODOT"] = str(g)
        env["PATH"] = f"{g.parent}{os.pathsep}{env.get('PATH', '')}"
    else:
        env.pop("ARENA_GODOT", None)  # never forward a stale, invalid export
    return env


def run_attempt(problem_dir: str | Path, attempt_dir: str | Path, run_root: str | Path | None = None) -> tuple[Path, dict]:
    problem_dir = Path(problem_dir).resolve()
    attempt_dir = Path(attempt_dir).resolve()
    manifest = prob.load(problem_dir)
    ameta = prob.load_attempt_meta(attempt_dir)

    entry = attempt_dir / manifest.backend_entry
    if not entry.is_file():
        raise RunError(f"attempt has no entry script {manifest.backend_entry}: {attempt_dir}")
    if manifest.godot_required and godot_bin() is None:
        env_g = os.environ.get("ARENA_GODOT")
        if env_g:
            raise RunError(f"ARENA_GODOT is set but not an executable file: {env_g}")
        raise RunError("this problem requires a Godot frontend but no pinned Godot binary was found — run ./setup.sh")
    if manifest.godot_required and shutil.which("xvfb-run") is None:
        raise RunError("this problem requires a Godot frontend but xvfb-run is missing — see docs/deployment.md")
    if manifest.sandbox == "no-network" and shutil.which("unshare") is None:
        raise RunError("sandbox=no-network requires unshare (util-linux)")

    ts = _dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    who = _slugify(str(ameta.get("name") or attempt_dir.name))
    base = f"{ts}-{manifest.id}-{who}"
    runs = Path(run_root) if run_root else runs_root()
    run_dir = runs / base
    suffix = 1
    while True:
        try:
            # the mkdir itself is the atomic claim — exists()+mkdir would race
            # between concurrent arena invocations
            run_dir.mkdir(parents=True, exist_ok=False)
            break
        except FileExistsError:
            suffix += 1
            if suffix > 100:
                raise RunError(f"cannot allocate a run directory under {runs}")
            run_dir = runs / f"{base}-{suffix}"
    run_id = run_dir.name
    (run_dir / "evidence").mkdir()
    env = _run_env(problem_dir, attempt_dir, run_dir, manifest)

    started = time.monotonic()
    record: dict = {
        "run_id": run_id,
        "problem": manifest.id,
        "problem_dir": str(problem_dir),
        "attempt": who,
        "attempt_dir": str(attempt_dir),
        "attempt_meta": {k: ameta.get(k, "") for k in ("model", "agent", "prompt", "date", "notes")},
        "entry": manifest.backend_entry,
        "started_at": _dt.datetime.now().isoformat(timespec="seconds"),
        "sandbox": manifest.sandbox,
    }

    # Optional build phase (kept separate so run_s covers runtime, not compilation).
    build_script = attempt_dir / "build.sh"
    if build_script.is_file():
        with (run_dir / "build.log").open("wb") as log:
            p = spawn(_wrapped(["bash", "build.sh"], manifest), attempt_dir, env, log)
            status, rc = wait_kill(p, manifest.build_s)
        if status != "ok" or rc != 0:
            record.update(status="build_failed", exit_code=rc, duration_s=round(time.monotonic() - started, 2))
            _write_json(run_dir / "run.json", record)
            return run_dir, record

    # Main phase.
    cmd = _wrapped(["bash", manifest.backend_entry], manifest)
    if manifest.godot_required:
        cmd = xvfb_wrap(cmd)
    with (run_dir / "run.log").open("wb") as log:
        p = spawn(cmd, attempt_dir, env, log)
        status, rc = wait_kill(p, manifest.run_s)
    if status == "timeout":
        record["note"] = f"killed after run_s={manifest.run_s}s budget"
    record.update(status=status, exit_code=rc, duration_s=round(time.monotonic() - started, 2))
    _write_json(run_dir / "run.json", record)
    return run_dir, record


def _write_json(path: Path, data: dict) -> None:
    path.write_text(json.dumps(data, indent=2) + "\n")
