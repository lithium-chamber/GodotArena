"""The grading contract: the arena runs the author's grader, nothing more.

Contract (see docs/grading-contract.md):
  - invoked as:      grade.sh <attempt_dir> <run_dir>   (cwd = run_dir)
  - exit code 0      = grading itself worked (pass OR fail)
  - exit code != 0   = the grader broke; verdict is forced to "error"
  - the grader must write verdict.json into <run_dir>:
      {"status": "passed"|"failed"|"error",
       "score": 0..1 or null,
       "checks": [{"name", "status": "passed"|"failed"|"error", "detail"}],
       "notes": "..."}
"""

from __future__ import annotations

import datetime as _dt
import json
import math
import os
from pathlib import Path

from . import problem as prob
from .proc import spawn, wait_kill

GRADE_TIMEOUT_S = 300
_VALID_STATUS = {"passed", "failed", "error"}


def grade(problem_dir: str | Path, attempt_dir: str | Path, run_dir: str | Path,
          manifest: prob.Manifest | None = None, timeout: int = GRADE_TIMEOUT_S) -> dict:
    problem_dir = Path(problem_dir).resolve()
    attempt_dir = Path(attempt_dir).resolve()
    run_dir = Path(run_dir).resolve()
    m = manifest or prob.load(problem_dir)

    script = problem_dir / m.grader
    # Plain assignment, not setdefault: a stale ARENA_* export in the invoking
    # shell must never override the real run's directories.
    env = dict(os.environ)
    env["ARENA_RUN_DIR"] = str(run_dir)
    env["ARENA_ATTEMPT_DIR"] = str(attempt_dir)
    env["ARENA_PROBLEM_DIR"] = str(problem_dir)

    if not script.is_file():
        return _synthetic(run_dir, "error", f"grader script missing: {m.grader}")

    with (run_dir / "grade.log").open("wb") as log:
        log.write(f"$ {script} {attempt_dir} {run_dir}\n".encode())
        log.flush()
        p = spawn(["bash", str(script), str(attempt_dir), str(run_dir)], run_dir, env, log)
        status, rc = wait_kill(p, timeout)
        log.write(f"\n[grader {status}, exit {rc}]\n".encode())

    if status == "timeout":
        return _synthetic(run_dir, "error", f"grader timed out after {timeout}s (process tree killed)")

    verdict = _read_verdict(run_dir)
    if rc != 0:
        verdict = _force_error(verdict, f"grader exited {rc} (contract: exit 0 even when the attempt fails)")
    if verdict.get("status") not in _VALID_STATUS:
        verdict = _force_error(verdict, f"verdict.status must be one of {sorted(_VALID_STATUS)}")
    _normalize(verdict)
    _write(run_dir, verdict)
    return verdict


def _read_verdict(run_dir: Path) -> dict:
    vf = run_dir / "verdict.json"
    if not vf.is_file():
        return _synthetic(run_dir, "error", "grader wrote no verdict.json", write=False)
    try:
        data = json.loads(vf.read_text())
        if not isinstance(data, dict):
            raise ValueError("verdict.json must contain a JSON object")
        return data
    except (ValueError, OSError) as e:
        return {"status": "error", "score": None, "checks": [], "notes": f"unreadable verdict.json: {e}"}


def _force_error(verdict: dict, why: str) -> dict:
    notes = f"{why}; {verdict.get('notes', '')}".strip("; ")
    return {"status": "error", "score": None, "checks": verdict.get("checks", []), "notes": notes}


def _normalize(v: dict) -> None:
    v["status"] = v.get("status", "error")
    try:
        score = float(v.get("score"))  # a grader writing "high" must not crash the harness
    except (TypeError, ValueError):
        score = None
    # NaN must not clamp to 1.0 (min/max are unordered against it); +inf/-inf clamp fine
    v["score"] = None if score is None or math.isnan(score) else max(0.0, min(1.0, score))
    checks = v.get("checks")
    if not isinstance(checks, list):  # "checks": null or a bare value -> nothing to show
        checks = []
    v["checks"] = [
        {"name": str(c.get("name") or "check"), "status": str(c.get("status") or "error"),
         "detail": str(c.get("detail") or "")}
        for c in checks if isinstance(c, dict)
    ][:100]
    v["notes"] = str(v.get("notes") or "")
    v["graded_at"] = v.get("graded_at") or _now()


def _synthetic(run_dir: Path, status: str, why: str, write: bool = True) -> dict:
    v = {"status": status, "score": None, "checks": [], "notes": why, "graded_at": _now()}
    if write:
        _write(run_dir, v)
    return v


def _write(run_dir: Path, verdict: dict) -> None:
    (run_dir / "verdict.json").write_text(json.dumps(verdict, indent=2) + "\n")


def _now() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")
